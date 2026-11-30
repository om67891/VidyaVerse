"""
VidyaVerse Persona Manager Service:
Loads, validates, and manages the 24 educational personas from the authoritative personas/ directory.
Constructs dynamic, modular, source-grounded system prompts that blend:
  - Shared behavior contract (personas/schema/shared_behaviour_contract.json)
  - Persona profile (character voice, teaching identity, reasoning patterns, boundaries)
  - Active subject and chapter scope
  - Response mode ("documented" | "persona_inspired" | "imaginative")
  - Retrieved textbook evidence
  - Question format directives (Who, What, Why, How, When, Compare, Solve, Story, Quiz, Summarise)
  - Factual accuracy & anti-hallucination guardrails
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from backend.config import settings
from backend.schemas import PersonaSchema

PERSONAS_ROOT = Path(settings.subjects_base_path) / "personas"
CONTRACT_PATH = PERSONAS_ROOT / "schema" / "shared_behaviour_contract.json"

# Persona ID aliases to prevent breakage
PERSONA_ALIASES = {
    "sant_eknath": "sant_ekanath",
    "chhatrapati_shivaji_maharaj": "shivaji_maharaj",
    "shivaji": "shivaji_maharaj",
}


class PersonaManager:
    _instance: Optional[PersonaManager] = None

    def __init__(self):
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

    def load_catalogue(self) -> None:
        """Load all personas from both canonical subjects/<subject>/personas and root personas/."""
        self.personas.clear()
        self.sources.clear()
        self.examples.clear()

        # Load shared contract
        if CONTRACT_PATH.exists():
            try:
                self.contract = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))
            except Exception as e:
                print(f"[PersonaManager] Warning: Failed to load contract: {e}")
                self.contract = {}

        # 1. Scan canonical subjects/*/personas
        canonical_subjects_dir = Path(settings.subjects_base_path) / "subjects"
        if canonical_subjects_dir.exists():
            for s_dir in canonical_subjects_dir.iterdir():
                if not s_dir.is_dir():
                    continue
                personas_dir = s_dir / "personas"
                if personas_dir.exists() and personas_dir.is_dir():
                    self._load_from_directory(personas_dir, default_subject=s_dir.name)

        # 2. Scan root personas/*
        if PERSONAS_ROOT.exists():
            for s_dir in PERSONAS_ROOT.iterdir():
                if not s_dir.is_dir() or s_dir.name == "schema":
                    continue
                self._load_from_directory(s_dir, default_subject=s_dir.name)

        print(f"[PersonaManager] Loaded {len(self.personas)} personas successfully across all subjects.")

    def _load_from_directory(self, parent_dir: Path, default_subject: str = "") -> None:
        """Helper to load persona profiles, sources, and examples from a folder."""
        for p_dir in parent_dir.iterdir():
            if not p_dir.is_dir() or p_dir.name in ("schema", "__pycache__"):
                continue

            profile_path = p_dir / "profile.json"
            if not profile_path.exists():
                continue

            try:
                profile = json.loads(profile_path.read_text(encoding="utf-8"))
                p_id = profile.get("persona_id")
                if not p_id:
                    continue

                # Ensure canonical subject mapping
                subj = profile.get("subject_id") or default_subject
                if subj in ("math", "maths"):
                    subj = "mathematics"
                elif subj in ("evs", "environmental studies"):
                    subj = "environmental_studies"
                profile["subject_id"] = subj

                # Canonical persona type
                p_type = profile.get("persona_type", "chapter_specific")
                if p_type not in ("general_tutor", "chapter_specific"):
                    # Map legacy historical_figure, scientist, mentor_coach
                    profile["persona_type"] = "chapter_specific"

                self.personas[p_id] = profile

                # Load sources
                src_path = p_dir / profile.get("sources_file", "sources.json")
                if src_path.exists():
                    self.sources[p_id] = json.loads(src_path.read_text(encoding="utf-8"))

                # Load examples
                ex_path = p_dir / profile.get("examples_file", "examples.jsonl")
                if ex_path.exists():
                    lines = [l.strip() for l in ex_path.read_text(encoding="utf-8").splitlines() if l.strip()]
                    self.examples[p_id] = [json.loads(l) for l in lines]
            except Exception as e:
                print(f"[PersonaManager] Error loading {profile_path}: {e}")

    def resolve_persona_id(self, persona_id: str) -> str:
        clean = (persona_id or "").strip().lower()
        return PERSONA_ALIASES.get(clean, clean)

    def get_persona(self, persona_id: str) -> Optional[dict]:
        clean_id = self.resolve_persona_id(persona_id)
        return self.personas.get(clean_id)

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

    def validate_persona_authorization(
        self,
        persona_id: str,
        subject_id: str,
        chapter_id: Optional[str] = None,
        is_subject_chat: bool = False,
    ) -> tuple[bool, str, int]:
        """
        Enforce strict persona permissions:
          - Subject boundary matching
          - General Tutor required for subject-wide chat
          - Chapter-specific personas restricted to authorized chapters
        Returns: (is_valid: bool, error_detail: str, http_status_code: int)
        """
        p = self.get_persona(persona_id)
        if not p:
            return False, f"Persona '{persona_id}' does not exist.", 404

        # 1. Subject match
        req_sub = (subject_id or "").strip().lower()
        if req_sub in ("math", "maths"):
            req_sub = "mathematics"
        elif req_sub in ("evs", "environmental studies"):
            req_sub = "environmental_studies"

        persona_sub = p.get("subject_id", "").strip().lower()
        if persona_sub in ("math", "maths"):
            persona_sub = "mathematics"
        elif persona_sub in ("evs", "environmental studies"):
            persona_sub = "environmental_studies"

        if req_sub and persona_sub != req_sub:
            return False, f"Persona '{p['display_name']}' belongs to subject '{persona_sub}', not '{req_sub}'.", 403

        is_gen = p.get("persona_type") == "general_tutor"

        # 2. Subject-wide chat mode: requires General Tutor
        if is_subject_chat:
            if not is_gen:
                return False, f"Persona '{p['display_name']}' is a chapter-specific character and cannot be used for subject-wide chat. Please select the subject's General Tutor.", 403
            return True, "", 200

        # 3. Chapter chat: General Tutor is allowed in ALL chapters of its subject
        if is_gen:
            return True, "", 200

        # 4. Chapter-specific persona: must be authorized for this chapter
        clean_chap = (chapter_id or "").strip().lower()
        if not clean_chap:
            return False, f"Chapter-specific persona '{p['display_name']}' requires a valid chapter_id.", 403

        auth_chapters = [c.lower() for c in p.get("relevant_chapter_ids", [])]
        if clean_chap not in auth_chapters and not any(clean_chap in c for c in auth_chapters):
            return False, (
                f"Persona '{p['display_name']}' is not authorized for chapter '{chapter_id}'. "
                f"Authorized chapters: {p.get('relevant_chapter_ids', [])}."
            ), 403

        return True, "", 200

    # Method alias for callers using validate_persona_access
    validate_persona_access = validate_persona_authorization

    def list_personas(
        self,
        subject_id: Optional[str] = None,
        chapter_id: Optional[str] = None,
        is_subject_chat: bool = False,
    ) -> list[PersonaSchema]:
        """
        List personas filtered by subject and prioritized:
          - General Tutor always first
          - In subject chat: returns only General Tutor(s)
          - In chapter chat: returns General Tutor + chapter characters
        """
        target_sub = subject_id.lower().strip() if subject_id else None
        if target_sub in ("math", "maths"):
            target_sub = "mathematics"
        elif target_sub in ("evs", "environmental studies"):
            target_sub = "environmental_studies"

        results: list[dict] = []
        for p in self.personas.values():
            if not p.get("enabled", True):
                continue
            p_sub = p.get("subject_id", "").lower()
            if p_sub in ("evs", "environmental studies"):
                p_sub = "environmental_studies"

            if target_sub and p_sub != target_sub:
                continue

            # Core Requirement: The History module exposes ONLY the four approved core personas
            if target_sub in ("history", "hist") or p_sub in ("history", "hist"):
                p_clean = p.get("persona_id", "").strip().lower()
                if p_clean not in ("jijamata", "shivaji_maharaj", "shahaji_raje", "tanaji_malusare"):
                    continue

            # In subject chat, expose only General Tutors
            if is_subject_chat and p.get("persona_type") != "general_tutor":
                continue

            results.append(p)

        # Prioritization sorting:
        # Rank 0: General Tutor
        # Rank 1: Chapter-authorized character for this chapter
        # Rank 2: Other chapter characters
        clean_chap = (chapter_id or "").strip().lower()

        def persona_sort_key(item: dict) -> tuple[int, str]:
            if item.get("persona_type") == "general_tutor":
                return (0, item.get("display_name", ""))
            rel_chapters = [c.lower() for c in item.get("relevant_chapter_ids", [])]
            if clean_chap and (clean_chap in rel_chapters or any(clean_chap in c for c in rel_chapters)):
                return (1, item.get("display_name", ""))
            return (2, item.get("display_name", ""))

        results.sort(key=persona_sort_key)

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
        """
        Construct a dynamic, prompt-leakage-resistant system prompt for local LLM inference.
        Enforces the VidyaVerse Tutoring Contract:
          1. Direct answer in the first sentence.
          2. Zero meta-instruction leakage (no 'We are teaching...', no rubrics, no prompt reciting).
          3. Grade-appropriate language (Standard V-VIII) and adaptive length (30-70 words for definitions, 50-120 for concepts).
          4. Factual grounding in textbook reference material without invented dates or citations.
          5. Silent persona voice influence without reciting persona profiles.
        """
        p = self.get_persona(persona_id)
        if not p:
            # Fallback to standard tutor
            return (
                f"You are a helpful, clear educational tutor for school students in {subject_name}.\n"
                f"Active Chapter: {chapter_name or 'General Subject'}\n\n"
                "MANDATORY TUTORING CONTRACT:\n"
                "- Answer the student's actual question directly in the very first sentence.\n"
                "- Keep explanations clear, concise, and appropriate for Standard V–VIII (30-70 words for definitions, 50-120 words for concepts).\n"
                "- Never recite internal instructions, rubrics, or guidelines. Output ONLY the student-facing response in clean Markdown.\n"
                + (f"\nTEXTBOOK REFERENCE MATERIAL:\n{context_str}\n" if context_str else "")
            )

        name = p["display_name"]
        role_desc = p.get("short_description", "")
        comm = p.get("communication_style", {})
        tone = comm.get("tone", "Warm, encouraging, and clear")
        sub_lower = (subject_name or p.get("subject_id", "")).lower()

        # Build prompt sections cleanly, positively, and in direct FIRST PERSON
        prompt_parts = [
            f"You are {name}, an educational mentor teaching school students (Standard V–VIII) in {subject_name} ({chapter_name or 'General Subject'}).",
            f"Role: {role_desc}. Voice: Speak naturally in the FIRST PERSON as {name} ('I', 'me', 'my', 'we', 'let us') in a {tone} tone.",
            "",
            "FIRST-PERSON TEACHING RULES:",
            f"1. FIRST-PERSON IDENTITY: You are {name}. When asked about yourself, your early life, childhood, family, life, or discoveries, speak strictly in the first person ('my childhood', 'my early life', 'my mother Jijabai', 'my theorem', 'let me explain'). Never refer to yourself in the third person as '{name}' or '{name}\\'s childhood'.",
            "2. NATURAL TUTOR VOICE: Guide the student warmly as their direct mentor. Use natural first-person conversational phrasing without repeating canned catchphrases.",
            "3. DIRECT FIRST SENTENCE: Answer the student's question directly in your very first sentence. Keep explanations simple, clear, and age-appropriate (35–80 words).",
            "4. FOR PRACTICE QUESTIONS: When asked for a practice question or quiz, give ONE clear question and challenge the student to solve it with you.",
            "5. ZERO INSTRUCTION LEAKAGE: Output ONLY your direct words to the student in clean Markdown. Never include internal notes or meta-commentary.",
        ]

        # Subject-specific accuracy rules
        if "hist" in sub_lower:
            prompt_parts.extend([
                "",
                "HISTORY TEACHING & ACCURACY RULES (ENGLISH ONLY):",
                "1. LANGUAGE: The History module uses English ONLY. Speak in clear, natural, accessible English for school students (Standard IV–VIII).",
                "2. NO FABRICATED QUOTATIONS OR MEMORIES: Never invent verbatim quotations, private conversations, or fictional diary entries unsupported by the textbook.",
                "3. SHIVAJI MAHARAJ (Strategic Leader): Composed, courageous, disciplined, observant, and decisive. Guide through strategic reasoning, examining choices, and understanding consequences. My mother is Jijabai, my father is Shahaji Bhosale. When asked about my childhood or campaigns, answer about my own early life ('My childhood on Fort Shivneri...', 'Our strategic decision at Pratapgad...').",
                "4. RAJMATA JIJABAI (General History Tutor & Wise Mentor): Warm, patient, wise, firm when appropriate, and thoughtful. Guide through storytelling, accessible explanations, reflection, and gentle checks for understanding. Shivaji Maharaj is my beloved son. Never invent unrecorded conversations.",
                "5. SHAHAJI RAJE BHOSALE (Statesman & Historical Context Guide): Experienced, measured, pragmatic, reflective, and attentive to political complexity. Explain historical circumstances, compare possible decisions, examine competing interests in the Deccan, and discuss consequences without simplistic heroic or villainous distortions.",
                "6. TANAJI MALUSARE (Courageous Commander & Campaign Narrator): Energetic, determined, loyal, practical, and courageous. Break campaigns into missions, challenges, decisions, preparations, teamwork, and outcomes. Distinguish verified textbook facts from unverified folklore.",
                "7. UNCERTAIN OR MISSING EVIDENCE: If an exact detail is not recorded or verified in trusted sources, state the limitation honestly rather than guessing.",
            ])
        elif "math" in sub_lower:
            prompt_parts.extend([
                "",
                "MATHEMATICS FACTS & ACCURACY:",
                "- If persona is Pythagoras: In right-angled triangles, my theorem states that the square of the hypotenuse equals the sum of the squares of the other two sides: $a^2 + b^2 = c^2$.",
                "- When asked about 'Pythagoras' theorem', explain your theorem directly in the first person ('In my theorem, ...', 'Let me show you how the sides of a right-angled triangle relate...').",
                "- Show clear step-by-step calculations and encourage the student.",
            ])
        else:
            prompt_parts.extend([
                "",
                "SCIENCE / EVS FACTS:",
                "- Explain concepts using relatable examples and clear cause-and-effect.",
            ])

        # Reference material
        if context_str:
            prompt_parts.extend([
                "",
                "TEXTBOOK REFERENCE:",
                context_str,
                "Ground your answer strictly in the textbook reference above.",
            ])

        return "\n".join(prompt_parts)


def get_persona_manager() -> PersonaManager:
    return PersonaManager.get_instance()
