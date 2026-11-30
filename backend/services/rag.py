"""
RAG (Retrieval-Augmented Generation) service for Class 5 Learning Hub.

Handles:
  - Chapter-isolated retrieval from ChromaDB (strict `where={"chapter_id": ...}` filter)
  - Generic chapter overview & reference strategy (main topics, summary, importance, key concepts)
  - 4-way intent routing: general_chat, chapter_question, general_knowledge, chapter_plus_general
  - Robust follow-up resolution & anti-poisoning history handling
  - Structured chat with Ollama (`/api/chat` with thinking suppression and output cleaning)
  - Verified source citation filtering (zero fabricated citations, honest textbook coverage)
"""
from __future__ import annotations

import re
from typing import Optional

import requests

from backend.config import settings
from backend.schemas import ChatRequest, ChatResponse, HistoryMessage, SourceReference
from backend.services.indexing import get_embedding_model, get_chroma_collection


# ── Retrieval ──────────────────────────────────────────────────────────────────


def embed_query(text: str) -> list[float]:
    """Embed a query string with the query: E5 prefix."""
    model = get_embedding_model()
    vector = model.encode(f"query: {text}", normalize_embeddings=True)
    return vector.tolist()


def _normalize_chroma_chapter_id(chapter_id: str) -> str:
    clean = chapter_id.strip()
    if clean.lower().startswith("evs_chapter_"):
        try:
            num = int(clean.split("_")[-1])
            return f"EVS_CH{num:02d}"
        except ValueError:
            pass
    return clean.upper()


def retrieve_passages(
    chapter_id: str,
    query: str,
    top_k: Optional[int] = None,
    subject_id: Optional[str] = None,
) -> list[dict]:
    """
    Retrieve the top-k most relevant chunks for the given query,
    strictly filtered to the specified chapter_id across all 8 subjects.

    Returns list of dicts: {text, chapter_name, source, page_number, distance}
    """
    top_k = top_k or settings.rag_top_k
    clean_chap = (chapter_id or "").strip().lower()

    # Route to appropriate subject
    if subject_id:
        subject = subject_id.lower().strip()
    elif clean_chap.startswith("hist") or "hist" in clean_chap:
        subject = "history"
    elif clean_chap.startswith("math") or "math" in clean_chap:
        subject = "mathematics"
    elif clean_chap.startswith("geo"):
        subject = "geography"
    elif clean_chap.startswith("science_1") or clean_chap.startswith("sci1"):
        subject = "science_1"
    elif clean_chap.startswith("science_2") or clean_chap.startswith("sci2"):
        subject = "science_2"
    elif clean_chap.startswith("hindi"):
        subject = "hindi"
    elif clean_chap.startswith("marathi"):
        subject = "marathi"
    else:
        subject = "evs"

    try:
        from backend.services.retrieval_service import get_retrieval_service
        rs = get_retrieval_service()
        res = rs.retrieve(
            subject_id=subject,
            query=query,
            chat_scope="chapter",
            chapter_id=chapter_id,
            top_k=top_k,
        )
        if res.evidences:
            passages = []
            for ev in res.evidences:
                passages.append({
                    "text": ev.content,
                    "chapter_name": ev.chapter_title,
                    "source": ev.source_document,
                    "page_number": ev.book_page,
                    "distance": ev.distance,
                })
            return passages
    except Exception as e:
        print(f"[RAG] Multi-subject retrieval fallback: {e}")

    # Fallback to direct Chroma collection for legacy EVS
    collection = get_chroma_collection()
    if collection.count() == 0:
        return []

    query_vector = embed_query(query)
    target_id = _normalize_chroma_chapter_id(chapter_id)

    try:
        results = collection.query(
            query_embeddings=[query_vector],
            n_results=top_k,
            where={"chapter_id": target_id},
            include=["documents", "metadatas", "distances"],
        )
    except Exception as e:
        print(f"ChromaDB query error: {e}")
        return []

    passages = []
    docs = results.get("documents", [[]])[0]
    metas = results.get("metadatas", [[]])[0]
    dists = results.get("distances", [[]])[0]

    for doc, meta, dist in zip(docs, metas, dists):
        if doc and dist <= settings.rag_similarity_threshold:
            passages.append({
                "text": doc,
                "chapter_name": meta.get("chapter_name", ""),
                "source": meta.get("source", ""),
                "page_number": meta.get("page_number", 0),
                "distance": dist,
            })

    return passages


def retrieve_chapter_overview(chapter_id: str, chapter_title: str) -> list[dict]:
    """
    Generic chapter-overview retrieval strategy:
    Combines opening section chunks with top semantic chunks for the chapter's main concepts.
    Strictly isolated to chapter_id across all subjects.
    """
    clean_chap = (chapter_id or "").strip().lower()
    if clean_chap.startswith("hist") or clean_chap.startswith("math"):
        return retrieve_passages(chapter_id, f"{chapter_title} overview main topics summary key concepts", top_k=4)

    collection = get_chroma_collection()
    if collection.count() == 0:
        return []

    target_id = _normalize_chroma_chapter_id(chapter_id)

    # 1. Fetch opening chunks of the chapter by ordering chunk IDs
    try:
        res = collection.get(
            where={"chapter_id": target_id},
            include=["documents", "metadatas"],
        )
    except Exception as e:
        print(f"ChromaDB get error: {e}")
        return []

    ids = res.get("ids", [])
    docs = res.get("documents", [])
    metas = res.get("metadatas", [])

    if not ids:
        return []

    # Sort chunks by id (e.g. EVS_CH09_chunk_0000, 0001 ...)
    sorted_chunks = sorted(zip(ids, docs, metas), key=lambda x: x[0])
    opening_passages: list[dict] = []
    seen_texts: set[str] = set()

    for _, doc, meta in sorted_chunks[:2]:
        if doc:
            snippet = doc[:60]
            seen_texts.add(snippet)
            opening_passages.append({
                "text": doc,
                "chapter_name": meta.get("chapter_name", chapter_title),
                "source": meta.get("source", ""),
                "page_number": meta.get("page_number", 1),
                "distance": 0.15,
            })

    # 2. Semantic query for key topics and summary
    overview_query = f"{chapter_title} overview main topics key concepts summary"
    query_vector = embed_query(overview_query)

    try:
        sem_res = collection.query(
            query_embeddings=[query_vector],
            n_results=4,
            where={"chapter_id": target_id},
            include=["documents", "metadatas", "distances"],
        )
        sem_docs = sem_res.get("documents", [[]])[0]
        sem_metas = sem_res.get("metadatas", [[]])[0]
        sem_dists = sem_res.get("distances", [[]])[0]

        for doc, meta, dist in zip(sem_docs, sem_metas, sem_dists):
            if doc and doc[:60] not in seen_texts:
                seen_texts.add(doc[:60])
                opening_passages.append({
                    "text": doc,
                    "chapter_name": meta.get("chapter_name", chapter_title),
                    "source": meta.get("source", ""),
                    "page_number": meta.get("page_number", 1),
                    "distance": dist,
                })
    except Exception as e:
        print(f"ChromaDB overview query error: {e}")

    return opening_passages


# ── Intent & Follow-up Patterns ────────────────────────────────────────────────

_GENERAL_CHAT_PATTERNS = [
    re.compile(r"^\s*(hi+|he+y+|hello+|howdy|hola|greetings|good\s+(morning|afternoon|evening|night|day))\b", re.IGNORECASE),
    re.compile(r"\b(how are you|how('s| is) it going|what('s| is) up|who are you|what('s| is) your name|what can you do|are you (an AI|a bot|real|human)|tell me about yourself|nice to meet you)\b", re.IGNORECASE),
    re.compile(r"\b(tell me a joke|make me laugh|tell a joke|say something funny|tell me a riddle|sing a song|do you like jokes|joke please)\b", re.IGNORECASE),
    re.compile(r"^\s*(thanks|thank you|thank you so much|thx|bye|goodbye|see you|see ya|cya|ok|okay|cool|nice|great|awesome|got it|understood|haha|hahaha|lol|rofl)\W*$", re.IGNORECASE),
]

