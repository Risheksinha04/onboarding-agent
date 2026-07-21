# Intelligent Email-Based Onboarding Agent

An AI-powered agent that onboards new employees entirely over email: it asks
for mandatory details, parses whatever comes back (however it's formatted),
chases only what's missing, answers ad-hoc questions in the same breath, and
sends a confirmation the moment everything required has been collected —
all inside **one continuous email thread**.

## How it satisfies each requirement

| Requirement | Implementation |
|---|---|
| **1. Initiates onboarding** | `agent.initiate_onboarding()` sends a templated welcome email asking for Name, Qualification, DOB, Location. |
| **2. Processes incoming replies** | `agent.process_incoming()` + `extractor.py` parse the reply, extract whichever of the 4 fields are present, and diff against what's already been collected. |
| **3. Follow-up mechanism** | If any fields remain missing, `agent.process_incoming()` sends a reply (using `In-Reply-To`/`References` headers + the original tagged subject) asking only for what's still needed. |
| **4. Query handling** | `extractor.contains_query()` detects embedded questions; `knowledge_base.py` answers from a static FAQ, with an optional LLM fallback (`llm.answer_query_with_llm`) for anything not covered. The answer is woven into the *same* follow-up/completion email. |
| **5. Completion criteria** | Once `state_store.missing_fields()` is empty, status flips to `COMPLETE` and a confirmation email (summarizing all captured details) is sent. |

## Architecture

```
onboarding_agent/
  config.py          - all settings (mailbox, LLM, required fields, templates)
  email_client.py     - SMTP/IMAP transport (real) + MockTransport (demo/tests)
  state_store.py      - JSON-backed per-employee thread state (fields, status, log)
  extractor.py         - regex-first field extraction + question detection
  llm.py               - optional Anthropic API calls (extraction/QA fallback)
  knowledge_base.py    - editable FAQ list for query handling
  agent.py             - orchestration: the actual state machine + email copy
run_demo.py            - full simulated conversation, no network/credentials needed
run_live.py             - real entrypoint: initiate onboarding + poll a live inbox
requirements.txt
.env.example
```

**Design choices worth calling out:**

- **Threading is real, not cosmetic.** Every outgoing email carries proper
  `Message-ID`, `In-Reply-To`, and `References` headers built from the
  message IDs seen so far in that employee's thread, plus a consistent
  `[Onboarding]`-tagged subject as a secondary signal. This is what keeps
  everything in one Gmail/Outlook conversation view.
- **Rule-based first, LLM-assisted second.** `extractor.py` tries structured
  `Label: value` regex parsing first (deterministic, free, instant), and
  only calls the LLM for fields that are still missing — e.g. a reply like
  *"I did my B.Tech in 2022"* instead of `Qualification: B.Tech`. This keeps
  the system fully functional and testable with **zero external API calls**,
  while still being "AI-powered" when a key is available.
- **Transport-agnostic core.** `agent.py` only talks to a small `send` /
  `fetch_new` interface, so the identical logic runs against
  `MockTransport` (demo) or `SMTPIMAPTransport` (real Gmail/Outlook/any IMAP
  mailbox) — swapping one line in `run_live.py` / `run_demo.py`.
  In production, `state_store.py`'s JSON file would become a real DB table
  behind the same `get`/`save` interface — no other module would need to change.

## Running the demo (no setup required)

```bash
pip install -r requirements.txt
python run_demo.py
```

This simulates: onboarding-initiation -> employee replies with partial info
+ a question -> agent answers the question and follows up on what's missing
-> employee sends the rest -> agent sends the completion email. The full
transcript is included in this package as `demo_transcript.txt`, and printed
live when you run it yourself.

## Running against a real mailbox

1. `cp .env.example .env` and fill in your mailbox credentials (a Gmail
   "App Password" works well) and, optionally, `ANTHROPIC_API_KEY` to turn
   on LLM-assisted extraction/query-answering.
2. `export $(cat .env | xargs)`
3. Kick off onboarding for new hires:
   ```bash
   echo "email,name
   new.hire@example.com,Arjun" > new_hires.csv
   python run_live.py --initiate new_hires.csv
   ```
4. Start the polling loop that handles every reply from then on:
   ```bash
   python run_live.py --poll
   ```

## Extending it

- **More fields required?** Add to `REQUIRED_FIELDS` / `FIELD_LABELS` in
  `config.py` and a matching regex in `extractor.py` — nothing else changes.
- **More FAQs?** Add entries to `knowledge_base.FAQS`.
- **Swap LLM provider?** Only `llm.py` needs to change; everything else
  depends only on its three functions (`extract_fields_with_llm`,
  `detect_query_with_llm`, `answer_query_with_llm`).
- **Multiple employees at once?** Already supported — state is keyed per
  employee email address, so `run_live.py --poll` can process replies from
  any number of concurrent onboarding threads correctly.
