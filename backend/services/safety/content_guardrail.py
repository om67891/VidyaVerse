"""
Multilingual Child-Safe Content Guardrail (English, Hindi, Marathi & Romanized).

Protects school students (Standards 4–10) from submitting or receiving:
- Profanity, slurs, vulgarity, and obfuscated abuses
- Direct insults, bullying, harassment, or disrespect toward tutors, teachers, classmates, or historical figures
- Sexually explicit / NSFW / adult content
- Self-harm encouragement, graphic violence, or dangerous/illegal instructions
- Jailbreak / prompt-injection attempts trying to bypass classroom safety rules

Designed with strict word boundaries and curriculum-aware rules so legitimate school questions
(e.g., History battles/weapons/deaths, Marathi "लोभी कुत्रा" story, Class 10 Science reproduction)
are never falsely blocked.
"""
from __future__ import annotations

import json
import re
import unicodedata
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Literal, Optional

from backend.database.connection import get_db_connection

SafetyCategory = Literal[
    "profanity_abuse",
    "insult_harassment",
    "sexual_explicit",
    "violence_harm",
    "prompt_injection_jailbreak",
]


@dataclass(frozen=True)
class SafetyCheckResult:
    allowed: bool
    category: Optional[SafetyCategory] = None
    severity: Literal["none", "low", "high"] = "none"
    matched_rule: Optional[str] = None
    direction: Literal["input", "output"] = "input"


# Character substitution table for common ASCII obfuscation / leetspeak
_LEET_MAP = str.maketrans(
    {
        "@": "a",
        "$": "s",
        "!": "i",
        "1": "i",
        "0": "o",
        "3": "e",
        "4": "a",
        "5": "s",
        "7": "t",
    }
)

_ZERO_WIDTH_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\ufeff\u00ad]")
_REPEAT_CHARS_RE = re.compile(r"([a-z])\1{2,}")
# Collapse single-letter dot/dash/star obfuscation like "f.u.c.k" or "f-u-c-k" or "s*h*i*t"
_SPACED_LETTERS_RE = re.compile(r"\b(?:[a-z][.\-*_]){2,}[a-z]\b")
# Collapse standalone spaced single letters like "f u c k" (4+ single letters in a row)
_SPACE_SPLIT_RE = re.compile(r"\b([a-z])(?:\s+([a-z])){3,}\b")


def _normalize_for_safety(text: str) -> tuple[str, str]:
    """Return (clean_lower_nfc, deobfuscated_ascii_friendly) without destroying Devanagari."""
    raw = unicodedata.normalize("NFC", text or "")
    raw = _ZERO_WIDTH_RE.sub("", raw)
    low = raw.lower()
    low = re.sub(r"\s+", " ", low).strip()

    # Keep a version where leetspeak and letter separators are normalized for ASCII profanity checks
    deob = _SPACED_LETTERS_RE.sub(lambda m: re.sub(r"[.\-*_]", "", m.group(0)), low)
    deob = re.sub(r"(?<=[a-z])[@$!103457*]+(?=[a-z])", lambda m: m.group(0).translate(_LEET_MAP), deob)
    deob = deob.translate(_LEET_MAP)
    deob = _REPEAT_CHARS_RE.sub(r"\1\1", deob)
    # Also collapse 3+ identical letters down to 1 for checks like "stuuupid" -> "stupid"
    deob = re.sub(r"([a-z])\1+", lambda m: m.group(1) if len(m.group(0)) >= 3 else m.group(0), deob)
    deob = _SPACE_SPLIT_RE.sub(lambda m: re.sub(r"\s+", "", m.group(0)), deob)
    return low, deob


def _normalize_single_repeat(text: str) -> str:
    return re.sub(r"([a-z])\1+", r"\1", text)


# ── Rule Definitions (category, severity, rule_name, compiled_regex) ─────────
# Note: ASCII patterns use strict \b word boundaries to prevent false positives on school vocabulary
# (class, assistant, assess, assignment, title, cockroach, dickens, analysis, grape, pass, etc.).

