"""
knowledge_base.py
------------------
A small, easily-editable FAQ knowledge base used to answer common employee
questions (joining formalities, documents required, etc.) without needing
an LLM call. If USE_LLM is enabled and a question doesn't match any FAQ
closely enough, the agent falls back to an LLM-generated answer grounded
in this same knowledge base (see llm.py: answer_query_with_llm).
"""

FAQS = [
    {
        "keywords": ["document", "documents", "papers", "proof", "certificate"],
        "question": "What documents are required for joining?",
        "answer": (
            "Please carry the following documents on your joining day:\n"
            "  1. Government-issued photo ID (Aadhaar / Passport / Voter ID)\n"
            "  2. PAN Card\n"
            "  3. Highest qualification degree certificate and mark sheets\n"
            "  4. Previous employer's relieving & experience letter (if applicable)\n"
            "  5. Last 3 months' salary slips (if applicable)\n"
            "  6. Passport-size photographs (4 copies)\n"
            "  7. Bank account proof (cancelled cheque / passbook front page)"
        ),
    },
    {
        "keywords": ["joining formalit", "first day", "induction", "orientation"],
        "question": "What are the joining formalities?",
        "answer": (
            "Joining formalities include document verification, signing the "
            "offer/appointment letter, a company orientation session, IT asset "
            "and email account setup, and an introduction to your reporting "
            "manager and team. This typically takes half a day."
        ),
    },
    {
        "keywords": ["laptop", "asset", "system", "hardware"],
        "question": "Will I be provided a laptop?",
        "answer": (
            "Yes, a company laptop and any required accessories will be issued "
            "to you on your first day by the IT team, once document "
            "verification is complete."
        ),
    },
    {
        "keywords": ["dress code", "attire"],
        "question": "What is the dress code?",
        "answer": "The dress code will be casuals on regular days and formals for client-facing days or events.",
    },
    {
        "keywords": ["timing", "shift", "working hours", "office hours"],
        "question": "What are the working hours?",
        "answer": "Standard working hours are 9:30 AM - 6:30 PM, Monday to Friday, with flexible sign-in within a 1-hour window.",
    },
    {
        "keywords": ["salary", "payslip", "compensation", "ctc"],
        "question": "When will I receive my salary details / payslip?",
        "answer": (
            "Detailed compensation breakup and payslip access will be shared "
            "by the Payroll team within your first week, once your employee "
            "record is created in the HRMS."
        ),
    },
    {
        "keywords": ["background check", "verification"],
        "question": "Is there a background verification process?",
        "answer": "Yes, a standard background verification (education & employment history) is conducted by our third-party partner and typically completes within 2-3 weeks of joining.",
    },
    {
        "keywords": ["location", "office address", "where is the office"],
        "question": "Where is the office located?",
        "answer": "Your reporting location and office address will be confirmed in a separate welcome kit email closer to your joining date.",
    },
]


def match_faq(text: str):
    """Return the best-matching FAQ dict for the given free text, or None."""
    text_lower = text.lower()
    best_match = None
    best_score = 0
    for faq in FAQS:
        score = sum(1 for kw in faq["keywords"] if kw in text_lower)
        if score > best_score:
            best_score = score
            best_match = faq
    return best_match if best_score > 0 else None


def knowledge_base_as_context() -> str:
    """Flatten the FAQ list into a text blob, useful as LLM grounding context."""
    lines = []
    for faq in FAQS:
        lines.append(f"Q: {faq['question']}\nA: {faq['answer']}")
    return "\n\n".join(lines)