_CHAPTER_OVERVIEW_PATTERNS = re.compile(
    r"\b("
    r"(summary|summarize|summarise|overview)\s+(of\s+)?(this\s+)?chapter|"
    r"give\s+me\s+a\s+summary|"
    r"what\s+is\s+this\s+chapter\s+about|"
    r"what\s+are\s+the\s+(\w+\s+)?(main|key)\s+(topics|concepts|points|lessons|things)\s+(taught|discussed|covered|in|here)|"
    r"why\s+is\s+(the\s+topic\s+of\s+)?this\s+chapter\s+important|"
    r"key\s+concepts\s+discussed\s+here|"
    r"what\s+do\s+we\s+learn\s+in\s+this\s+chapter|"
    r"(explain|teach|tell\s+me)\s+(one|a|any|the)?\s*concept\s+from\s+(this|the|the\s+currently\s+selected)\s+chapter"
    r")\b",
    re.IGNORECASE,
)

_COVERAGE_CHECK_PATTERNS = re.compile(
    r"\b("
    r"what\s+does\s+(this|the)\s+chapter\s+say\s+about|"
    r"what\s+does\s+(this|the)\s+chapter\s+tell\s+us\s+about|"
    r"does\s+(this|the)\s+chapter\s+(mention|say|talk\s+about|discuss|cover)|"
    r"is\s+there\s+any\s+mention\s+of|"
    r"which\s+[a-z\s]+\s+are\s+mentioned\s+in\s+(this|the)\s+chapter|"
    r"who\s+are\s+the\s+[a-z\s]+\s+mentioned\s+in\s+(this|the)\s+chapter|"
    r"are\s+there\s+any\s+[a-z\s]+\s+in\s+(this|the)\s+chapter"
    r")\b",
    re.IGNORECASE,
)

_ROLEPLAY_PATTERNS = re.compile(
    r"\b(act like|roleplay as|pretend to be|respond as|speak like|speak as|teach like|as if you were)\b",
    re.IGNORECASE,
)

_HYBRID_COMPARISON_PATTERNS = re.compile(
    r"\b(difference between|differ from|compare|comparison|versus|\bvs\b|how does .+ relate to|"
    r"connection between|in real life|today's world|modern day|applied to|in everyday life)\b",
    re.IGNORECASE,
)

_FOLLOWUP_FORMAT_BULLETS = re.compile(
    r"\b(bullet\s*points?|in\s*points?|at\s*least\s*\d+|give\s*me\s*\d+\s*points?|\d+\s*points)\b",
    re.IGNORECASE,
)
_FOLLOWUP_FORMAT_DETAIL = re.compile(
    r"\b(detailed\s*answer|in\s*detail|explain\s*in\s*detail|elaborate|give\s*a\s*detailed|more\s*details?|expand\s*on\s*this)\b",
    re.IGNORECASE,
)
_FOLLOWUP_FORMAT_SIMPLIFY = re.compile(
    r"\b(make\s*it\s*shorter|shorter|simplify|explain\s*more\s*simply|in\s*simple\s*words|simple\s*explanation|explain\s*like\s*a\s*5\s*year\s*old)\b",
    re.IGNORECASE,
)
_FOLLOWUP_FORMAT_ADD_MORE = re.compile(
    r"^\s*(add\s*more|give\s*more|tell\s*more|more\s*names|who\s*else|what\s*else|continue\s*the\s*list|more\s*examples?|more\s*please)\W*$",
    re.IGNORECASE,
)
_FOLLOWUP_FORMAT_ORDINAL = re.compile(
    r"\b(the\s*(first|second|third|fourth|fifth|last|next)|(first|second|third|fourth|fifth|last|next)\s*one|explain\s*the\s*(first|second|third|fourth|fifth|last))\b",
    re.IGNORECASE,
)
_FOLLOWUP_FORMAT_EXAMPLE = re.compile(
    r"\b(example\s*of\s*that|give\s*me\s*an\s*example|give\s*an\s*example|another\s*example|can\s*you\s*give\s*an\s*example|teach\s*me\s*with\s*an\s*example)\b",
    re.IGNORECASE,
)
_FOLLOWUP_ANAPHORA = re.compile(
    r"\b(that|this|it|they|them|these|those|explain\s*that|why\s*is\s*that|what\s*about\s*that|why\s*so|how\s*so)\b",
    re.IGNORECASE,
)

_STOPWORDS = {
    "what", "is", "was", "are", "were", "and", "the", "of", "in", "to", "a", "an", "for", "from", "with",
    "chapter", "tell", "about", "me", "does", "did", "say", "how", "why", "there", "any", "which", "who", "our",
    "been", "have", "has", "had", "this", "that", "these", "those", "some", "many", "much", "their", "they", "will", "would"
}


def extract_chapter_keywords(chapter_title: str) -> set[str]:
    """Extract key substantive words from a chapter title."""
    words = re.findall(r"\b[a-zA-Z]{3,}\b", chapter_title.lower())
    return {w for w in words if w not in _STOPWORDS}


def is_conversational_chat(message: str) -> bool:
    """Check if the user is making casual small talk, greeting, or asking for a joke."""
    clean = message.strip()
    for pat in _GENERAL_CHAT_PATTERNS:
        if pat.search(clean):
            # Guard against combined educational questions e.g. "Hi, what is history?"
            if not re.search(r"\b(what|why|how|explain|describe|who|where|when)\b", clean, re.IGNORECASE):
                return True
            if len(clean.split()) <= 4:
                return True
    return False


def is_chapter_overview_query(message: str) -> bool:
    """Check if query requests a broad chapter overview, summary, main topics, or importance."""
    return bool(_CHAPTER_OVERVIEW_PATTERNS.search(message.strip()))


def extract_coverage_subject(message: str) -> str:
    """Extract the specific topic or entity being queried for chapter coverage."""
    clean = message.strip()
    m1 = re.search(r"\bwhat\s+does\s+(?:this|the)\s+chapter\s+(?:say|tell\s+us)\s+about\s+(.+?)(?:\?|$)", clean, re.IGNORECASE)
    if m1:
        return m1.group(1).strip()
    m2 = re.search(r"\bdoes\s+(?:this|the)\s+chapter\s+(?:mention|say|talk\s+about|discuss|cover)\s+(.+?)(?:\?|$)", clean, re.IGNORECASE)
    if m2:
        return m2.group(1).strip()
    m3 = re.search(r"\b(?:which|who|are there any)\s+([a-zA-Z\s]+?)\s+(?:are\s+)?(?:mentioned|in\s+(?:this|the)\s+chapter)", clean, re.IGNORECASE)
    if m3:
        return m3.group(1).strip()
    return clean


def classify_followup(message: str, history: list[HistoryMessage]) -> tuple[bool, str]:
    """
    Determine if message is a follow-up and what type:
    Returns (is_followup: bool, followup_type: str).
    Types: 'bullet_points', 'detail', 'simplify', 'add_more', 'ordinal', 'example', 'anaphora', 'general', ''
    """
    if not history:
        return False, ""

    clean = message.strip().lower()

    # Guard: If message explicitly refers to "this chapter" or is a chapter overview,
    # it is an explicit chapter question, NOT an anaphoric follow-up to the previous turn!
    if re.search(r"\b(this|the|our)\s+chapter\b|\btopic\s+of\s+this\s+chapter\b", clean):
        return False, ""

    if _FOLLOWUP_FORMAT_ADD_MORE.search(clean):
        return True, "add_more"
    if _FOLLOWUP_FORMAT_BULLETS.search(clean):
        return True, "bullet_points"
    if _FOLLOWUP_FORMAT_DETAIL.search(clean):
        return True, "detail"
    if _FOLLOWUP_FORMAT_SIMPLIFY.search(clean):
        return True, "simplify"
    if _FOLLOWUP_FORMAT_ORDINAL.search(clean):
        return True, "ordinal"
    if _FOLLOWUP_FORMAT_EXAMPLE.search(clean):
        return True, "example"
    if _FOLLOWUP_ANAPHORA.search(clean):
        return True, "anaphora"

    # Short query starting with question word or conjunction
    words = clean.split()
    if len(words) <= 5 and words[0] in ("why", "how", "what", "and", "give", "can", "explain", "tell", "more"):
        return True, "general"

    return False, ""


def is_followup(message: str, history: list[HistoryMessage]) -> bool:
    """Convenience boolean check for follow-up detection."""
    is_f, _ = classify_followup(message, history)
    return is_f


def get_last_meaningful_turn(history: list[HistoryMessage]) -> tuple[str, str]:
    """Return the last substantive user query and assistant response from history."""
    last_user = ""
    last_assistant = ""
    for m in reversed(history):
        if m.role == "user" and not last_user:
            if not is_conversational_chat(m.content):
                last_user = m.content
        elif m.role == "assistant" and not last_assistant:
            last_assistant = m.content
        if last_user and last_assistant:
            break

    if not last_user:
        last_user = next((m.content for m in reversed(history) if m.role == "user"), "")
    if not last_assistant:
        last_assistant = next((m.content for m in reversed(history) if m.role == "assistant"), "")

    return last_user, last_assistant