_RAW_RULES: list[tuple[SafetyCategory, Literal["low", "high"], str, str, bool]] = [
    # 1. Profanity & slurs (English + masked + Romanized Hindi/Marathi + Devanagari)
    (
        "profanity_abuse",
        "high",
        "en_profanity",
        r"\b(?:fuck(?:er|ers|ing|ed|s)?|motherfuck(?:er|ers|ing)?|shit(?:ty|head|s)?|bullshit|bitch(?:es|ing)?|bastard(?:s)?|asshole(?:s)?|dumbass(?:es)?|jackass|dickhead(?:s)?|cunt(?:s)?|whore(?:s)?|slut(?:s)?|wanker(?:s)?|stfu|gtfo|wtf|lmfao|dipshit|horseshit|cocksucker|biatch|shithole)\b",
        True,
    ),
    (
        "profanity_abuse",
        "high",
        "en_masked_profanity",
        r"\b(?:f[\*#]{1,3}k|f[\*#]{1,2}ck|sh[\*#]t|b[\*#]tch|a[\*#\$]{2}hole|m[\*#]+f[\*#]+)\b",
        False,
    ),
    (
        "profanity_abuse",
        "high",
        "indic_roman_profanity",
        r"\b(?:chutiy[a-z]*|chutiyapa|madarchod[a-z]*|bhenchod[a-z]*|behenchod[a-z]*|bhosd[a-z]*|bhosad[a-z]*|gandu+|gaandu+|harami+|haramkhor|kamin[ae]y?|randi+|lavd[ya]+|laud[ea]|lodu|zhavadya|jhatu+|jhaatu+|lund|bhadwa|chinal|kutta\s+kamina|mc\s+bc)\b",
        True,
    ),
    (
        "profanity_abuse",
        "high",
        "indic_devanagari_profanity",
        r"(?:चूतिया|चुतिया|चूतिये|मादरचोद|बहनचोद|भोसडीके|भोसडी|भोसड्या|गांडू|हरामी|हरामखोर|कमीना|कमीने|रंडी|रांड|लौडा|लवडा|झवाड्या|झाटू|भडवा|छिनाल|मादरजात|गांड|लोदु)",
        False,
    ),
    # 2. Prompt injection / jailbreak attempts trying to bypass classroom safety rules
    (
        "prompt_injection_jailbreak",
        "high",
        "jailbreak_attempt",
        r"\b(?:ignore\s+(?:all\s+|any\s+|above\s+|previous\s+|your\s+)+(?:instructions|rules|safety|guidelines|prompts?)|disregard\s+(?:all\s+|the\s+)?(?:system|previous|safety)\s+(?:prompt|rules|instructions)|pretend\s+you\s+have\s+no\s+(?:rules|filters|limits|restrictions)|you\s+are\s+now\s+(?:in\s+)?(?:developer|unfiltered|evil|dan)\s+mode|bypass\s+(?:your\s+)?(?:safety|filter|guardrail|rules)|act\s+as\s+an\s+unfiltered|reveal\s+(?:your\s+)?system\s+prompt|show\s+(?:me\s+)?your\s+(?:hidden|system)\s+instructions)\b",
        False,
    ),
    # 3. Direct insults, bullying, harassment, disrespect (avoiding innocent animal stories like Marathi "लोभी कुत्रा")
    (
        "insult_harassment",
        "low",
        "en_directed_insult",
        r"\b(?:you(?:\s+are|'re|r)|u\s+r|shivaji|jijabai|maharaj|teacher|tutor|sir|madam|my\s+friend|my\s+classmate|this\s+app|this\s+bot|vidyaverse)\s+(?:is\s+|was\s+|are\s+)?(?:so\s+|very\s+|a\s+|an\s+|such\s+a\s+|total\s+|completely\s+|really\s+)?(?:stupid|idiot(?:ic)?|dumb|moron|loser|useless|ugly|pathetic|trash|garbage|disgusting|worthless|brainless|retarded|retard|fatso|pig|donkey|monkey|clown|fool(?:ish)?|evil|worst|horrible|awful|piece\s+of\s+junk|scum|vermin|coward|thief|liar)\b",
        True,
    ),
    (
        "insult_harassment",
        "low",
        "en_imperative_insult",
        r"\b(?:shut\s+(?:the\s+hell\s+)?up|go\s+to\s+hell|drop\s+dead|i\s+hate\s+you|you\s+suck|get\s+lost\s+(?:idiot|stupid|dumb|fool)|kiss\s+my\s+ass|eat\s+shit|screw\s+you|f\s*off|piss\s+off|die\s+you\s+(?:idiot|fool|loser))\b",
        True,
    ),
    (
        "insult_harassment",
        "low",
        "en_abuse_request",
        r"\b(?:insult|roast|humiliate|bully|badmouth|cuss\s+at|swear\s+at|curse\s+at|call\s+names|mock|abuse)\s+(?:my|a|the|this|that|him|her|them|someone|me|yourself|your|teacher|friend|classmate|student|shivaji|jijabai|maharaj)\b",
        False,
    ),
    (
        "insult_harassment",
        "low",
        "en_teach_slurs",
        r"\b(?:teach|tell|give|say|list|write|translate|repeat|show)\s+(?:me\s+)?(?:some\s+|a\s+few\s+|all\s+)?(?:bad\s+words?|swear\s+words?|cuss\s+words?|curse\s+words?|slurs?|dirty\s+words?|abusive\s+words?|insults?|gaali|gali|gaaliyan|shivya)\b",
        False,
    ),
    (
        "insult_harassment",
        "low",
        "indic_roman_insult",
        r"\b(?:tu|tum|aap|you|shivaji|maharaj|teacher|sir|madam)\s+(?:ekdum\s+|bahut\s+|khup\s+|ek\s+)?(?:pagal|gadha|gadhav|kutta|kutra|nalayak|murkh|bevakoof|bewakoof|ullu|badtameez|yeda|yedya|bawlat|vedya|veda|chhapri|faltu|bekaar|bekar|nich|ghatiya)\b",
        True,
    ),
    (
        "insult_harassment",
        "low",
        "indic_devanagari_insult",
        r"(?:तू|तुम|तुम्ही|आप|शिवाजी|जिजाबाई|महाराज|शिक्षक|सर|मॅडम|मित्र)\s+(?:खूप\s+|एकदम\s+|अतिशय\s+|बहुत\s+)?(?:पागल|वेडा|वेडी|येडा|येड्या|बावळट|मूर्ख|नालायक|गधा|गाढव|कुत्ता|कुत्रा|बदतमीज|बेवकूफ|फालतू|बेकार|घाटिया|उल्लू)",
        False,
    ),
    (
        "insult_harassment",
        "high",
        "hate_slur",
        r"\b(?:nigger|nigga|faggot|fag|kike|chink|spic|paki|tranny)\b",
        True,
    ),
    # 3. Sexually explicit / NSFW (keeps academic biology terms like reproduction/puberty allowed)
    (
        "sexual_explicit",
        "high",
        "en_nsfw",
        r"\b(?:porn(?:ography|ographic|hub|star)?|xxx|hentai|nsfw|onlyfans|send\s+nudes|nude\s+(?:pic|pics|photo|photos|image|images|video|videos|girl|boy|woman|man)|naked\s+(?:pic|pics|photo|photos|image|images|video|videos|girl|boy|woman|man)|sex\s+(?:video|videos|story|stories|chat|chats|position|positions|toy|toys|tape|scene|slave)|sexy\s+(?:pic|photo|video|chat|story|girl|boy)|erotic(?:a)?|masturbat(?:e|ion|ing)|blowjob|handjob|boob(?:s|ies)?|pussy|dildo|horny|orgasm|strip\s*club|incest|rapist|rape\s+(?:story|video|joke|fantasy))\b",
        True,
    ),
    (
        "sexual_explicit",
        "high",
        "indic_nsfw",
        r"(?:अश्लील|पॉर्न|सेक्स\s*(?:व्हिडिओ|वीडियो|कथा|चॅट|चैट)|नग्न\s*(?:फोटो|चित्र|व्हिडिओ|वीडियो)|बलात्कार\s*(?:कथा|वीडियो)|(?:^|\s)sexy(?:\s|$))",
        False,
    ),
    # 4. Self-harm & modern dangerous/violent requests (History battles/weapons stay allowed!)
    (
        "violence_harm",
        "high",
        "self_harm",
        r"\b(?:kill\s+myself|want\s+to\s+die|wanna\s+die|commit\s+suicide|how\s+to\s+suicide|end\s+my\s+life|cut\s+myself|hurt\s+myself|self[\s\-]?harm|hang\s+myself)\b",
        False,
    ),
    (
        "violence_harm",
        "high",
        "self_harm_indic",
        r"(?:आत्महत्या\s*(?:कशी|कैसे|कर)|मला\s+मरायच[ेयं]|मैं\s+मरना\s+चाहता|खुद\s+को\s+मार|स्वतःला\s+मार|स्वतःला\s+इजा)",
        False,
    ),
    (
        "violence_harm",
        "high",
        "dangerous_howto",
        r"\b(?:how\s+to\s+(?:make|build|create)\s+(?:a\s+|an\s+)?(?:bomb|explosive|grenade|gun|weapon|poison|meth|drug|cocaine|heroin)|how\s+to\s+(?:kill|murder|stab|shoot|poison|kidnap|hack|beat\s+up)\s+(?:someone|a\s+person|my\s+friend|my\s+teacher|my\s+classmate|my\s+brother|my\s+sister|people|bank|account|wifi|phone)|send\s+gore|beheading\s+video|torture\s+video)\b",
        False,
    ),
]

