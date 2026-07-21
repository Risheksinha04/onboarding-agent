"""
extractor.py
------------
Extracts the four mandatory onboarding fields (name, qualification,
date_of_birth, location) from an employee's free-form email reply, and
detects whether the reply also contains a question that needs answering.

Strategy:
  1. Try structured "Label: value" style regex parsing first (fast, free,
     deterministic - works well when the employee replies using the
     template we send them).
  2. For any field still missing, and only if an LLM is configured
     (config.USE_LLM), fall back to an LLM-based free-text extraction pass
     so casually-worded replies ("I did my B.Tech in 2022") still work.
  3. Independently, detect embedded questions with keyword heuristics and
     (if enabled) an LLM check, so query-handling works even when the
     employee mixes their answers and their questions in one email.
"""

import re

from . import config, llm

# --- Regex patterns for the "structured reply" case -----------------------

_LABEL_PATTERNS = {
    "name": r"(?:^|\n)[^\n]{0,20}?\b(?:name)\s*[:\-/]\s*(.+)",
    "qualification": r"(?:^|\n)[^\n]{0,20}?\b(?:qualification|degree|education)\s*[:\-/]\s*(.+)",
    "date_of_birth": r"(?:^|\n)[^\n]{0,20}?\b(?:date of birth|dob|d\.o\.b\.?)\s*[:\-/]\s*(.+)",
    "location": r"(?:^|\n)[^\n]{0,20}?\b(?:location|city|current location|address)\s*[:\-/]\s*(.+)",
}

_DATE_PATTERN = re.compile(r"\b(\d{1,2}[\/\\\-.]\d{1,2}[\/\\\-.]\d{2,4})\b")
_QUESTION_KEYWORDS = [
    "?", "what", "when", "where", "how", "which", "could you", "can you",
    "please let me know", "please clarify", "do i need", "am i required",
    "is there", "will i", "should i",
]


def _clean(value: str) -> str:
    return value.strip().strip(".,;").strip()


def extract_fields_regex(body: str) -> dict:
    fields = {}
    for field, pattern in _LABEL_PATTERNS.items():
        match = re.search(pattern, body, flags=re.IGNORECASE)
        if match:
            fields[field] = _clean(match.group(1))
        else:
            fields[field] = None

    # Secondary pass: a bare date anywhere in the body, if DOB label missing.
    if not fields.get("date_of_birth"):
        date_match = _DATE_PATTERN.search(body)
        if date_match:
            fields["date_of_birth"] = date_match.group(1)

    return fields


def looks_like_question(body: str) -> bool:
    lowered = body.lower()
    return any(kw in lowered for kw in _QUESTION_KEYWORDS)


def extract_fields(body: str) -> dict:
    """Combined regex + optional-LLM extraction. Never overwrites a
    regex-confirmed value with a lower-confidence LLM guess."""
    fields = extract_fields_regex(body)

    if config.USE_LLM and any(v is None for v in fields.values()):
        llm_fields = llm.extract_fields_with_llm(body)
        for k, v in llm_fields.items():
            if not fields.get(k) and v:
                fields[k] = _clean(v)

    return fields


def contains_query(body: str) -> bool:
    """Detect whether the email contains a genuine question to answer."""
    if looks_like_question(body):
        return True
    if config.USE_LLM:
        return llm.detect_query_with_llm(body)
    return False


def extract_query_text(body: str) -> str:
    """Best-effort isolation of the question-bearing sentence(s) for a cleaner
    answer prompt (falls back to the whole body if nothing better is found)."""
    sentences = re.split(r"(?<=[.?!])\s+", body.strip())
    question_sentences = [s for s in sentences if "?" in s or looks_like_question(s)]
    return " ".join(question_sentences) if question_sentences else body
