"""
email_client.py
----------------
Handles all actual email I/O, and correct RFC-5322 threading so every
follow-up / query-response stays in the SAME email thread as the original
onboarding email (via Message-ID / In-Reply-To / References headers, plus
a stable, tagged subject line as a secondary matching signal).

Two transports are provided behind the same interface (`send`, `fetch_new`):

  * SMTPIMAPTransport - a real transport for production use, talking to an
    actual mailbox over SMTP (send) and IMAP (receive).
  * MockTransport - an in-memory transport with no network dependency, used
    by run_demo.py so the whole agent can be exercised and verified without
    needing real mail credentials.

Both transports emit/consume the same lightweight `EmailMessage` dataclass,
so agent.py never needs to know which transport is in play.
"""

import email
import imaplib
import smtplib
import uuid
from dataclasses import dataclass, field
from email.message import EmailMessage as PyEmailMessage
from email.utils import make_msgid, parseaddr
from typing import List, Optional

from . import config


@dataclass
class EmailMessage:
    message_id: str            # import dataclass, field(self.message_id)
    in_reply_to: Optional[str]
    references: List[str]
    subject: str
    sender: str
    recipient: str
    body: str
    raw_id: str = field(default_factory=lambda: str(uuid.uuid4()))


# Real transport (production)
class SMTPIMAPTransport:
    def __init__(self):
        self.user = config.MAILBOX_USER
        self.password = config.MAILBOX_PASSWORD

    def send(self, to_addr: str, subject: str, body: str,
              in_reply_to: Optional[str] = None,
              references: Optional[List[str]] = None) -> str:
        msg = PyEmailMessage()
        msg["From"] = f"{config.HR_SENDER_NAME} <{self.user}>"
        msg["To"] = to_addr
        msg["Subject"] = subject
        new_id = make_msgid()
        msg["Message-ID"] = new_id
        if in_reply_to:
            msg["In-Reply-To"] = in_reply_to
        if references:
            msg["References"] = " ".join(references)
        msg.set_content(body)

        with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT) as server:
            server.starttls()
            server.login(self.user, self.password)
            server.send_message(msg)
        return new_id

    def fetch_new(self) -> List[EmailMessage]:
        """Fetch unseen emails from the configured folder and parse them
        into EmailMessage objects, tagging them as seen afterwards."""
        results = []
        with imaplib.IMAP4_SSL(config.IMAP_HOST, config.IMAP_PORT) as imap:     #Context manager, email port: 993
            imap.login(self.user, self.password)
            imap.select(config.MAILBOX_FOLDER)
            status, data = imap.search(None, "UNSEEN")     #None means use the default
            if status != "OK":
                return results
            for num in data[0].split():   #to iterate over each unread message
                status, msg_data = imap.fetch(num, "(RFC822)")      #RFC822 is the technical spec name for the standard email message format — headers + body, all of it, unparsed)
                if status != "OK":
                    continue
                raw_email = msg_data[0][1]
                parsed = email.message_from_bytes(raw_email)
                results.append(self._to_email_message(parsed))
        return results
     # Conversion Function
    @staticmethod
    def _to_email_message(parsed) -> EmailMessage:     #converts raw(parsed) email to clean message object
        body = ""
        if parsed.is_multipart():
            for part in parsed.walk():
                if part.get_content_type() == "text/plain":
                    body = part.get_payload(decode=True).decode(errors="ignore")
                    break
        else:
            body = parsed.get_payload(decode=True).decode(errors="ignore")

        references_hdr = parsed.get("References", "")
        return EmailMessage(
            message_id=parsed.get("Message-ID", ""),
            in_reply_to=parsed.get("In-Reply-To"),
            references=references_hdr.split()
            if references_hdr else [],
            subject=parsed.get("Subject", ""),
            sender=parseaddr(parsed.get("From", ""))[1],
            recipient=parseaddr(parsed.get("To", ""))[1],
            body=body,
        )


# Mock transport (demo / testing - no network required)
class MockTransport:
    """
    Simulates a mailbox in memory. `outbox` records every email the agent
    sends (so a demo script can print/inspect it). `inject_reply` lets a
    test/demo simulate the employee replying, which then shows up in the
    next `fetch_new()` call - exactly like a real inbox poll would.
    """

    def __init__(self):
        self.outbox: List[EmailMessage] = []
        self._pending_inbound: List[EmailMessage] = []
        self.hr_address = "hr-onboarding@acmecorp.example"

    def send(self, to_addr: str, subject: str, body: str,
              in_reply_to: Optional[str] = None,
              references: Optional[List[str]] = None) -> str:
        new_id = f"<{uuid.uuid4()}@waynecorp.example>"
        msg = EmailMessage(
            message_id=new_id,
            in_reply_to=in_reply_to,
            references=references or [],
            subject=subject,
            sender=self.hr_address,
            recipient=to_addr,
            body=body,
        )
        self.outbox.append(msg)
        return new_id

    def inject_reply(self, from_addr: str, subject: str, body: str,
                      in_reply_to: str, references: List[str]):
        """Used by the demo to simulate the employee's reply landing in the inbox."""
        msg = EmailMessage(
            message_id=f"<{uuid.uuid4()}@employee.example>",
            in_reply_to=in_reply_to,
            references=references,
            subject=subject,
            sender=from_addr,
            recipient=self.hr_address,
            body=body,
        )
        self._pending_inbound.append(msg)

    def fetch_new(self) -> List[EmailMessage]:
        msgs, self._pending_inbound = self._pending_inbound, []
        return msgs


def get_transport(mock: bool = False):
    return MockTransport() if mock else SMTPIMAPTransport()