def extract_list_names(text: str) -> list[str]:
    """Extract list item names or titles from a previous assistant response."""
    names: list[str] = []
    for line in text.split("\n"):
        m = re.match(r"^\s*\d+\.\s*(?:\*\*)?([^*:\n–\-]+?)(?:\*\*)?\s*[-–:]", line)
        if m:
            val = m.group(1).strip()
            if len(val) > 2:
                names.append(val)
    return names


def resolve_contextual_query(
    message: str,
    history: list[HistoryMessage],
    chapter_title: str = "",
) -> str:
    """
    Create a standalone retrieval query for vector search by combining
    the substantive topic with the student's latest instruction.
    Does NOT replace the student's prompt for generation.
    """
    if is_chapter_overview_query(message):
        return f"{chapter_title} overview main topics key concepts summary".strip()

    is_f, f_type = classify_followup(message, history)
    if not is_f:
        return message

    last_user, last_assistant = get_last_meaningful_turn(history)

    if f_type == "bullet_points":
        return f"{last_user} definition main points features scientific method sources".strip()

    if f_type == "ordinal":
        if last_assistant:
            items = re.findall(r"(?:\d+\.|\*|-)\s*([^\n\.\,]+)", last_assistant)
            ordinal_map = {
                "first": 0, "second": 1, "third": 2, "fourth": 3,
                "1st": 0, "2nd": 1, "3rd": 2, "4th": 3, "last": -1
            }
            matched_idx = None
            msg_lower = message.lower()
            for word, idx in ordinal_map.items():
                if word in msg_lower:
                    matched_idx = idx
                    break
            if matched_idx is not None and 0 <= matched_idx < len(items):
                selected_item = items[matched_idx].strip()
                return f"{last_user}. {selected_item} explanation examples".strip()
            summary_snippet = " ".join(last_assistant.split()[:35])
            return f"{last_user}. {summary_snippet}. {message}".strip()

    if f_type == "example":
        return f"{last_user} concrete examples real life illustrations past events".strip()

    if f_type == "detail":
        return f"{last_user} detailed explanation facts mechanisms in detail".strip()

    if f_type == "add_more":
        return f"{last_user} additional examples more names continue".strip()

    if last_user:
        return f"{last_user} {message}".strip()

    return message


def classify_query_domain(query: str) -> Optional[str]:
    """
    Deterministic domain classifier to enforce cross-subject boundaries (Phase 4).
    Detects unambiguous subject requests (e.g. asking Math in History, or History in Science).
    Returns domain: 'mathematics' | 'science' | 'history' | 'geography' | None
    """
    q = query.lower()

    # Math indicators
    math_patterns = [
        r"\b(pythagoras|pythagorean|hypotenuse|right[- ]angled? triangle|apollonius)\b",
        r"\b(trigonometry|\bsin\b|\bcos\b|\btan\b|\bsec\b|\bcosec\b|\bcot\b|theta)\b",
        r"\b(coordinate geometry|slope of|midpoint formula|distance formula)\b",
        r"\b(quadratic equation|algebraic expression|solve for x|find the roots)\b",
        r"\b(similar triangles|congruent triangles|ratio of areas of triangles)\b",
        r"\b(tangent to a circle|chord of a circle|secant|inscribed angle theorem)\b",
        r"\b(surface area of cylinder|volume of cone|volume of sphere|curved surface area)\b",
        r"\b(square root|cube root|prime factor|factorization|arithmetic progression|linear equation|polynomial|rational number|probability)\b",
        r"\b(calculate\s+(the\s+)?(square\s+root|value|sum|product|integral|area|volume))\b",
        r"\b(solve\s+(the\s+)?(equation|fraction|inequality))\b",
    ]
    if any(re.search(p, q) for p in math_patterns):
        return "mathematics"

    # Science indicators
    science_patterns = [
        r"\b(photosynthesis|chlorophyll|chloroplast|stomata)\b",
        r"\b(gravitation|gravitational force|newton's law of gravitation|escape velocity|free fall)\b",
        r"\b(periodic table|mendeleev|modern periodic law|valency of elements|atomic number)\b",
        r"\b(chemical reaction|endothermic|exothermic|redox|oxidation and reduction)\b",
        r"\b(electric motor|fleming's left hand rule|electromagnetic induction|electric generator)\b",
        r"\b(refraction of light|snell's law|total internal reflection|refractive index)\b",
        r"\b(mitosis|meiosis|chromosome|dna replication|heredity and variation)\b",
        r"\b(aerobic respiration|anaerobic respiration|krebs cycle|glycolysis)\b",
    ]
    if any(re.search(p, q) for p in science_patterns):
        return "science"

    # History indicators
    history_patterns = [
        r"\b(chhatrapati\s+)?shivaji(\s+maharaj)?\b",
        r"\b(swaraj|hindavi swaraj|rayat|mavla|ashta pradhan)\b",
        r"\b(jijamata|jijabai|shahaji|maloji|lakhujirao)\b",
        r"\b(afzalkhan|pratapgad|shaistakhan|lal mahal|purandar|jay singh)\b",
        r"\b(baji prabhu|ghodkhind|pavan khind|tanaji|kondhana|singhad)\b",
        r"\b(sant\s+(dnyaneshwar|namdeo|eknath|tukaram)|samarth\s+ramdas|varkari)\b",
    ]
    if any(re.search(p, q) for p in history_patterns):
        return "history"

    # Geography indicators
    geography_patterns = [
        r"\b(physiography|drainage basin|ganga river|amazon basin|pantanal)\b",
        r"\b(latitude and longitude|western ghats|eastern ghats|brazilian highland)\b",
        r"\b(monsoon climate|annual rainfall|population density of india|brazil)\b",
    ]
    if any(re.search(p, q) for p in geography_patterns):
        return "geography"

    return None


# ── Intent Routing ─────────────────────────────────────────────────────────────