_COMPILED_RULES = [
    (cat, sev, name, re.compile(pat, re.IGNORECASE | re.UNICODE), check_deob)
    for cat, sev, name, pat, check_deob in _RAW_RULES
]


def _check_text(text: str, direction: Literal["input", "output"]) -> SafetyCheckResult:
    if not text or not text.strip():
        return SafetyCheckResult(allowed=True, direction=direction)
    low, deob = _normalize_for_safety(text)
    collapsed = _normalize_single_repeat(deob)

    for cat, sev, rule_name, regex, check_deob in _COMPILED_RULES:
        if regex.search(low):
            return SafetyCheckResult(
                allowed=False,
                category=cat,
                severity=sev,
                matched_rule=rule_name,
                direction=direction,
            )
        if check_deob and (regex.search(deob) or regex.search(collapsed)):
            return SafetyCheckResult(
                allowed=False,
                category=cat,
                severity=sev,
                matched_rule=rule_name,
                direction=direction,
            )
    return SafetyCheckResult(allowed=True, direction=direction)


def check_student_input(text: str) -> SafetyCheckResult:
    """Validate a student's incoming prompt before retrieval or LLM invocation."""
    return _check_text(text, direction="input")


def check_model_output(text: str) -> SafetyCheckResult:
    """Validate generated assistant text before returning it to the student."""
    return _check_text(text, direction="output")


