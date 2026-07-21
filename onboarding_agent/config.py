"""
config.py
---------
Central configuration for the onboarding agent.

All secrets (SMTP/IMAP credentials, API keys) are read from environment
variables so the same code works in demo mode (no real mailbox) and in
live mode (a real corporate mailbox), without ever hardcoding secrets.
"""

import os

# ---------------------------------------------------------------------------
# Mailbox / transport configuration (used only in LIVE mode)
# ---------------------------------------------------------------------------
IMAP_HOST = os.environ.get("ONBOARD_IMAP_HOST", "imap.gmail.com")
IMAP_PORT = int(os.environ.get("ONBOARD_IMAP_PORT", "993"))
SMTP_HOST = os.environ.get("ONBOARD_SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.environ.get("ONBOARD_SMTP_PORT", "587"))
MAILBOX_USER = os.environ.get("ONBOARD_MAILBOX_USER", "")
MAILBOX_PASSWORD = os.environ.get("ONBOARD_MAILBOX_PASSWORD", "")
MAILBOX_FOLDER = os.environ.get("ONBOARD_MAILBOX_FOLDER", "INBOX")

# How often (seconds) the live poller checks the inbox for new replies.
POLL_INTERVAL_SECONDS = int(os.environ.get("ONBOARD_POLL_INTERVAL", "60"))

# ---------------------------------------------------------------------------
# LLM configuration (optional - used to make extraction/query-answering
# robust to free-form / messy email text). If ANTHROPIC_API_KEY is not set,
# the agent gracefully falls back to rule-based regex extraction and a
# static FAQ knowledge base, so the system is fully functional either way.
# ---------------------------------------------------------------------------
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
ANTHROPIC_MODEL = os.environ.get("ONBOARD_LLM_MODEL", "claude-sonnet-4-6")
USE_LLM = bool(ANTHROPIC_API_KEY)

# ---------------------------------------------------------------------------
# Business rules
# ---------------------------------------------------------------------------
REQUIRED_FIELDS = ["name", "qualification", "date_of_birth", "location"]

FIELD_LABELS = {
    "name": "Full Name",
    "qualification": "Highest Qualification",
    "date_of_birth": "Date of Birth (DD-MM-YYYY)",
    "location": "Current Location / City",
}

COMPANY_NAME = os.environ.get("ONBOARD_COMPANY_NAME", "Wayne Corp")
HR_SENDER_NAME = os.environ.get("ONBOARD_HR_SENDER_NAME", "HR Onboarding Team")
SUBJECT_TAG = "[Onboarding]"  # kept in the subject line so replies thread correctly

# Where conversation state is persisted (JSON file store; swap for a real DB
# such as Postgres/SQLite in production by replacing state_store.py).
STATE_FILE = os.environ.get(
    "ONBOARD_STATE_FILE",
    os.path.join(os.path.dirname(__file__), "..", "data", "onboarding_state.json"),
)