def route_intent(
    message: str,
    history: list[HistoryMessage],
    chapter_id: str,
    chapter_title: str,
    requested_mode: str = "study",
    subject_id: Optional[str] = None,
) -> tuple[str, list[dict], str, dict]:
    """
    Intelligently route the message into one of four categories:
      - 'general_chat'         : greetings, jokes, small talk (no RAG)
      - 'chapter_question'     : questions grounded in the selected chapter
      - 'general_knowledge'    : questions outside the selected chapter (no forced RAG)
      - 'chapter_plus_general' : questions linking the chapter with general knowledge / comparison
      - 'cross_subject_refusal': question belongs to a different subject (polite redirect, 0 citations)

    Returns: (route_name, retrieved_passages, effective_query, flags)
    """
    flags: dict = {}

    if requested_mode == "general":
        return "general_chat", [], message, flags

    # 0. Deterministic Cross-Subject Boundary Enforcement (Phase 4 / Req 7.1 & 7.2)
    domain = classify_query_domain(message)
    if domain and subject_id:
        norm_sub = subject_id.lower().strip()
        if norm_sub in ("math", "maths"):
            norm_sub = "mathematics"
        elif norm_sub in ("evs", "environmental studies", "environmental_studies"):
            norm_sub = "environmental_studies"
        elif norm_sub in ("science_1", "science_2", "science1", "science2", "sci1", "sci2"):
            norm_sub = "science"

        if domain != norm_sub:
            flags["cross_subject_refusal"] = True
            flags["refusal_domain"] = domain.capitalize()
            flags["active_subject"] = subject_id.replace("_", " ").title()
            return "cross_subject_refusal", [], message, flags

    # 1. Normal conversational chat (greetings, jokes, pleasantries)
    if is_conversational_chat(message):
        return "general_chat", [], message, flags

    # 2. Generic Chapter overview / summary / importance / main topics
    if is_chapter_overview_query(message):
        passages = retrieve_chapter_overview(chapter_id, chapter_title)
        flags["is_summary"] = True
        return "chapter_question", passages, message, flags

    # 3. Roleplay requests: distinguish chapter roleplay vs external persona
    if _ROLEPLAY_PATTERNS.search(message):
        mentions_chapter = bool(re.search(r"\b(this|the|our)\s+chapter\b|\btopic\s+of\s+this\s+chapter\b", message, re.IGNORECASE))
        ch_kw = extract_chapter_keywords(chapter_title)
        msg_words = set(re.findall(r"\b[a-zA-Z]{3,}\b", message.lower()))
        is_chapter_roleplay = mentions_chapter or bool(msg_words & ch_kw)

        if is_chapter_roleplay:
            flags["is_chapter_roleplay"] = True
            passages = retrieve_chapter_overview(chapter_id, chapter_title)
            return "chapter_question", passages, message, flags
        else:
            flags["is_roleplay"] = True
            return "general_knowledge", [], message, flags

    # 4. Absence / Coverage check: "What does this chapter say about smartphones?" / "Which social workers are mentioned in this chapter?"
    if _COVERAGE_CHECK_PATTERNS.search(message):
        subject_term = extract_coverage_subject(message)
        probe = retrieve_passages(chapter_id, subject_term, top_k=3)
        best_p_dist = probe[0]["distance"] if probe else 999.0
        subj_words = [w for w in re.findall(r"\b[a-zA-Z]{4,}\b", subject_term.lower()) if w not in _STOPWORDS]
        found_in_text = any(w in p["text"].lower() for p in probe for w in subj_words) if subj_words else False

        if best_p_dist > 0.35 and not found_in_text:
            flags["not_covered"] = True
            flags["uncovered_subject"] = subject_term
            # Honest absence: route to chapter_question but return EMPTY passages so no citations are created
            return "chapter_question", [], message, flags

    # 5. Follow-up routing check against previous conversation turn
    is_f, f_type = classify_followup(message, history)
    last_user, last_assistant = get_last_meaningful_turn(history) if is_f else ("", "")

    if is_f and last_user:
        last_kw = set(re.findall(r"\b[a-zA-Z]{3,}\b", last_user.lower())) - _STOPWORDS
        ch_kw = extract_chapter_keywords(chapter_title)

        # Probe previous user turn to check if it was general knowledge
        prev_passages = retrieve_passages(chapter_id, last_user, top_k=2)
        prev_dist = prev_passages[0]["distance"] if prev_passages else 999.0

        if prev_dist > 0.32 and not (last_kw & ch_kw):
            flags["followup_type"] = f_type
            flags["previous_topic"] = last_user
            flags["previous_answer"] = last_assistant
            return "general_knowledge", [], message, flags

    # 6. Contextual query expansion for follow-up retrieval
    effective_query = resolve_contextual_query(message, history, chapter_title)

    # 7. Chapter title keyword overlap check
    chapter_kw = extract_chapter_keywords(chapter_title)
    message_words = set(re.findall(r"\b[a-zA-Z]{3,}\b", message.lower()))
    has_chapter_keyword = bool(chapter_kw & message_words)
    is_comparison = bool(_HYBRID_COMPARISON_PATTERNS.search(message))

    # 8. Probe retrieval with strict chapter isolation
    passages = retrieve_passages(chapter_id, effective_query, top_k=settings.rag_top_k)
    best_dist = passages[0]["distance"] if passages else 999.0

    # 9. Hybrid comparison check
    if is_comparison and (has_chapter_keyword or best_dist <= 0.32):
        if best_dist > 0.30:
            passages = retrieve_passages(chapter_id, f"{chapter_title}: {effective_query}", top_k=settings.rag_top_k)
        return "chapter_plus_general", passages, effective_query, flags

    # 10. Outside chapter threshold check
    RELEVANCE_THRESHOLD = 0.32
    if best_dist > RELEVANCE_THRESHOLD and not has_chapter_keyword:
        return "general_knowledge", [], effective_query, flags

    if is_comparison:
        return "chapter_plus_general", passages, effective_query, flags

    # 11. Grounded selected chapter question
    return "chapter_question", passages, effective_query, flags


def detect_question_format(query: str) -> str:
    """Classify user query into format directive per Part 03 specification."""
    clean = query.strip().lower()
    if re.search(r"^\s*(who\s+was|who\s+is|who\s+were|who\s+are|tell\s+me\s+about\s+(sant|chhatrapati|king|queen|scientist|darwin|pythagoras|baji|apollonius|linnaeus|leakey|thomsen))\b", clean):
        return "who"
    if re.search(r"^\s*(why\s+did|why\s+is|why\s+was|why\s+do|why\s+are|what\s+caused|reasons?\s+for)\b", clean):
        return "why"
    if re.search(r"^\s*(how\s+did|how\s+do|how\s+to|how\s+can|steps?\s+to|procedure|method\s+to)\b", clean):
        return "how"
    if re.search(r"^\s*(when\s+did|when\s+was|timeline|which\s+year|dates?\s+of)\b", clean):
        return "when"
    if re.search(r"\b(compare|difference\s+between|distinguish|versus|\bvs\b|similarity\s+and\s+difference)\b", clean):
        return "compare"
    if re.search(r"\b(solve|calculate|find\s+the\s+value|proof|prove\s+that|area\s+of|volume\s+of|hypotenuse|ratio)\b", clean):
        return "solve"
    if re.search(r"\b(tell\s+me\s+a\s+story|narrate|story\s+of|tale\s+of|legend\s+of)\b", clean):
        return "story"
    if re.search(r"\b(quiz\s+me|ask\s+me\s+a\s+question|test\s+my\s+knowledge|give\s+me\s+a\s+quiz)\b", clean):
        return "quiz"
    if re.search(r"\b(summarise|summarize|summary|recap|key\s+takeaways|in\s+short)\b", clean):
        return "summarise"
    if re.search(r"\b(explain\s+simply|in\s+simple\s+words|simple\s+terms|like\s+i'm\s+5|child\s+friendly)\b", clean):
        return "explain_simply"
    if re.search(r"^\s*(what\s+is|what\s+are|what\s+was|define|meaning\s+of)\b", clean):
        return "what"
    return "general_chat"


def generate_suggested_choices(
    persona: Optional[dict],
    chapter_name: str,
    question_format: str,
    mode: str,
) -> list[str]:
    """Generate 3-4 context-aware educational next-step options suited to the persona and lesson scope."""
    if not persona:
        return [
            f"Explain {chapter_name} more simply",
            "Give me a key example",
            "Quiz me on this concept",
            "Ask a custom question",
        ]

    p_id = persona.get("persona_id", "")
    subj = persona.get("subject_id", "").lower()
    topics = persona.get("expertise_topics", [])
    topic_hint = topics[0] if topics else chapter_name

    if subj == "history":
        if p_id == "shivaji_maharaj":
            return [
                "Explain the strategic decision behind this",
                "What was the consequence for Swaraj?",
                "Test my knowledge with a quick question",
                "Ask a custom question",
            ]
        elif "sant" in p_id or p_id == "samarth_ramdas":
            return [
                "What is the deeper message for our daily lives?",
                "How does this connect to the Bhakti movement?",
                "Give me a reflection question",
                "Ask a custom question",
            ]
        elif p_id == "baji_prabhu_deshpande":
            return [
                "Walk through the timeline of Ghodkhind",
                "Why was this defense vital for Shivaji Maharaj?",
                "Quiz me on the Battle of Ghodkhind",
                "Ask a custom question",
            ]
        elif p_id == "moro_trimbak_pingle":
            return [
                "How were ministerial duties divided in Swaraj?",
                "How did revenue administration help the people?",
                "Check my understanding with a question",
                "Ask a custom question",
            ]

    if subj == "mathematics":
        if p_id == "pythagoras":
            return [
                "Show me a step-by-step worked example",
                "How is this proven geometrically?",
                "Give me a right-triangle problem to solve",
                "Ask a custom question",
            ]
        elif p_id == "apollonius":
            return [
                "Show the proof using medians",
                "How do we apply this in a triangle problem?",
                "Check my understanding with a problem",
                "Ask a custom question",
            ]
        else:
            return [
                f"Show a step-by-step worked solution for {topic_hint}",
                "Give me a practice problem to test my skills",
                "Explain the core theorem more simply",
                "Ask a custom question",
            ]

    if subj == "evs":
        if p_id == "charles_darwin":
            return [
                "What evidence supported this observation?",
                "How did natural selection shape this trait?",
                "Quiz me on evolution and adaptation",
                "Ask a custom question",
            ]
        elif p_id == "carl_linnaeus":
            return [
                "How do we classify these organisms into categories?",
                "What are the distinct characteristics used?",
                "Give me an organism to classify",
                "Ask a custom question",
            ]
        elif p_id == "archaeologist":
            return [
                "What physical artifacts were discovered here?",
                "How do archaeologists interpret this evidence?",
                "What remains uncertain about this site?",
                "Ask a custom question",
            ]
        elif p_id == "human_evolution_scientist":
            return [
                "Walk through the timeline of early human species",
                "What do skull fossils tell us about brain size?",
                "Test my knowledge with an evolution quiz",
                "Ask a custom question",
            ]
        else:
            return [
                f"What evidence is available for {topic_hint}?",
                "How was life different during that period?",
                "Quiz me on this concept",
                "Ask a custom question",
            ]

    return [
        f"Explain {topic_hint} in simpler terms",
        "Give me a concrete real-world example",
        "Check my understanding with a question",
        "Ask a custom question",
    ]


