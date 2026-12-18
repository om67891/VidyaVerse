"""Deterministic TaskPlan Router & Pronoun/Follow-Up Resolver."""
from __future__ import annotations

import re
from typing import Any, Optional

from backend.schemas_v2 import LanguageCode, LengthPreference, ScopeSpec, TaskPlan

_GREETINGS = {"hi", "hello", "hey", "namaste", "good morning", "good evening", "how are you", "who are you"}


def _detect_language(text: str, requested: LanguageCode = "en") -> LanguageCode:
    target = re.search(r"\b(?:translate|answer|reply|explain) (?:\w+ ){0,5}(?:into|in|to) (english|marathi|hindi)\b",text,re.I)
    if target:
        return {"english":"en","marathi":"mr","hindi":"hi"}[target[1].lower()]
    if requested in ("hi", "mr"):
        return requested
    if re.search(r"[\u0900-\u097F]", text or ""):
        # Heuristic Marathi markers vs Hindi
        if any(w in text for w in ("आहे", "तुम्ही", "माझे", "छत्रपती", "काय", "कसे", "सांगा", "धड्याचा", "शब्दार्थ", "सोप्या")):
            return "mr"
        return "hi"
    return requested or "en"


def _detect_length(text: str, pref: LengthPreference) -> LengthPreference:
    q = (text or "").lower()
    if any(k in q for k in ("10 bullets", "ten bullets", "in detail", "detailed", "step-by-step", "step by step", "worked example", "explain everything", "long answer")):
        return "detailed"
    if any(k in q for k in ("short", "brief", "one line", "1 line", "concise", "quick recap")):
        return "short"
    return pref or "standard"


def resolve_standalone_query(
    raw_text: str,
    recent_messages: list[dict[str, Any]],
    persona_name: Optional[str] = None,
) -> tuple[str, list[str]]:
    """
    Expand conversational follow-ups ('more detail', 'explain second one', 'draw it', 'your sons')
    using ONLY trusted recent topic entities, preserving the user's explicit directive.
    """
    q = (raw_text or "").strip()
    ql = q.lower()
    entities: list[str] = []

    last_user = next((m.get("content", "") for m in reversed(recent_messages) if m.get("role") == "user"), "")
    last_asst = next((m.get("content", "") for m in reversed(recent_messages) if m.get("role") == "assistant"), "")

    # Extract named items from bullet/numbered lists if user asks "explain second one"
    ordinal_match = re.search(r"\b(first|second|third|fourth|1st|2nd|3rd|4th)\b", ql)
    if ordinal_match and last_asst:
        idx_map = {"first": 0, "1st": 0, "second": 1, "2nd": 1, "third": 2, "3rd": 2, "fourth": 3, "4th": 3}
        target_idx = idx_map.get(ordinal_match.group(1), 0)
        lines = [re.sub(r"^[\s\d\.\-\*\•]+", "", ln).strip() for ln in last_asst.splitlines() if re.match(r"^\s*(?:\d+[\.\)]|[\-\*\•])\s+", ln)]
        if 0 <= target_idx < len(lines):
            picked = lines[target_idx][:120]
            entities.append(picked)
            q = f"{raw_text} (focusing specifically on: {picked})"

    # Pronouns referencing current persona
    if persona_name and re.search(r"\b(you|your|yourself)\b", ql) and any(k in ql for k in ("son", "sons", "child", "children", "brother", "brothers", "father", "mother", "wife", "childhood", "fort", "campaign")):
        entities.append(persona_name)
        q = f"{persona_name}: {q}"

    # "draw it" / "add more" / "more detail" / "what about ..."
    if any(k in ql for k in ("draw it", "continue", "explain simply", "more examples", "bullets", "give an example", "explain that", "आणखी", "और बताओ", "more detail", "add more", "elaborate", "explain more", "what about")) and len(q.split()) <= 10 and last_user:
        q = f"{raw_text} (continuing previous topic: {last_user[:140]})"
        entities.append(last_user[:80])

    if last_user and len(ql.split()) <= 12 and re.search(
        r"\b(?:its|that|this method|previous|numerical example|simplify|expand|translate|more detail)\b|सरल|सोप्या|शब्दार्थ", ql
    ):
        topic = next((m["content"] for m in reversed(recent_messages) if m.get("role")=="user"
                      and not re.search(r"(?i)\b(?:its|that|example|previous|expand|translate|simplify)\b",m.get("content",""))),last_user)
        q = f"{raw_text} (continuing previous topic: {topic[:140]})"
        entities.append(topic[:80])
    return q, entities


