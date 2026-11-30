"""
VidyaVerse Dynamic Follow-Up Action Recommendation Service
==========================================================
Provides allowlisted, contextual, and validated follow-up recommendations
tailored to the student's question, the response just given, the active persona,
verified textbook evidence, and recent conversational history.
"""

from typing import Optional, Any
from pydantic import BaseModel, Field
import re
from backend.schemas import RecommendedAction


# ── Action Catalogue ──────────────────────────────────────────────────────────

ALLOWLISTED_ACTION_IDS = {
    "explore_causes",
    "what_happened_next",
    "build_timeline",
    "historical_context",
    "compare_decisions",
    "explore_figure_role",
    "simplify_explanation",
    "view_textbook_evidence",
    "examine_uncertainty",
    "exam_ready_answer",
    "practice_knowledge_check",
    "start_verified_quiz",
    "review_mistake",
    "explore_related_concept",
    "student_follow_up",
}


class RecommendationResult(BaseModel):
    heading: str
    actions: list[RecommendedAction]


# ── Action Recommendation Engine ──────────────────────────────────────────────

class ActionRecommendationEngine:
    """
    Context-aware engine generating high-quality follow-up actions without
    randomized or repetitive fixed choices.
    """

    @classmethod
    def generate_recommendations(
        cls,
        query: str,
        answer: str,
        subject_id: str = "history",
        chapter_id: Optional[str] = None,
        chapter_title: Optional[str] = None,
        persona: Optional[dict] = None,
        sources: Optional[list] = None,
        recent_action_ids: Optional[list[str]] = None,
    ) -> RecommendationResult:
        query_lower = (query or "").lower().strip()
        answer_lower = (answer or "").lower().strip()
        persona_id = (persona.get("persona_id") if persona else "") or ""
        sources_list = sources or []
        has_evidence = len(sources_list) > 0
        recent_ids = set(recent_action_ids or [])

        # 1. Determine Dynamic Section Heading
        heading = cls._select_heading(query_lower, answer_lower, persona_id, has_evidence)

        # 2. Select Candidate Actions based on Semantic Context
        candidates: list[RecommendedAction] = []

        # Scenario A: Military decision / strategy / battles (Shivaji, Tanaji, forts, battles)
        if any(w in query_lower or w in answer_lower for w in ["strategy", "decision", "battle", "siege", "attack", "fort", "war", "campaign", "treaty"]):
            if persona_id == "shivaji_maharaj":
                candidates.extend([
                    RecommendedAction(
                        action_id="explore_causes",
                        label="What other choices were available?",
                        prompt="What other strategic choices were available before making this decision?",
                    ),
                    RecommendedAction(
                        action_id="what_happened_next",
                        label="What happened next?",
                        prompt="What happened immediately after this strategic event?",
                    ),
                    RecommendedAction(
                        action_id="build_timeline",
                        label="See the events in order",
                        prompt="Can you provide a brief chronological sequence of these events?",
                    ),
                    RecommendedAction(
                        action_id="practice_knowledge_check",
                        label="Test my understanding",
                        prompt="Could you ask me a short question to test my understanding of this decision?",
                    ),
                ])
            elif persona_id == "tanaji_malusare":
                candidates.extend([
                    RecommendedAction(
                        action_id="explore_causes",
                        label="Explore the mission preparations",
                        prompt="How did the Mavlas prepare for this daring mission and overcome the challenges?",
                    ),
                    RecommendedAction(
                        action_id="what_happened_next",
                        label="What happened next in the campaign?",
                        prompt="What was the outcome of this campaign and what happened next?",
                    ),
                    RecommendedAction(
                        action_id="explore_figure_role",
                        label="Explore the role of companions",
                        prompt="Who were the key comrades and what roles did they play?",
                    ),
                    RecommendedAction(
                        action_id="start_verified_quiz",
                        label="Quiz me on this mission",
                        prompt="Test my knowledge of this campaign with a factual question.",
                    ),
                ])
            else:
                candidates.extend([
                    RecommendedAction(
                        action_id="explore_causes",
                        label="Why was this decision taken?",
                        prompt="What were the main reasons and objectives behind this historical decision?",
                    ),
                    RecommendedAction(
                        action_id="what_happened_next",
                        label="What happened next?",
                        prompt="What were the consequences and what happened next?",
                    ),
                    RecommendedAction(
                        action_id="build_timeline",
                        label="Trace the timeline",
                        prompt="List the key events of this campaign in chronological order.",
                    ),
                    RecommendedAction(
                        action_id="practice_knowledge_check",
                        label="Check my understanding",
                        prompt="Ask me a quick question on this historical event.",
                    ),
                ])

        # Scenario B: Statesman / Political alliances / Diplomacy (Shahaji Raje, Nizamshahi, Adilshahi)
        elif persona_id == "shahaji_raje" or any(w in query_lower or w in answer_lower for w in ["sultan", "nizamshah", "adilshah", "mughal", "jagir", "politics", "alliance", "house of bhonsales"]):
            candidates.extend([
                RecommendedAction(
                    action_id="historical_context",
                    label="Explore the Deccan political background",
                    prompt="What was the wider political situation between the Nizamshahi, Adilshahi, and Mughals at this time?",
                ),
                RecommendedAction(
                    action_id="compare_decisions",
                    label="Compare political choices",
                    prompt="How did Maratha Sardars navigate their choices between rival Deccan sultanates?",
                ),
                RecommendedAction(
                    action_id="what_happened_next",
                    label="How did this affect Swaraj?",
                    prompt="How did these early circumstances influence the future founding of Swaraj?",
                ),
                RecommendedAction(
                    action_id="practice_knowledge_check",
                    label="Check key facts",
                    prompt="Ask me a question to test my grasp of these political circumstances.",
                ),
            ])

        # Scenario C: Moral guidance, saints, upbringing, welfare (Jijamata, saints, childhood)
        elif persona_id == "jijamata" or any(w in query_lower or w in answer_lower for w in ["childhood", "mother", "jijabai", "saint", "moral", "rayat", "welfare", "upbringing", "justice"]):
            candidates.extend([
                RecommendedAction(
                    action_id="historical_context",
                    label="Why was this important for the people?",
                    prompt="How did this bring relief and justice to the common people (Rayat)?",
                ),
                RecommendedAction(
                    action_id="simplify_explanation",
                    label="Explain in simpler terms",
                    prompt="Could you explain this story in simpler words with a relatable lesson?",
                ),
                RecommendedAction(
                    action_id="what_happened_next",
                    label="What happened next?",
                    prompt="What happened next in this inspiring journey?",
                ),
                RecommendedAction(
                    action_id="practice_knowledge_check",
                    label="Ask a reflection question",
                    prompt="Could you give me a thoughtful question to reflect on this historical lesson?",
                ),
            ])

        # Scenario D: Exam revision / marks / definition questions
        elif any(w in query_lower for w in ["exam", "marks", "define", "what is", "give reason", "summarise", "summary"]):
            candidates.extend([
                RecommendedAction(
                    action_id="exam_ready_answer",
                    label="Format as a 3-mark exam answer",
                    prompt="Please format this as a point-by-point 3-mark exam answer suitable for school tests.",
                ),
                RecommendedAction(
                    action_id="simplify_explanation",
                    label="Make it shorter for quick revision",
                    prompt="Can you summarize this into 2 concise revision bullet points?",
                ),
                RecommendedAction(
                    action_id="explore_causes",
                    label="Identify the key causes",
                    prompt="What are the essential cause-and-effect points an examiner looks for?",
                ),
                RecommendedAction(
                    action_id="start_verified_quiz",
                    label="Test me on these points",
                    prompt="Give me a practice exam question based on these facts.",
                ),
            ])

        # Scenario E: Uncertainty / Disputed / Missing evidence / Legends
        elif any(w in query_lower or w in answer_lower for w in ["definitely true", "exact words", "quote", "legend", "dispute", "unrecorded", "uncertain", "not verified"]):
            candidates.extend([
                RecommendedAction(
                    action_id="examine_uncertainty",
                    label="What is confirmed vs legend?",
                    prompt="What parts of this account are confirmed by reliable records versus later popular folklore?",
                ),
                RecommendedAction(
                    action_id="historical_context",
                    label="What do textbooks confirm?",
                    prompt="What does our textbook state definitively about this event?",
                ),
                RecommendedAction(
                    action_id="simplify_explanation",
                    label="Summarize established facts",
                    prompt="Summarize the core established historical facts simply.",
                ),
            ])

        # Scenario F: Generic / Default Fallback Actions
        if not candidates:
            candidates.extend([
                RecommendedAction(
                    action_id="explore_causes",
                    label="Why did this happen?",
                    prompt="What were the main reasons and background behind this?",
                ),
                RecommendedAction(
                    action_id="what_happened_next",
                    label="What happened next?",
                    prompt="What happened after this event?",
                ),
                RecommendedAction(
                    action_id="simplify_explanation",
                    label="Explain more simply",
                    prompt="Could you explain this in simpler words for a school student?",
                ),
                RecommendedAction(
                    action_id="practice_knowledge_check",
                    label="Check my understanding",
                    prompt="Ask me a question to check if I understood this correctly.",
                ),
            ])

        # 3. Evidence-Aware Filtering & Injection
        # If evidence exists and is verified, include textbook evidence action
        if has_evidence and not any(c.action_id == "view_textbook_evidence" for c in candidates):
            # Insert textbook evidence action at position 2 or 3
            ref = sources_list[0]
            ch_name = getattr(ref, "chapter_title", None) or (ref.get("chapter_title") if isinstance(ref, dict) else "Textbook")
            page = getattr(ref, "page_number", None) or (ref.get("page_number") if isinstance(ref, dict) else "")
            evidence_action = RecommendedAction(
                action_id="view_textbook_evidence",
                label="View textbook evidence",
                prompt=f"Show verified textbook passage from {ch_name}",
                action_type="evidence_modal",
                context={"chapter_title": ch_name, "page_number": page},
            )
            # Insert into candidates if room
            if len(candidates) >= 2:
                candidates.insert(1, evidence_action)
            else:
                candidates.append(evidence_action)

        # 4. De-duplicate, validate allowlist, filter against recent turns, and enforce maximum 4 items
        selected: list[RecommendedAction] = []
        seen_ids: set[str] = set()

        # Prioritize candidates not recently shown on immediate preceding turn
        fresh_candidates = [c for c in candidates if c.action_id not in recent_ids and c.action_id in ALLOWLISTED_ACTION_IDS]
        fallback_candidates = [c for c in candidates if c.action_id in ALLOWLISTED_ACTION_IDS]

        for cand in fresh_candidates + fallback_candidates:
            if cand.action_id in seen_ids:
                continue
            # Double check evidence constraint: never offer view_textbook_evidence if no evidence
            if cand.action_id == "view_textbook_evidence" and not has_evidence:
                continue
            seen_ids.add(cand.action_id)
            selected.append(cand)
            if len(selected) >= 4:
                break

        # Ensure at least 2 safe recommendations always exist
        if len(selected) < 2:
            safe_fallbacks = [
                RecommendedAction(
                    action_id="simplify_explanation",
                    label="Explain more simply",
                    prompt="Could you explain this in simpler words?",
                ),
                RecommendedAction(
                    action_id="practice_knowledge_check",
                    label="Check my understanding",
                    prompt="Ask me a quick question on this topic.",
                ),
            ]
            for sf in safe_fallbacks:
                if sf.action_id not in seen_ids and len(selected) < 4:
                    seen_ids.add(sf.action_id)
                    selected.append(sf)

        return RecommendationResult(heading=heading, actions=selected)

    @classmethod
    def _select_heading(cls, query: str, answer: str, persona_id: str, has_evidence: bool) -> str:
        """Select an adaptive, student-friendly heading for the follow-up section."""
        if any(w in query or w in answer for w in ["strategy", "decision", "battle", "siege"]):
            if persona_id == "shivaji_maharaj":
                return "Strategic Choices & Next Steps"
            return "Explore This Event"
        if any(w in query for w in ["exam", "marks", "define", "summary"]):
            return "Review Your Learning"
        if any(w in query or w in answer for w in ["uncertain", "disputed", "legend", "quote"]):
            return "Explore the Evidence"
        if persona_id == "shahaji_raje":
            return "Historical Context & Alliances"
        if persona_id == "tanaji_malusare":
            return "Campaign Mission & Teamwork"
        if persona_id == "jijamata":
            return "Reflections on Swaraj"
        if has_evidence:
            return "Go Deeper"
        return "Check Your Understanding"


def get_recommendations_for_response(
    query: str,
    answer: str,
    subject_id: str = "history",
    chapter_id: Optional[str] = None,
    chapter_title: Optional[str] = None,
    persona: Optional[dict] = None,
    sources: Optional[list] = None,
    recent_action_ids: Optional[list[str]] = None,
) -> RecommendationResult:
    return ActionRecommendationEngine.generate_recommendations(
        query=query,
        answer=answer,
        subject_id=subject_id,
        chapter_id=chapter_id,
        chapter_title=chapter_title,
        persona=persona,
        sources=sources,
        recent_action_ids=recent_action_ids,
    )