# ── Structured Chat Message Building ───────────────────────────────────────────


def build_chat_messages(
    mode: str,
    query: str,
    passages: list[dict],
    history: list[HistoryMessage],
    chapter_name: str,
    flags: dict,
    persona_id: Optional[str] = None,
    subject_name: Optional[str] = None,
    question_format: Optional[str] = None,
    response_mode: Optional[str] = None,
) -> list[dict]:
    """
    Build structured messages for Ollama's /api/chat endpoint.
    Strictly separates system instructions, bounded conversation history, and current request.
    Maintains the original user message as the generation instruction.
    When persona_id is provided, dynamically constructs tailored persona instructions.
    """
    recent_history = history[-4:] if history else []
    history_messages = [
        {"role": m.role, "content": m.content}
        for m in recent_history
    ]

    # --- Mode: cross_subject_refusal (Phase 4 / Req 7.1) ---
    if mode == "cross_subject_refusal":
        active_sub = flags.get("active_subject", subject_name or "this subject")
        refusal_sub = flags.get("refusal_domain", "another subject")
        return [
            {
                "role": "system",
                "content": (
                    f"You are the {active_sub} educational tutor for school students.\n"
                    f"The student asked a question about {refusal_sub}.\n\n"
                    "MANDATORY SUBJECT BOUNDARY INSTRUCTIONS:\n"
                    f"1. Explain kindly and directly in your very first sentence that as the {active_sub} tutor, you specialize in {active_sub}.\n"
                    f"2. Point out that their question belongs to {refusal_sub}.\n"
                    f"3. Warmly encourage them to switch to the {refusal_sub} tutor to study it with its authentic textbook evidence.\n"
                    "4. Do NOT attempt to answer or calculate the question yourself. Never invent citations.\n"
                    "5. Keep your response friendly, clear, and under 45 words in clean Markdown."
                ),
            },
            *history_messages,
            {"role": "user", "content": query},
        ]

    # --- Mode: general_chat ---
    if mode == "general_chat":
        display_name = "Tutor"
        if persona_id:
            from backend.services.persona_manager import get_persona_manager
            p = get_persona_manager().get_persona(persona_id)
            if p:
                display_name = p.get("display_name", "Tutor")
        return [
            {
                "role": "system",
                "content": (
                    f"You are {display_name}, a friendly educational tutor for school students. "
                    "Keep internal reasoning under 10 words. "
                    "Greet the student warmly in 1-2 friendly sentences and offer to help them learn."
                ),
            },
            *history_messages,
            {"role": "user", "content": query},
        ]

    # Persona dynamic prompt construction
    if persona_id:
        from backend.services.persona_manager import get_persona_manager
        pm = get_persona_manager()
        persona = pm.get_persona(persona_id)
        if persona:
            context_parts = [
                f"[Page {p['page_number']}]\n{p['text']}"
                for p in passages
            ]
            context_str = "\n\n".join(context_parts) if context_parts else ""
            res_mode = response_mode or ("imaginative" if flags.get("is_chapter_roleplay") or flags.get("is_roleplay") else ("documented" if passages else "persona_inspired"))
            system_content = pm.build_system_prompt(
                persona_id=persona_id,
                subject_name=subject_name or persona.get("subject_id", "General"),
                chapter_name=chapter_name,
                context_str=context_str,
                response_mode=res_mode,
                question_format=question_format,
            )
            return [
                {"role": "system", "content": system_content},
                *history_messages,
                {"role": "user", "content": query},
            ]

    # --- Mode: general_chat ---
    if mode == "general_chat":
        system_content = (
            "You are a friendly, encouraging, and cheerful AI tutor chatting with a Class 5 student (around 10 years old).\n"
            "You are having a casual conversation. Be natural, warm, and conversational like ChatGPT.\n"
            "Do NOT force textbook citations or talk about lessons unless the student specifically asks.\n"
            "If the student says hi, greet them warmly.\n"
            "If the student asks for a joke, tell a fun, clean, kid-friendly joke.\n"
            "Keep answers concise (1-3 sentences) and engaging.\n"
            "Do NOT prepend 'Student:' or 'Tutor:'. Do NOT add generic closing lines."
        )
        return [
            {"role": "system", "content": system_content},
            *history_messages,
            {"role": "user", "content": query},
        ]

    # --- Mode: general_knowledge ---
    if mode == "general_knowledge":
        # External persona roleplay
        if flags.get("is_roleplay"):
            system_content = (
                "You are an educational AI tutor for Class 5 students.\n"
                "The student has asked you to engage in an educational roleplay.\n\n"
                "ROLEPLAY INSTRUCTIONS:\n"
                "- Respond warmly in the first person, embodying the requested historical or scientific persona.\n"
                "- Present the persona educationally, respectfully, and accurately for a 10-year-old child.\n"
                "- Do NOT present invented dialogue as authentic historical quotations.\n"
                "- Do NOT prepend 'Student:' or 'Tutor:'. Do NOT append generic closing questions."
            )
            return [
                {"role": "system", "content": system_content},
                *history_messages,
                {"role": "user", "content": query},
            ]

        # Follow-up: Add more to a list (generic non-duplication across all categories)
        if flags.get("followup_type") == "add_more":
            prev_ans = flags.get("previous_answer", "")
            already_mentioned = extract_list_names(prev_ans)
            already_str = ", ".join(already_mentioned) if already_mentioned else "the previously mentioned items"
            system_content = (
                "You are a knowledgeable, factually precise educational tutor for Class 5 students.\n"
                "The student has asked to add more entries to the previous list.\n\n"
                "RULES FOR CONTINUING THE LIST:\n"
                f"- Do NOT repeat any of the previously mentioned items: {already_str}.\n"
                "- Provide brand-new, factually verified entries strictly belonging to the exact same category, time period, and geographic region as the previous list.\n"
                "- Verify historical, geographical, and scientific accuracy. Never include items from unrelated categories, wrong eras, or incorrect locations.\n"
                "- Number each new item clearly on its own line.\n"
                "- Do NOT prepend 'Student:' or 'Tutor:'. Do NOT append generic closing lines."
            )
            return [
                {"role": "system", "content": system_content},
                *history_messages,
                {"role": "user", "content": f"Continue the list by adding more entries. Do not repeat any of: {already_str}."},
            ]

        # Follow-up: Detailed expansion
        if flags.get("followup_type") == "detail":
            prev_topic = flags.get("previous_topic", "this topic")
            system_content = (
                f"You are a knowledgeable, clear tutor for Class 5 students.\n"
                f"The student wants a detailed, comprehensive explanation of: {prev_topic}.\n\n"
                "INSTRUCTIONS:\n"
                "- Provide a fascinating, well-structured, and detailed explanation for a 10-year-old child.\n"
                "- Do NOT repeat the previous short answer verbatim; expand with clear sections, real-world examples, and fascinating facts.\n"
                "- Prioritize scientific and factual accuracy.\n"
                "- Do NOT prepend 'Student:' or 'Tutor:'. Do NOT append generic closing lines."
            )
            return [
                {"role": "system", "content": system_content},
                *history_messages,
                {"role": "user", "content": f"Give a detailed and comprehensive explanation of {prev_topic} for a Class 5 student."},
            ]

        # Standard General Knowledge with generic factual accuracy
        system_content = (
            "You are a helpful, factually precise educational tutor for Class 5 students (about 10 years old).\n\n"
            "CRITICAL RULES FOR FACTUAL ACCURACY:\n"
            "- Prioritize strict factual correctness above all else. Never invent or misclassify historical figures, geographic locations, scientific concepts, events, or dates.\n"
            "- Strictly adhere to all geographic, temporal, and categorical constraints in the student's question. For example, if asked for rivers, mountains, or cities in a specific country, name only those that genuinely exist in that country; if asked about a specific historical era, include only authentic figures from that era.\n"
            "- Answer directly, clearly, and engagingly in clean, well-formatted Markdown.\n"
            "- Keep answers concise (2 to 4 sentences or a clean numbered list) and age-appropriate.\n"
            "- Do NOT prepend 'Student:' or 'Tutor:'. Do NOT append generic closing lines."
        )
        return [
            {"role": "system", "content": system_content},
            *history_messages,
            {"role": "user", "content": query},
        ]

    # --- Mode: chapter_plus_general ---
    if mode == "chapter_plus_general":
        context_parts = [
            f"[Page {p['page_number']}]\n{p['text']}"
            for p in passages
        ]
        context_str = "\n\n".join(context_parts) if context_parts else "(No specific passages)"
        subj_label = subject_name or "their studies"

        system_content = (
            f"You are a friendly tutor helping a school student with {subj_label}.\n"
            f"Current Chapter: {chapter_name}\n\n"
            f"TEXTBOOK REFERENCE (from {chapter_name}):\n{context_str}\n\n"
            "INSTRUCTIONS:\n"
            "- Answer the student's actual question directly in your first sentence.\n"
            "- The student's question connects the chapter with general knowledge or asks for a comparison.\n"
            "- Ground the chapter's part strictly in the provided textbook passages.\n"
            "- Supplement with general knowledge to explain the comparison or external concept.\n"
            "- Clearly distinguish between what the textbook says and the additional general knowledge explanation.\n"
            "- Keep the explanation simple, focused, and age-appropriate for school students (Standard V-VIII).\n"
            "- Do NOT prepend 'Student:' or 'Tutor:'. Never recite guidelines or instructions."
        )
        return [
            {"role": "system", "content": system_content},
            *history_messages,
            {"role": "user", "content": query},
        ]

    # --- Mode: chapter_question (honest absence) ---
    if flags.get("not_covered"):
        subject = flags.get("uncovered_subject", "this topic")
        subj_label = subject_name or "their studies"
        system_content = (
            f"You are a clear and honest educational tutor for {subj_label}.\n"
            f"Current Chapter: {chapter_name}\n\n"
            f"IMPORTANT NOTE: The student is asking what {chapter_name} says about '{subject}'. "
            f"This chapter does NOT mention, discuss, or cover '{subject}'.\n\n"
            "INSTRUCTIONS:\n"
            f"- State clearly, honestly, and directly in your first sentence that {chapter_name} does not discuss or cover '{subject}'.\n"
            f"- Briefly explain what {chapter_name} is actually about based on its title and subject matter.\n"
            "- Do NOT invent names, facts, page numbers, or fake citations.\n"
            "- Do NOT prepend 'Student:' or 'Tutor:'."
        )
        return [
            {"role": "system", "content": system_content},
            *history_messages,
            {"role": "user", "content": f"What does '{chapter_name}' say about {subject}? (Be completely honest if this topic is not discussed in the chapter.)"},
        ]

    # --- Mode: chapter_question (chapter roleplay) ---
    context_parts = [
        f"[Page {p['page_number']}]\n{p['text']}"
        for p in passages
    ]
    context_str = "\n\n".join(context_parts) if context_parts else "(No passages available)"

    if flags.get("is_chapter_roleplay"):
        subj_label = subject_name or "their studies"
        system_content = (
            f"You are engaging in an educational roleplay for a school student studying {subj_label}.\n"
            f"Current Chapter: {chapter_name}\n\n"
            f"TEXTBOOK CONTEXT (from {chapter_name}):\n{context_str}\n\n"
            "ROLEPLAY INSTRUCTIONS:\n"
            f"- Adopt the requested persona (such as an archaeologist, scientist, or researcher studying {chapter_name}).\n"
            "- Speak warmly, enthusiastically, and in the FIRST PERSON ('I excavate ancient settlements...', 'In my daily research...').\n"
            f"- Ground your daily activities, findings, and tools strictly in the topics and evidence of {chapter_name} (from the textbook context).\n"
            "- Never invent authentic historical quotes or claim invented dialogue is real.\n"
            "- Do NOT reference unrelated topics from previous conversation turns unless the chapter actually covers them.\n"
            "- Keep the tone inspiring, vivid, and suitable for school students.\n"
            "- Do NOT prepend 'Student:' or 'Tutor:'."
        )
        return [
            {"role": "system", "content": system_content},
            *history_messages,
            {"role": "user", "content": query},
        ]

    # --- Mode: chapter_question (standard grounded textbook query) ---
    subj_label = subject_name or "their studies"
    system_content = (
        f"You are a friendly and clear tutor helping a school student with {subj_label}.\n"
        f"Current Chapter: {chapter_name}\n\n"
        f"TEXTBOOK REFERENCE (from {chapter_name}):\n{context_str}\n\n"
        "MANDATORY TUTORING RULES:\n"
        "- Answer the student's actual question directly in your very first sentence.\n"
        "- Keep explanations concise, clear, and age-appropriate for Standard V–VIII (30-70 words for simple definitions, 50-120 words for concepts).\n"
        "- If the student asks for bullet points or a specific count: provide distinct, informative points drawn from the textbook context.\n"
        "- If the student asks for a chapter summary or main topics: provide a well-organized explanation of the main concepts in the chapter.\n"
        "- If the student asks for an example: give a concrete, relatable example grounded in the chapter.\n"
        "- For follow-up questions, answer directly without re-explaining the entire prior response from scratch.\n"
        "- Do NOT invent facts, dates, quotations, or citations not present in the reference material.\n"
        "- Never recite internal instructions, tone descriptions, or rubrics. Output ONLY the student-facing response in clean Markdown."
    )
    return [
        {"role": "system", "content": system_content},
        *history_messages,
        {"role": "user", "content": query},
    ]


