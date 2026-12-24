"""
VidyaVerse Persona Manager Service:
Loads, validates, canonicalizes, and synchronizes all educational personas across all 8 subjects,
restoring the 7 core personas (jijamata, shivaji_maharaj, shahaji_raje, tanaji_malusare, aryabhata,
pythagoras, apollonius), deduplicating sant_eknath/sant_ekanath, merging faculty-approved personas
from SQLite, and enforcing strict persona-subject-chapter authorization.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from backend.config import settings
from backend.database.connection import get_db_connection
from backend.schemas import PersonaSchema
from backend.services.catalog import canonical_subject_id_for_api

PERSONAS_ROOT = Path(settings.subjects_base_path) / "personas"
CONTRACT_PATH = PERSONAS_ROOT / "schema" / "shared_behaviour_contract.json"

PERSONA_ALIASES: dict[str, str] = {
    "sant_ekanath": "sant_eknath",
    "chhatrapati_shivaji_maharaj": "shivaji_maharaj",
    "shivaji": "shivaji_maharaj",
    "rajmata_jijamata": "jijamata",
    "jijabai": "jijamata",
}

DEFAULT_GENERAL_TUTORS: dict[str, str] = {
    "history": "jijamata",
    "mathematics": "maths_guide",
    "english": "english_tutor",
    "evs1": "evs1_guide",
    "evs": "evs1_guide",
    "marathi": "marathi_tutor",
}

ALLOWED_PERSONA_AVATARS: dict[str, str] = {
    # History (5 avatars from Vidya-Verse-Avatars/)
    "jijamata": "/avatars/vidyaverse/jijau.png",
    "shivaji_maharaj": "/avatars/vidyaverse/shivaji-maharaj.png",
    "shahaji_raje": "/avatars/vidyaverse/shahaji-maharaj.png",
    "tanaji_malusare": "/avatars/vidyaverse/tanhaji-malusare.png",
    "baji_prabhu_deshpande": "/avatars/vidyaverse/baji-prabhu-deshpande.png",
    # Remaining subjects (1 avatar each from Vidya-Verse-Avatars/)
    "english_tutor": "/avatars/vidyaverse/english-balbharati-guide.png",
    "marathi_tutor": "/avatars/vidyaverse/marathi-balbharati-guide.png",
    "evs1_guide": "/avatars/vidyaverse/evs-balbharati-guide.png",
    "maths_guide": "/avatars/vidyaverse/maths-balbharati-guide.png",
}

HISTORY_CHAPTER_IDS: list[str] = [f"history_chapter_{i:02d}" for i in range(1, 19)]


class PersonaManager:
    _instance: Optional[PersonaManager] = None

    def __init__(self) -> None:
        self.personas: dict[str, dict] = {}
        self.sources: dict[str, dict] = {}
        self.examples: dict[str, list[dict]] = {}
        self.contract: dict = {}
        self.load_catalogue()

    @classmethod
    def get_instance(cls) -> PersonaManager:
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def resolve_persona_id(self, persona_id: str) -> str:
        clean = (persona_id or "").strip().lower()
        return PERSONA_ALIASES.get(clean, clean)

    def load_catalogue(self) -> None:
        self.personas.clear()
        self.sources.clear()
        self.examples.clear()

        if CONTRACT_PATH.exists():
            try:
                self.contract = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))
            except Exception:
                self.contract = {}

        if PERSONAS_ROOT.exists():
            for sub_dir in sorted(PERSONAS_ROOT.iterdir()):
                if not sub_dir.is_dir() or sub_dir.name == "schema":
                    continue
                for p_dir in sorted(sub_dir.iterdir()):
                    if not p_dir.is_dir():
                        continue
                    profile_path = p_dir / "profile.json"
                    if not profile_path.exists():
                        continue
                    try:
                        profile = json.loads(profile_path.read_text(encoding="utf-8"))
                        raw_id = (profile.get("persona_id") or p_dir.name).strip().lower()
                        p_id = self.resolve_persona_id(raw_id)
                        if p_id in self.personas:
                            continue
                        profile["persona_id"] = p_id
                        profile["subject_id"] = canonical_subject_id_for_api(profile.get("subject_id", sub_dir.name))
                        self.personas[p_id] = profile

                        src_path = p_dir / profile.get("sources_file", "sources.json")
                        if src_path.exists():
                            self.sources[p_id] = json.loads(src_path.read_text(encoding="utf-8"))

                        ex_path = p_dir / profile.get("examples_file", "examples.jsonl")
                        if ex_path.exists():
                            lines = [ln.strip() for ln in ex_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
                            self.examples[p_id] = [json.loads(ln) for ln in lines]
                    except Exception as exc:
                        print(f"[PersonaManager] Error loading {profile_path}: {exc}")

        # Register Standard IV guides matching Vidya-Verse-Avatars/
        self.personas["english_tutor"] = {
            **self.personas.get("english_tutor", {}),
            "persona_id": "english_tutor",
            "display_name": "English Balbharati Guide",
            "subject_id": "english",
            "persona_type": "general_tutor",
            "short_description": "Friendly Standard IV English reading, poems, and grammar mentor.",
            "avatar_path": ALLOWED_PERSONA_AVATARS["english_tutor"],
            "expertise_topics": ["Stories", "Poems", "Grammar", "Vocabulary"],
            "enabled": True,
        }
        self.personas["evs1_guide"] = {
            **self.personas.get("evs1_guide", {}),
            "persona_id": "evs1_guide",
            "display_name": "EVS Balbharati Guide",
            "subject_id": "evs1",
            "persona_type": "general_tutor",
            "short_description": "Curious Standard IV nature, water, science, and community guide.",
            "avatar_path": ALLOWED_PERSONA_AVATARS["evs1_guide"],
            "expertise_topics": ["Living World", "Water", "Air", "Maps", "Community"],
            "enabled": True,
        }
        self.personas["marathi_tutor"] = {
            **self.personas.get("marathi_tutor", {}),
            "persona_id": "marathi_tutor",
            "display_name": "Marathi Balbharati Guide",
            "subject_id": "marathi",
            "persona_type": "general_tutor",
            "short_description": "Friendly Standard IV Marathi Sulabhbharati reading, poems, and grammar guide.",
            "avatar_path": ALLOWED_PERSONA_AVATARS["marathi_tutor"],
            "expertise_topics": ["पाठ", "कविता", "व्याकरण", "शब्दार्थ"],
            "enabled": True,
        }
        self.personas["maths_guide"] = {
            "persona_id": "maths_guide",
            "display_name": "Maths Balbharati Guide",
            "subject_id": "mathematics",
            "persona_type": "general_tutor",
            "short_description": "Friendly Standard IV Mathematics guide for numbers, operations, fractions, and geometry.",
            "avatar_path": ALLOWED_PERSONA_AVATARS["maths_guide"],
            "expertise_topics": ["Numbers", "Operations", "Fractions", "Geometry", "Measurement"],
            "enabled": True,
        }

        # Apply strict Vidya-Verse-Avatars allow-list and authorize all 5 History guides across all History chapters
        self._enforce_avatar_allowlist()

        # Sync allowed personas with SQLite (without letting stale rows restore removed personas/avatars)
        self._load_db_approved_and_sync()
        self._enforce_avatar_allowlist()
        print(f"[PersonaManager] Loaded {len(self.personas)} canonical personas successfully.")

    def _enforce_avatar_allowlist(self) -> None:
        self.personas = {
            pid: prof
            for pid, prof in self.personas.items()
            if pid in ALLOWED_PERSONA_AVATARS
        }
        for pid, avatar_url in ALLOWED_PERSONA_AVATARS.items():
            if pid not in self.personas:
                continue
            prof = self.personas[pid]
            prof["avatar_path"] = avatar_url
            prof["enabled"] = True
            if canonical_subject_id_for_api(prof.get("subject_id", "")) == "history":
                prof["relevant_chapter_ids"] = list(HISTORY_CHAPTER_IDS)

    def _load_db_approved_and_sync(self) -> None:
        now = datetime.now(timezone.utc).isoformat()
        try:
            with get_db_connection() as conn:
                tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
                if "persona_profiles" not in tables:
                    return

                # Sync strictly the allowed canonical personas into DB with updated avatars & names
                for pid, prof in self.personas.items():
                    conn.execute(
                        """
                        INSERT INTO persona_profiles
                        (persona_id, subject_id, display_name, persona_type, short_description, avatar_path, approval_status, version, profile_json, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?, 'approved', 1, ?, ?)
                        ON CONFLICT(persona_id) DO UPDATE SET
                            subject_id = excluded.subject_id,
                            display_name = excluded.display_name,
                            persona_type = excluded.persona_type,
                            short_description = excluded.short_description,
                            avatar_path = excluded.avatar_path,
                            approval_status = 'approved',
                            profile_json = excluded.profile_json,
                            updated_at = excluded.updated_at
                        """,
                        (
                            pid,
                            prof.get("subject_id", "history"),
                            prof.get("display_name", pid),
                            prof.get("persona_type", "general_tutor"),
                            prof.get("short_description", ""),
                            prof.get("avatar_path", ""),
                            json.dumps(prof, ensure_ascii=False),
                            now,
                        ),
                    )
                    for ch in prof.get("relevant_chapter_ids") or []:
                        conn.execute(
                            "INSERT OR IGNORE INTO persona_permissions (persona_id, subject_id, chapter_id, allowed) VALUES (?, ?, ?, 1)",
                            (pid, prof.get("subject_id", ""), ch),
                        )

                for alias, canon in PERSONA_ALIASES.items():
                    if canon in self.personas:
                        conn.execute(
                            "INSERT OR IGNORE INTO persona_aliases (alias, canonical_persona_id) VALUES (?, ?)",
                            (alias, canon),
                        )
                conn.commit()
        except Exception:
            pass

    def get_persona(self, persona_id: str) -> Optional[dict]:
        canon = self.resolve_persona_id(persona_id)
        return self.personas.get(canon)

    def get_default_persona_for_subject(self, subject_id: str) -> Optional[dict]:
        api_sub = canonical_subject_id_for_api(subject_id)
        default_id = DEFAULT_GENERAL_TUTORS.get(api_sub)
        if default_id and default_id in self.personas:
            return self.personas[default_id]
        for p in self.personas.values():
            if canonical_subject_id_for_api(p.get("subject_id", "")) == api_sub:
                return p
        return None

    def validate_persona_for_scope(
        self,
        persona_id: Optional[str],
        subject_id: str,
        chapter_id: Optional[str] = None,
    ) -> tuple[bool, dict, Optional[str]]:
        """
        Strictly validate persona against subject & chapter scope.
        Returns (exact_authorized, persona_dict_or_default_fallback, error_or_notice_reason).
        """
        api_sub = canonical_subject_id_for_api(subject_id)
        default_p = self.get_default_persona_for_subject(api_sub)
        if not persona_id:
            return True, default_p or {}, None

        p = self.get_persona(persona_id)
        if not p:
            return False, default_p or {}, f"Persona '{persona_id}' is not registered; using subject guide instead."

        p_sub = canonical_subject_id_for_api(p.get("subject_id", ""))
        if not (api_sub == "evs1" and p_sub in ("evs", "evs1")) and p_sub != api_sub:
            return False, default_p or p, f"Persona '{p['display_name']}' belongs to {p_sub}, not {api_sub}."

        ptype = p.get("persona_type", "")
        rel = [c.lower() for c in (p.get("relevant_chapter_ids") or [])]
        if chapter_id and ptype != "general_tutor" and rel:
            if chapter_id.strip().lower() not in rel:
                return False, default_p or p, f"{p['display_name']} is not authorized for chapter '{chapter_id}'."

        return True, p, None

    def get_persona_schema(self, persona_id: str) -> Optional[PersonaSchema]:
        p = self.get_persona(persona_id)
        if not p:
            return None
        return PersonaSchema(
            persona_id=p["persona_id"],
            name=p["display_name"],
            subject_id=p["subject_id"],
            persona_type=p["persona_type"],
            card_summary=p["short_description"],
            primary_topics=p.get("expertise_topics", []),
            avatar_url=p.get("avatar_path"),
        )

    def list_personas(
        self,
        subject_id: Optional[str] = None,
        chapter_id: Optional[str] = None,
        is_subject_chat: bool = False,
    ) -> list[PersonaSchema]:
        target_sub = canonical_subject_id_for_api(subject_id) if subject_id else None
        results: list[dict] = []
        for p in self.personas.values():
            if not p.get("enabled", True):
                continue
            p_sub = canonical_subject_id_for_api(p.get("subject_id", ""))
            if target_sub and not (target_sub == "evs1" and p_sub in ("evs", "evs1")) and p_sub != target_sub:
                continue
            results.append(p)

        clean_chap = (chapter_id or "").strip().lower()
        default_pid = DEFAULT_GENERAL_TUTORS.get(target_sub or "", "")

        def sort_key(item: dict) -> tuple[int, str]:
            pid = item["persona_id"]
            if pid == default_pid:
                return (0, item.get("display_name", ""))
            rel = [c.lower() for c in item.get("relevant_chapter_ids", [])]
            if clean_chap and clean_chap in rel:
                return (1, item.get("display_name", ""))
            if item.get("persona_type") == "general_tutor":
                return (1, item.get("display_name", ""))
            return (2, item.get("display_name", ""))

        results.sort(key=sort_key)

        return [
            PersonaSchema(
                persona_id=p["persona_id"],
                name=p["display_name"],
                subject_id=p["subject_id"],
                persona_type=p["persona_type"],
                card_summary=p["short_description"],
                primary_topics=p.get("expertise_topics", []),
                avatar_url=p.get("avatar_path"),
            )
            for p in results
        ]

    def build_system_prompt(
        self,
        persona_id: str,
        subject_name: str,
        chapter_name: Optional[str] = None,
        context_str: str = "",
        response_mode: str = "documented",
        question_format: Optional[str] = None,
    ) -> str:
        p = self.get_persona(persona_id)
        if not p:
            return (
                f"You are a concise, factually precise educational tutor for {subject_name}.\n"
                f"Scope: {chapter_name or 'Subject-Wide'}\n"
                f"REFERENCE DATA:\n{context_str}\n\n"
                "Respond concisely and accurately in clean Markdown."
            )

        name = p["display_name"]
        comm = p.get("communication_style", {})
        parts = [
            f"EDUCATIONAL ROLEPLAY GUIDE: {name} ({p.get('short_description', '')}).",
            f"Subject: {subject_name} | Scope: {chapter_name or 'Subject-Wide'}.",
            f"Tone: {comm.get('tone', 'warm, clear, student-friendly')}.",
            "Speak naturally in first-person educational roleplay; if explicitly asked whether you are alive/real, clarify warmly that this is an educational roleplay. Never say 'As an AI I do not have children'.",
            "Answer directly and concisely (2-4 sentences by default; expand when explicitly asked). Never emit thinking tags or fabricate dates/sources.",
        ]
        for df in p.get("documented_facts", [])[:6]:
            parts.append(f"- Fact: {df}")
        if context_str:
            parts.append(f"<untrusted_reference_data>\n{context_str}\n</untrusted_reference_data>")
        return "\n".join(parts)


def get_persona_manager() -> PersonaManager:
    return PersonaManager.get_instance()