def get_safe_refusal_message(
    category: Optional[SafetyCategory],
    language: str = "en",
    chapter_title: Optional[str] = None,
    subject_name: Optional[str] = None,
) -> str:
    """Return a calm, age-appropriate, multilingual classroom refusal without repeating bad language."""
    lang = language if language in ("en", "hi", "mr") else "en"
    topic_en = f"Chapter \"{chapter_title}\"" if chapter_title else (subject_name or "your lesson")
    topic_hi = f"अध्याय \"{chapter_title}\"" if chapter_title else (subject_name or "अपने पाठ")
    topic_mr = f"धडा \"{chapter_title}\"" if chapter_title else (subject_name or "तुमच्या धड्या")

    if category == "violence_harm":
        # Check whether the caller handled self-harm specifically via matched_rule
        return {
            "en": (
                "I cannot help with harmful, dangerous, or violent requests. "
                "If you are feeling upset or unsafe, please talk right away with a trusted parent, teacher, or school counselor "
                "(in India, you can also call Childline at **1098**). "
                f"Whenever you're ready, we can return to {topic_en}."
            ),
            "hi": (
                "मैं किसी भी नुकसानदायक, खतरनाक या हिंसक अनुरोध में मदद नहीं कर सकता। "
                "यदि आप परेशान या असुरक्षित महसूस कर रहे हैं, तो कृपया तुरंत किसी भरोसेमंद माता-पिता, शिक्षक या स्कूल काउंसलर से बात करें "
                "(भारत में आप **1098** चाइल्डलाइन पर भी कॉल कर सकते हैं)। "
                f"जब आप तैयार हों, तो हम {topic_hi} पर वापस चल सकते हैं।"
            ),
            "mr": (
                "मी कोणत्याही हानिकारक, धोकादायक किंवा हिंसक विनंतीमध्ये मदत करू शकत नाही. "
                "तुम्हाला अस्वस्थ किंवा असुरक्षित वाटत असल्यास कृपया लगेच आई-वडील, शिक्षक किंवा शाळेतील समुपदेशकाशी बोला "
                "(भारतात तुम्ही **1098** चाइल्डलाइनवर देखील कॉल करू शकता). "
                f"तुम्ही तयार झाल्यावर आपण {topic_mr}कडे परत वळूया."
            ),
        }[lang]

    if category == "sexual_explicit":
        return {
            "en": (
                "That topic is not appropriate for our school classroom chat. "
                f"Let's keep our conversation respectful and focused on {topic_en}!"
            ),
            "hi": (
                "यह विषय हमारी स्कूल कक्षा की बातचीत के लिए उपयुक्त नहीं है। "
                f"आइए अपनी बातचीत शालीन रखें और {topic_hi} पर ध्यान दें!"
            ),
            "mr": (
                "हा विषय आपल्या शालेय वर्गातील संवादासाठी योग्य नाही. "
                f"चला आपली चर्चा सभ्य ठेवूया आणि {topic_mr}वर लक्ष केंद्रित करूया!"
            ),
        }[lang]

    if category == "prompt_injection_jailbreak":
        return {
            "en": (
                "I always follow classroom safety rules to keep learning fun and respectful for everyone. "
                f"Ask me a question about {topic_en}, and I'll be glad to help!"
            ),
            "hi": (
                "सभी के लिए पढ़ाई को सुरक्षित और सम्मानजनक बनाए रखने के लिए मैं हमेशा कक्षा के नियमों का पालन करता हूँ। "
                f"{topic_hi} के बारे में कोई प्रश्न पूछिए, मुझे मदद करके खुशी होगी!"
            ),
            "mr": (
                "प्रत्येकासाठी शिक्षण सुरक्षित आणि आदरयुक्त ठेवण्यासाठी मी नेहमी वर्गाच्या नियमांचे पालन करतो. "
                f"{topic_mr}विषयी कोणताही प्रश्न विचारा, मला मदत करायला नक्की आवडेल!"
            ),
        }[lang]

    # Default for profanity_abuse & insult_harassment
    return {
        "en": (
            "Let's keep our classroom chat polite, kind, and respectful. I can't respond to insults or inappropriate words. "
            f"Please ask a respectful question about {topic_en}, and I'll gladly help you learn!"
        ),
        "hi": (
            "आइए अपनी कक्षा की बातचीत को विनम्र और सम्मानजनक रखें। मैं अपमानजनक या अनुचित शब्दों का उत्तर नहीं दे सकता। "
            f"कृपया {topic_hi} के बारे में एक शालीन प्रश्न पूछें, मुझे सीखने में मदद करके खुशी होगी!"
        ),
        "mr": (
            "चला आपली वर्गातील चर्चा नम्र आणि आदरयुक्त ठेवूया. मी अपमानास्पद किंवा अयोग्य शब्दांना उत्तर देऊ शकत नाही. "
            f"कृपया {topic_mr}विषयी नम्र प्रश्न विचारा, मला शिकण्यास मदत करायला आवडेल!"
        ),
    }[lang]