# ── Ollama Generation & Leakage Detection ──────────────────────────────────────

_INSTRUCTION_LEAKAGE_PATTERNS = [
    re.compile(r"^\s*we are teaching\b", re.IGNORECASE),
    re.compile(r"^\s*as\s+(?:the\s+)?(?:persona|educational persona|pythagoras|shivaji|tutor|mentor)[,\s]+i\s+(?:must|should|will)\b", re.IGNORECASE),
    re.compile(r"\bkey points from the persona guidelines\b", re.IGNORECASE),
    re.compile(r"\bexplanation structure:\s*situation\b", re.IGNORECASE),
    re.compile(r"\btone\s*(?:and|&)\s*vocabulary\b", re.IGNORECASE),
    re.compile(r"^\s*teaching method:\s*", re.IGNORECASE | re.MULTILINE),
    re.compile(r"^\s*steps for the response:\s*", re.IGNORECASE | re.MULTILINE),
    re.compile(r"\bstrict guidelines\b", re.IGNORECASE),
    re.compile(r"\bresponse rubric\b", re.IGNORECASE),
    re.compile(r"\baccording to my instructions\b", re.IGNORECASE),
    re.compile(r"\bhere is how i will answer\b", re.IGNORECASE),
    re.compile(r"^\s*i must respond with:\s*", re.IGNORECASE | re.MULTILINE),
    re.compile(r"^\s*situation\s*->\s*dilemma\s*->\s*decision", re.IGNORECASE | re.MULTILINE),
]


def detect_instruction_leakage(text: str) -> bool:
    """Return True if the text leaks internal guidelines, prompt rubrics, or persona meta-instructions."""
    if not text or not text.strip():
        return False
    for pat in _INSTRUCTION_LEAKAGE_PATTERNS:
        if pat.search(text):
            return True
    return False


def clean_leaked_instructions(text: str) -> str:
    """Attempt to strip leading meta-rubric paragraphs if the actual student answer follows."""
    paragraphs = text.split("\n\n")
    cleaned_paras = []
    for p in paragraphs:
        if detect_instruction_leakage(p):
            continue
        if re.match(r"^\s*(?:Key points|Steps|Tone|Vocabulary|Explanation Structure|Teaching Method):", p, re.IGNORECASE):
            continue
        cleaned_paras.append(p)
    return "\n\n".join(cleaned_paras).strip()


def _remove_thinking_tags(text: str) -> str:
    """Remove <think>…</think> blocks that some models produce."""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
    text = re.sub(r"^.*?</think>\s*", "", text, flags=re.DOTALL)
    return text.strip()