def build_task_plan(
    text: str,
    scope: ScopeSpec,
    recent_messages: list[dict[str, Any]],
    persona_id: str,
    persona_name: Optional[str] = None,
    language: LanguageCode = "en",
    length_preference: LengthPreference = "standard",
) -> tuple[TaskPlan, str]:
    ql = (text or "").strip().lower()
    clean_words = re.sub(r"[^\w\s]", "", ql).split()
    eff_lang = _detect_language(text, language)
    eff_len = _detect_length(text, length_preference)
    standalone_q, ref_entities = resolve_standalone_query(text, recent_messages, persona_name=persona_name)

    needs_rag = True
    needs_math = False
    needs_visual = False
    visual_kind: Optional[str] = None
    allowed_tools = ["rag_search"]
    intent = "curriculum_qa"

    # Greeting detection
    if ql in _GREETINGS or (len(clean_words) <= 5 and re.match(r"^(?:hi|hello|hey|namaste)\b",ql) and "example" not in ql and "explain" not in ql):
        intent = "greeting"
        needs_rag = False
        allowed_tools = []
    elif any(
        p in ql
        for p in (
            "main topics", "what is this chapter about",
            "main topic",
            "topics here",
            "topics covered",
            "list the topics",
            "list topics",
            "which chapters",
            "list chapters",
            "list the chapters",
            "chapters covered",
            "all chapters",
            "table of contents",
            "chapter outline",
            "syllabus of this",
        )
    ) and not any(k in ql for k in ("explain ", "solve ", "prove ", "calculate ", "compare ", "10 bullet")):
        intent = "curriculum_navigation"
        needs_rag = False
        allowed_tools = ["curriculum_manifest"]
    elif any(k in ql for k in ("quiz", "test me", "practice question", "practise chapter")):
        intent = "quiz_practice"
        needs_rag = not bool(scope.chapter_id)
    elif any(k in ql for k in ("hint", "don't tell the answer", "do not give answer", "stuck on")):
        intent = "hint"
    elif any(k in ql for k in ("draw", "diagram", "plot", "graph", "triangle", "angle", "tangent", "family tree", "timeline", "map", "periodic", "wind", "pressure", "fraction", "animal cell", "median", "apollonius")):
        needs_visual = True
        allowed_tools.append("visual_spec")
        if "family tree" in ql:
            intent = "diagram_request"
            visual_kind = "family_tree"
            allowed_tools.append("entity_graph")
        elif "timeline" in ql:
            intent = "when_timeline"
            visual_kind = "timeline"
        elif "map" in ql or "fort" in ql:
            intent = "diagram_request"
            visual_kind = "map_view"
        elif "periodic" in ql or "atom" in ql or "heart" in ql or "cell" in ql:
            intent = "diagram_request"
            visual_kind = "science_diagram"
        elif any(w in ql for w in ("wind", "pressure", "temperature", "monsoon")):
            intent = "diagram_request"
            visual_kind = "weather_simulation"
        elif any(w in ql for w in ("angle", "45", "90", "120", "triangle", "tangent", "plot", "coordinate", "sin ", "cos ", "tan ", "cylinder", "cone", "fraction")):
            intent = "math_solve"
            needs_math = True
            visual_kind = "math_svg"
            allowed_tools.append("sympy_solver")
    elif scope.subject_id == "mathematics" or any(k in ql for k in ("hypotenuse", "pythagoras", "apollonius", "median", "scale factor", "similar triangle", "sin ", "cos ", "tan ", "cylinder", "volume", "distance between", "percent", "decimal", "multiply", "7 x 8", "7*8")):
        intent = "math_solve"
        needs_math = True
        needs_visual = any(w in ql for w in ("triangle", "tangent", "distance", "plot", "sin", "cos", "cylinder", "fraction", "percent", "3/4"))
        visual_kind = "math_svg" if needs_visual else None
        allowed_tools.extend(["sympy_solver", "visual_spec"] if needs_visual else ["sympy_solver"])
    elif any(k in ql for k in ("son", "sons", "brother", "brothers", "mother", "father", "wife", "childhood", "who was", "who is", "sambhaji", "soyarabai")):
        intent = "factual_bio"
        allowed_tools.append("entity_graph")
    elif any(k in ql for k in ("main topic", "main topics", "what is this chapter about", "summary", "summarise", "summarize", "overview", "why was", "why important")):
        intent = "overview_summary" if "topic" in ql or "summar" in ql or "overview" in ql else "why_causes"
    elif "quiz" in ql or "test me" in ql:
        intent = "quiz_practice"
        allowed_tools.append("quiz_generator")
    elif any(k in ql for k in ("compare", "difference between", "vs ")):
        intent = "compare"
    elif any(k in ql for k in ("step by step", "worked example", "how to", "method")):
        intent = "how_method"
    elif any(k in ql for k in ("smartphone", "internet", "laptop", "mobile phone", "computer")) and scope.subject_id in ("history", "evs"):
        intent = "out_of_curriculum_gap"

    plan = TaskPlan(
        intent=intent,
        scope=scope,
        language=eff_lang,
        length_preference=eff_len,
        needs_rag=needs_rag,
        needs_math_solver=needs_math,
        needs_visual=needs_visual,
        visual_kind=visual_kind,
        referenced_entities=ref_entities,
        allowed_tools=allowed_tools,
        effort="high" if (needs_math or eff_len == "detailed") else "low" if intent == "greeting" else "medium",
    )
    return plan, standalone_q
