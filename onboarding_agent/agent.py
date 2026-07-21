"""
agent.py
The core onboarding agent. Owns the state machine for a single employee's
onboarding thread:

INITIATED --(reply received)--> AWAITING_INFO --(all fields present)--> COMPLETE

At every step it:
  * keeps the conversation in one email thread (Message-ID / In-Reply-To /
    References)
  * extracts whatever fields it can from each reply
  * answers any embedded question
  * asks for whatever is still missing
  * sends one final confirmation once everything required is collected

This module is transport-agnostic: it's driven by an EmailClient-like object
(see email_client.py) so the exact same logic runs against a real mailbox
or the in-memory mock used for the demo.
"""

from typing import List

from . import config, extractor, knowledge_base, state_store


class OnboardingAgent:
    def __init__(self, transport):
        self.transport = transport

    # 1. Initiation
    def initiate_onboarding(self, employee_email: str, employee_name_hint: str = "") -> dict:
        subject = f"{config.SUBJECT_TAG} Welcome to {config.COMPANY_NAME} - Let's get you onboarded!"
        body = self._render_request_email(employee_name_hint, first_time=True, missing=config.REQUIRED_FIELDS)           #building the text
        message_id = self.transport.send(employee_email, subject, body)       #sending the email SMTP
        record = state_store.new_record(employee_email, employee_name_hint, subject, message_id)
        state_store.append_log(record, "outbound", subject, body)
        state_store.save(record)
        return record

    def _render_request_email(self, name_hint: str, first_time: bool, missing: List[str]) -> str:
        greeting = f"Hi {name_hint}," if name_hint else "Hi,"
        field_lines = "\n".join(f"  - {config.FIELD_LABELS[f]}" for f in missing)

        if first_time:
            intro = (
                f"Welcome aboard, and congratulations on joining {config.COMPANY_NAME}!\n\n"
                "To get started with your onboarding, please reply to this email with the following details:"
            )
        else:
            intro = "Thanks for your reply! We still need a couple of details to complete your onboarding:"

        return (
            f"{greeting}\n\n"
            f"{intro}\n\n"
            f"{field_lines}\n\n"
            "You're welcome to reply with all details in one message (one per line), and feel free to "
            "ask any questions you have about joining formalities, documents required, or anything else "
            "in the same email - I'm happy to help.\n\n"
            f"Best regards,\n{config.HR_SENDER_NAME}\n{config.COMPANY_NAME}"
        )

    # 2 & 3 & 4. Process an incoming reply: extract fields, answer queries,
    # follow up on missing fields, or confirm completion.
    def process_incoming(self, incoming) -> dict:
        record = state_store.get(incoming.sender)
        if record is None:
            # Reply from someone we have no onboarding record for; ignore
            return None

        # state_store.append_log(record, "inbound", incoming.subject, incoming.body)
        # if incoming.message_id:
        #     record["message_ids_seen"].append(incoming.message_id)
        #
        # #Extract whatever fields we can from this reply
        # newly_extracted = extractor.extract_fields(incoming.body)
        # for field_name, value in newly_extracted.items():
        #     if value and not record["fields"].get(field_name):
        #         record["fields"][field_name] = value
        state_store.append_log(record, "inbound", incoming.subject, incoming.body)
        if incoming.message_id:
            record["message_ids_seen"].append(incoming.message_id)

        missing_before = state_store.missing_fields(record)

        #Extract whatever fields we can from this reply
        newly_extracted = extractor.extract_fields(incoming.body)
        for field_name, value in newly_extracted.items():
            if value and not record["fields"].get(field_name):
                record["fields"][field_name] = value

        # Fallback: exactly one field was still missing, nothing got
        # extracted for it, and the reply isn't a question - most likely the
        # employee just typed the bare value (e.g. "Delhi") with no label at
        # all. Treat the (short, single-line) reply body as that value.
        if len(missing_before) == 1:
            only_missing = missing_before[0]
            if not record["fields"].get(only_missing) and not extractor.contains_query(incoming.body):
                candidate = incoming.body.strip().splitlines()
                if candidate and len(candidate) <= 2 and len(candidate[0]) <= 60:
                    record["fields"][only_missing] = candidate[0].strip(" -*•:")


        # Detect and answer an embedded query
        query_answer = None
        if extractor.contains_query(incoming.body):
            question_text = extractor.extract_query_text(incoming.body)
            query_answer = self._answer_query(question_text)

        missing = state_store.missing_fields(record)
        references = record["message_ids_seen"]

        if not missing:
            #  Completion
            record["status"] = "COMPLETE"
            subject = f"Re: {record['thread_subject']}"
            body = self._render_completion_email(record, query_answer)
            new_id = self.transport.send(
                incoming.sender, subject, body,
                in_reply_to=incoming.message_id, references=references,
            )
            state_store.append_log(record, "outbound", subject, body)
            record["message_ids_seen"].append(new_id)
        else:
            record["status"] = "AWAITING_INFO"
            subject = f"Re: {record['thread_subject']}"
            body = self._render_followup_email(record, missing, query_answer)
            new_id = self.transport.send(
                incoming.sender, subject, body,
                in_reply_to=incoming.message_id, references=references,
            )
            state_store.append_log(record, "outbound", subject, body)
            record["message_ids_seen"].append(new_id)

        state_store.save(record)
        return record

    def _answer_query(self, question_text: str) -> str:
        faq = knowledge_base.match_faq(question_text)
        if faq:
            return faq["answer"]
        if config.USE_LLM:
            from . import llm  # local import keeps llm.py fully optional
            return llm.answer_query_with_llm(question_text)
        return (
            "Thanks for your question - I've noted it and our HR team will "
            "follow up shortly with specifics."
        )

    def _render_followup_email(self, record: dict, missing: List[str], query_answer: str) -> str:
        name = record["fields"].get("name") or record["employee_name_hint"]
        greeting = f"Hi {name}," if name else "Hi,"

        parts = [greeting, ""]
        collected = {k: v for k, v in record["fields"].items() if v}
        if collected:
            parts.append("Thanks, here's what we have so far:")
            parts += [f"  - {config.FIELD_LABELS[k]}: {v}" for k, v in collected.items()]
            parts.append("")

        if query_answer:
            parts.append("Regarding your question:")
            parts.append(query_answer)
            parts.append("")

        parts.append("We're still missing the following, could you please share these?")
        parts += [f"  - {config.FIELD_LABELS[f]}" for f in missing]
        parts.append("")
        parts.append(f"Best regards,\n{config.HR_SENDER_NAME}\n{config.COMPANY_NAME}")
        return "\n".join(parts)

    def _render_completion_email(self, record: dict, query_answer: str) -> str:
        name = record["fields"].get("name") or record["employee_name_hint"]
        greeting = f"Hi {name}," if name else "Hi,"

        parts = [greeting, ""]
        if query_answer:
            parts.append("Regarding your question:")
            parts.append(query_answer)
            parts.append("")

        parts.append(
            "Thank you! We've received all the required details and your "
            "onboarding information is now complete:"
        )
        parts += [f"  - {config.FIELD_LABELS[k]}: {v}" for k, v in record["fields"].items()]
        parts.append("")
        parts.append(
            "Our HR team will be in touch shortly with your joining kit, "
            "documentation checklist, and induction schedule. Welcome once "
            f"again to {config.COMPANY_NAME} — we're excited to have you on board!"
        )
        parts.append("")
        parts.append(f"Best regards,\n{config.HR_SENDER_NAME}\n{config.COMPANY_NAME}")
        return "\n".join(parts)

    # Polling loop entrypoint (used by run_live.py)
    def poll_once(self):
        processed = []
        for msg in self.transport.fetch_new():
            result = self.process_incoming(msg)
            if result:
                processed.append(result)
        return processed