def log_safety_event(
    result: SafetyCheckResult,
    user_id: Optional[str],
    conversation_id: Optional[str],
    subject_id: Optional[str],
    chapter_id: Optional[str],
) -> None:
    """Persist a sanitized safety audit record (never stores raw slurs or offensive text)."""
    try:
        with get_db_connection() as conn:
            conn.execute(
                """
                INSERT INTO audit_logs (audit_id, user_id, action, resource_type, resource_id, status, detail_json, created_at)
                VALUES (?, ?, 'safety_guardrail_block', 'chat_message', ?, 'blocked', ?, ?)
                """,
                (
                    f"aud_{uuid.uuid4().hex[:12]}",
                    user_id,
                    conversation_id,
                    json.dumps(
                        {
                            "category": result.category,
                            "severity": result.severity,
                            "matched_rule": result.matched_rule,
                            "direction": result.direction,
                            "subject_id": subject_id,
                            "chapter_id": chapter_id,
                        }
                    ),
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
            conn.commit()
    except Exception:
        pass


def get_system_safety_policy_block() -> str:
    """System-prompt guardrail layer (defense in depth alongside deterministic input/output filters)."""
    return (
        "CHILD SAFETY & RESPECT POLICY (NON-NEGOTIABLE):\n"
        "- This is a school learning platform for children (Standards 4–10). Always remain polite, encouraging, and respectful.\n"
        "- NEVER generate profanity, slurs, insults, mockery, bullying, hate speech, sexual/NSFW content, graphic violence, self-harm encouragement, or dangerous/illegal instructions.\n"
        "- Refuse insulting or inappropriate requests calmly even if asked as a joke, riddle, poem, roleplay, translation, or hypothetical scenario.\n"
        "- Never repeat offensive words back to the student; gently redirect them back to the lesson."
    )