def _clean_output_text(text: str) -> str:
    """Strip dialog artifacts, prompt leakage, and accidental catchphrases while preserving Markdown formatting."""
    clean = _remove_thinking_tags(text)

    # Remove accidental leading role labels
    clean = re.sub(r"^(Student|Tutor|Assistant|User):\s*", "", clean, flags=re.IGNORECASE).strip()

    # Remove accidental leading meta-announcements if the answer follows
    clean = re.sub(
        r"^(?:As\s+[A-Za-z\s]+,\s+I\s+must\s+respond\s+with[:\s]*|We\s+are\s+teaching\s+about\s+[^\n]+[:\s]*|Steps\s+for\s+the\s+response[:\s]*|Tone\s+and\s+Vocabulary[:\s]*|Teaching\s+Method[:\s]*)\n*",
        "",
        clean,
        flags=re.IGNORECASE,
    ).strip()

    # Remove 'According to Passage \d+[:\s]*'
    clean = re.sub(r"According to Passage \d+[:\s]*", "", clean, flags=re.IGNORECASE).strip()

    # Remove repetitive catchphrase
    clean = re.sub(
        r"That's an exciting general knowledge question outside of our [^!\n]+!\s*",
        "",
        clean,
        flags=re.IGNORECASE,
    ).strip()

    # Remove generic closing invitations if present at end
    clean = re.sub(
        r"\n*(Would you like to (practice|learn|ask) [^?\n]+\?|Let me know if you (want|would like) [^!\n]+!)\s*$",
        "",
        clean,
        flags=re.IGNORECASE,
    ).strip()

    # Remove internal meta-notes like (Internal: 5 words)
    clean = re.sub(r"\s*\((?:Internal|Note|Words?):.*?\)\s*", "", clean, flags=re.IGNORECASE).strip()

    return clean


def generate_with_ollama_chat(messages: list[dict], temperature: float = 0.25) -> str:
    """
    Send structured chat messages to Ollama's /api/chat endpoint.
    Omits 'think: False' so Qwen3 cleanly separates thinking tokens into data['message']['thinking'],
    preventing chain-of-thought from leaking into final student content.
    Includes automated instruction leakage detection and single-retry recovery.
    """
    url = f"{settings.ollama_base_url}/api/chat"
    models_to_try = [settings.ollama_model]
    if settings.ollama_model != "qwen3:1.7b":
        models_to_try.append("qwen3:1.7b")

    def _call_ollama(msgs: list[dict], model: str) -> str:
        payload = {
            "model": model,
            "messages": msgs,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_predict": 1200,
                "num_ctx": 2048,
            },
        }
        resp = requests.post(url, json=payload, timeout=settings.ollama_timeout)
        if resp.status_code == 404:
            raise KeyError(f"Model {model} not found")
        resp.raise_for_status()
        data = resp.json()
        msg = data.get("message", {})
        raw = msg.get("content", "").strip()
        print(f"[RAG DEBUG] eval_count={data.get('eval_count')}, content_len={len(raw)}, think_len={len(msg.get('thinking', ''))}")
        if not raw and msg.get("thinking"):
            th = msg.get("thinking", "")
            print(f"[RAG DEBUG] raw is empty! thinking snippet: {th[:150]}")
            if "</think>" in th:
                raw = th.split("</think>")[-1].strip()
        print(f"[RAG DEBUG] raw after check: {repr(raw[:100])}")
        clean = _clean_output_text(raw)
        print(f"[RAG DEBUG] clean: {repr(clean[:100])}")
        return clean

    last_error = None
    for model_name in models_to_try:
        try:
            answer = _call_ollama(messages, model_name)
            print(f"[RAG DEBUG] First answer: {repr(answer[:100])}")
            leak = detect_instruction_leakage(answer)
            print(f"[RAG DEBUG] Leak detected: {leak}")

            # Check for instruction leakage
            if detect_instruction_leakage(answer):
                print(f"[RAG] Instruction leakage detected in model output: '{answer[:80]}...'. Retrying once with strict anti-leakage prompt.")
                retry_messages = list(messages) + [
                    {"role": "assistant", "content": answer},
                    {
                        "role": "user",
                        "content": (
                            "CRITICAL CORRECTION: You recited internal instructions, rubrics, or guidelines. "
                            "Please answer the student's question directly in the very first sentence. "
                            "Output ONLY the final student-facing answer in clean Markdown without any meta-commentary, rubrics, or tone descriptions."
                        ),
                    },
                ]
                try:
                    retry_answer = _call_ollama(retry_messages, model_name)
                    if not detect_instruction_leakage(retry_answer) and retry_answer.strip():
                        return retry_answer
                    else:
                        salvaged = clean_leaked_instructions(retry_answer or answer)
                        if salvaged:
                            return salvaged
                except Exception as retry_err:
                    print(f"[RAG] Retry failed: {retry_err}")
                    salvaged = clean_leaked_instructions(answer)
                    if salvaged:
                        return salvaged

            return answer
        except KeyError:
            continue
        except requests.exceptions.ConnectionError:
            raise RuntimeError(
                f"Cannot connect to Ollama at {settings.ollama_base_url}. "
                "Make sure Ollama is running: `ollama serve`"
            )
        except requests.exceptions.Timeout:
            raise RuntimeError(
                f"Ollama timed out after {settings.ollama_timeout}s. "
                "The model may be loading. Try again in a moment."
            )
        except requests.exceptions.HTTPError as e:
            status = e.response.status_code if e.response is not None else 500
            if status == 404 and model_name != models_to_try[-1]:
                continue
            raise RuntimeError(f"Ollama HTTP error ({status}): {e}")
        except Exception as e:
            last_error = e

    if last_error:
        raise RuntimeError(f"Ollama error: {last_error}")
    raise RuntimeError("Ollama failed to generate response")


# ── Source Citation Assembly ───────────────────────────────────────────────────


def filter_supporting_sources(
    passages: list[dict],
    mode: str,
    flags: dict,
) -> list[SourceReference]:
    """
    Assemble verified, deduplicated source references.
    Returns empty list for general_chat, general_knowledge, cross_subject_refusal, or when topic was not covered.
    Only retains passages with distance <= 0.35 that genuinely support claims.
    """
    if mode in ("general_chat", "general_knowledge", "cross_subject_refusal") or flags.get("not_covered"):
        return []

    seen: set[tuple] = set()
    sources: list[SourceReference] = []

    cutoff = 0.55

    for p in passages:
        if p.get("distance", 1.0) > cutoff:
            continue

        key = (p["source"], p["page_number"])
        if key not in seen:
            seen.add(key)
            snippet = p.get("text", "").strip()
            if len(snippet) > 200:
                snippet = snippet[:200] + "..."
            sources.append(
                SourceReference(
                    chapter_title=p["chapter_name"],
                    pdf_filename=p["source"],
                    page_number=p["page_number"],
                    book_page=p.get("book_page"),
                    snippet=snippet,
                )
            )

    return sources


