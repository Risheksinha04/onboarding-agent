"""
llm.py
------
Thin wrapper around the Anthropic Messages API. This is entirely optional:
if ANTHROPIC_API_KEY is not set, config.USE_LLM is False and callers should
use the rule-based fallbacks in extractor.py / knowledge_base.py instead.

Having this as a separate, small module means the "AI-powered" parts of the
agent (understanding messy natural-language replies, answering free-form
questions) are cleanly isolated and swappable.
"""

import json
import re

import requests

from . import config, knowledge_base

ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"


def _call_claude(system: str, user: str, max_tokens: int = 500) -> str:
    headers = {
        "x-api-key": config.ANTHROPIC_API_KEY,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }
    payload = {
        "model": config.ANTHROPIC_MODEL,
        "max_tokens": max_tokens,
        "system": system,
        "messages": [{"role": "user", "content": user}],
    }
    resp = requests.post(ANTHROPIC_URL, headers=headers, json=payload, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    return "".join(block.get("text", "") for block in data.get("content", []))


def extract_fields_with_llm(email_body: str) -> dict:
    """
    Ask Claude to extract the four required onboarding fields from free-form
    email text. Returns a dict with keys name/qualification/date_of_birth/
    location, each either a string or None if not present.
    """
    system = (
        "You extract structured onboarding fields from an employee's email reply. "
        "Return ONLY a JSON object (no markdown, no commentary) with exactly these "
        "keys: name, qualification, date_of_birth, location. "
        "Use null for any field that is not clearly present in the text. "
        "Do not guess or invent values."
    )
    user = f"Email body:\n---\n{email_body}\n---\nReturn the JSON object now."
    try:
        raw = _call_claude(system, user, max_tokens=300)
        raw = re.sub(r"^```json|```$", "", raw.strip(), flags=re.MULTILINE).strip()
        parsed = json.loads(raw)
        return {
            "name": parsed.get("name") or None,
            "qualification": parsed.get("qualification") or None,
            "date_of_birth": parsed.get("date_of_birth") or None,
            "location": parsed.get("location") or None,
        }
    except Exception:
        # Fail safe: if the LLM call errors out, return no extracted fields
        # rather than crashing the pipeline; regex extraction is tried first
        # anyway (see extractor.py), so this is only a secondary pass.
        return {"name": None, "qualification": None, "date_of_birth": None, "location": None}


def detect_query_with_llm(email_body: str) -> bool:
    """Ask Claude whether the email body contains a genuine question."""
    system = (
        "Answer with only 'YES' or 'NO'. Does the following email contain a "
        "question the sender wants answered (e.g. about joining formalities, "
        "documents, timing, etc.), as opposed to purely providing requested "
        "personal details?"
    )
    try:
        raw = _call_claude(system, email_body, max_tokens=5)
        return raw.strip().upper().startswith("Y")
    except Exception:
        return False


def answer_query_with_llm(question: str) -> str:
    """Generate a grounded answer to an employee question using the FAQ KB as context."""
    system = (
        "You are an HR onboarding assistant. Answer the employee's question "
        "helpfully and concisely using the knowledge base below as your primary "
        "source of truth. If the question isn't covered, give a brief, sensible, "
        "generic HR answer and note that specifics will be confirmed by the HR team.\n\n"
        f"KNOWLEDGE BASE:\n{knowledge_base.knowledge_base_as_context()}"
    )
    try:
        return _call_claude(system, question, max_tokens=400)
    except Exception:
        return (
            "Thanks for your question — I've noted it and our HR team will "
            "confirm the specifics shortly."
        )