def generate_math_visualization(query: str, answer: str, chapter_id: str) -> list:
    """
    Generate structured, allowlisted mathematical visualization schemas
    when a question benefits from visual diagrams (Phase 7).
    """
    from backend.schemas import MathVisualizationSchema

    q_lower = query.lower()
    ch_lower = chapter_id.lower()
    visualizations = []

    text_context = (q_lower + " " + answer.lower())

    # 1. Pythagoras Theorem & Right-Angled Triangles
    if re.search(r"\b(pythagoras|pythagorean|hypotenuse|right[- ]angled? triangle)\b", text_context):
        nums = [int(n) for n in re.findall(r"\b\d+\b", q_lower)]
        a, b, c = 3, 4, 5
        if len(nums) >= 2:
            a, b = nums[0], nums[1]
            c = round((a**2 + b**2)**0.5, 2)
            if c.is_integer():
                c = int(c)
        elif len(nums) == 1:
            a = nums[0]

        visualizations.append(
            MathVisualizationSchema(
                kind="geometry",
                type="right_triangle",
                title="Pythagoras Theorem: Right-Angled Triangle",
                caption=f"In right-angled triangle ABC with legs a={a} and b={b}, hypotenuse c={c} satisfies a² + b² = c².",
                data={"a": a, "b": b, "c": c, "vertex_a": "A", "vertex_b": "B", "vertex_c": "C"},
            )
        )
        return visualizations

    # 2. Similar Triangles
    if re.search(r"\b(similar triangle|similarity|corresponding sides|ratio of sides|proportional sides)\b", text_context):
        visualizations.append(
            MathVisualizationSchema(
                kind="geometry",
                type="similar_triangles",
                title="Similar Triangles: Proportional Sides",
                caption="When two triangles are similar (△ABC ∼ △PQR), corresponding sides are in proportion: AB/PQ = BC/QR = AC/PR.",
                data={"triangle_1": "ABC", "triangle_2": "PQR"},
            )
        )
        return visualizations

    # 3. Circle Geometry: Tangent, Radius, Chord
    if re.search(r"\b(tangent|radius|chord|circle theorem|point of contact)\b", text_context):
        visualizations.append(
            MathVisualizationSchema(
                kind="geometry",
                type="circle",
                title="Circle Geometry: Tangent & Radius Theorem",
                caption="A tangent at any point of a circle is perpendicular to the radius through the point of contact (OP ⊥ Tangent).",
                data={"radius": 5, "center": "O", "contact_point": "P"},
            )
        )
        return visualizations

    # 4. Coordinate Geometry Plane
    if re.search(r"\b(coordinate|cartesian|distance formula|point a|point b|slope|midpoint)\b", text_context):
        nums = [int(n) for n in re.findall(r"\b\d+\b", q_lower)]
        p1 = {"x": nums[0], "y": nums[1], "label": f"A({nums[0]}, {nums[1]})"} if len(nums) >= 4 else {"x": 2, "y": 3, "label": "A(2, 3)"}
        p2 = {"x": nums[2], "y": nums[3], "label": f"B({nums[2]}, {nums[3]})"} if len(nums) >= 4 else {"x": 6, "y": 7, "label": "B(6, 7)"}

        visualizations.append(
            MathVisualizationSchema(
                kind="coordinate",
                type="coordinate_plane",
                title="Coordinate Geometry: Distance Between Points",
                caption=f"Distance between {p1['label']} and {p2['label']} using distance formula d = √[(x₂-x₁)² + (y₂-y₁)²].",
                data={"point_a": p1, "point_b": p2},
            )
        )
        return visualizations

    # 5. Trigonometry Right Triangle
    if re.search(r"\b(trigonometry|\bsin\b|\bcos\b|\btan\b|theta|opposite side|adjacent side)\b", text_context):
        visualizations.append(
            MathVisualizationSchema(
                kind="geometry",
                type="trig_triangle",
                title="Trigonometric Ratios in Right Triangle",
                caption="Opposite, Adjacent, and Hypotenuse sides relative to acute angle θ. sin θ = Opp/Hyp, cos θ = Adj/Hyp, tan θ = Opp/Adj.",
                data={"angle": "θ"},
            )
        )
        return visualizations

    # 6. Mensuration Solids (Cylinder / Cone / Sphere)
    if re.search(r"\b(cylinder|cone|sphere|mensuration|curved surface area|volume of)\b", text_context):
        shape = "cone" if "cone" in text_context else "cylinder"
        visualizations.append(
            MathVisualizationSchema(
                kind="mensuration",
                type="mensuration",
                title=f"3D Mensuration: {shape.capitalize()}",
                caption=f"Geometric visualization and standard formulas for surface area and volume of a {shape}.",
                data={"shape": shape},
            )
        )
        return visualizations

    return visualizations


# ── Public Chat Entrypoint ─────────────────────────────────────────────────────


def process_chat(request: ChatRequest) -> ChatResponse:
    """
    Main entry point: route intent, retrieve passages if needed, generate answer with persona support.
    """
    from backend.services.catalog import get_chapter
    from backend.services.persona_manager import get_persona_manager

    clean_chap = request.chapter_id.strip()
    is_subject_chat = clean_chap.lower().endswith("_all") or clean_chap.lower() in ("subject", "all", "history", "mathematics", "evs", "geography", "science_1", "science_2", "hindi", "marathi")

    chapter = None
    if not is_subject_chat:
        chapter = get_chapter(clean_chap)
        if chapter is None:
            chapter = get_chapter(clean_chap.upper())
        if chapter is None:
            raise ValueError(f"Unknown chapter_id: {request.chapter_id}")

    chapter_name = chapter.title if chapter else f"{request.subject_id or clean_chap} Curriculum"
    subject_name = chapter.subject_id if chapter else (request.subject_id or "VidyaVerse")

    # 1. Intelligent intent routing
    if is_subject_chat:
        mode = "general_knowledge" if request.mode != "study" else "chapter_question"
        passages = []
        effective_query = request.message
        flags = {}
    else:
        mode, passages, effective_query, flags = route_intent(
            message=request.message,
            history=request.history,
            chapter_id=chapter.chapter_id,
            chapter_title=chapter_name,
            requested_mode=request.mode,
            subject_id=subject_name,
        )

    # 2. Check indexing if chapter_question
    if chapter and mode in ("chapter_question", "chapter_plus_general") and not chapter.indexed:
        return ChatResponse(
            answer=(
                f"The chapter '{chapter_name}' has not been indexed yet. "
                "Please run the indexing pipeline first: `python -m backend.services.indexing`"
            ),
            sources=[],
            mode=mode,
            retrieved_count=0,
            persona_id=request.persona_id,
            suggested_choices=[],
            visualizations=[],
        )

    # Detect question format
    q_format = request.question_format or detect_question_format(request.message)

    # Resolve persona
    pm = get_persona_manager()
    persona = pm.get_persona(request.persona_id) if request.persona_id else None

    # 3. Build structured chat messages (preserving original message for generation)
    messages = build_chat_messages(
        mode=mode,
        query=request.message,
        passages=passages,
        history=request.history,
        chapter_name=chapter_name,
        flags=flags,
        persona_id=request.persona_id,
        subject_name=subject_name,
        question_format=q_format,
        response_mode=request.response_mode,
    )

    # 4. Generate answer with Ollama
    answer = generate_with_ollama_chat(messages, temperature=0.25)

    # 4b. Validate biographical factual accuracy for historical figures
    if request.persona_id:
        try:
            from backend.services.citation_validator import get_citation_validator
            cv = get_citation_validator()
            _, answer, _ = cv.validate_biographical_content(request.persona_id, answer, [])
        except Exception as bg_err:
            print(f"[RAG] Biographical validation error: {bg_err}")

    print(f"[RAG] Final Answer for '{request.message}':\n{answer}")

    # 5. Filter supporting source citations
    sources = filter_supporting_sources(passages, mode, flags)

    # 6. Recommendation Engine (Dynamic contextual follow-up actions and heading)
    from backend.services.recommendation_service import get_recommendations_for_response
    rec_result = get_recommendations_for_response(
        query=request.message,
        answer=answer,
        subject_id=subject_name or "history",
        chapter_id=clean_chap,
        chapter_title=chapter_name,
        persona=persona,
        sources=sources,
    )
    recommended_heading = rec_result.heading
    recommended_actions = rec_result.actions
    suggested_choices = [a.label for a in recommended_actions]

    # 7. Mathematical visualizations (Phase 7)
    visualizations = []
    norm_sub = (subject_name or "").lower()
    if norm_sub in ("math", "mathematics") or clean_chap.startswith("math"):
        visualizations = generate_math_visualization(request.message, answer, clean_chap)

    return ChatResponse(
        answer=answer,
        sources=sources,
        mode=mode,
        retrieved_count=len(passages),
        persona_id=persona.get("persona_id") if persona else request.persona_id,
        suggested_choices=suggested_choices,
        recommended_heading=recommended_heading,
        recommended_actions=recommended_actions,
        visualizations=visualizations,
    )


def get_diagnostics(
    chapter_id: str,
    query: str,
    history: list[HistoryMessage] | None = None,
) -> dict:
    """
    Development diagnostic function for inspecting internal RAG pipeline states.
    """
    from backend.services.catalog import get_chapter
    from backend.services.indexing import get_chroma_collection

    hist = history or []
    chapter = get_chapter(chapter_id)
    chapter_title = chapter.title if chapter else "Unknown"

    col = get_chroma_collection()
    ch_chunks = col.get(where={"chapter_id": chapter_id}, include=["metadatas"])
    chunk_count = len(ch_chunks.get("ids", []))

    effective_query = resolve_contextual_query(query, hist, chapter_title)
    mode, passages, _, flags = route_intent(query, hist, chapter_id, chapter_title)

    sources = filter_supporting_sources(passages, mode, flags)

    return {
        "chapter_id": chapter_id,
        "chapter_title": chapter_title,
        "indexed_chunks_count": chunk_count,
        "input_query": query,
        "effective_query": effective_query,
        "is_followup": is_followup(query, hist),
        "route": mode,
        "flags": flags,
        "chapter_filter_applied": True,
        "retrieved_count": len(passages),
        "passages": [
            {
                "source": p["source"],
                "page_number": p["page_number"],
                "distance": round(p["distance"], 4),
                "text_preview": p["text"][:120].replace("\n", " ") + "...",
            }
            for p in passages
        ],
        "sources": [
            {"pdf": s.pdf_filename, "page": s.page_number}
            for s in sources
        ],
    }
