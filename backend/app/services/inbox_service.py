import email
import imaplib
from email.header import decode_header

from app.config.settings import settings
from app.schemas.integration import InboxMessageOut


class InboxService:
    def is_configured(self) -> bool:
        return bool(settings.imap_host and settings.imap_username and settings.imap_password)

    async def recent(self, limit: int = 5) -> list[InboxMessageOut]:
        if not self.is_configured():
            return []

        messages: list[InboxMessageOut] = []
        with imaplib.IMAP4_SSL(settings.imap_host, settings.imap_port) as client:
            client.login(settings.imap_username, settings.imap_password)
            client.select("INBOX")
            status, data = client.search(None, "ALL")
            if status != "OK" or not data or not data[0]:
                return []
            ids = data[0].split()[-limit:]
            for message_id in reversed(ids):
                fetch_status, fetch_data = client.fetch(message_id, "(RFC822)")
                if fetch_status != "OK" or not fetch_data:
                    continue
                raw = fetch_data[0][1]
                parsed = email.message_from_bytes(raw)
                messages.append(
                    InboxMessageOut(
                        subject=self._decode(parsed.get("Subject", "(no subject)")),
                        sender=self._decode(parsed.get("From", "unknown sender")),
                        date=str(parsed.get("Date", "")),
                        preview=self._preview(parsed),
                    )
                )
        return messages

    def _decode(self, value: str) -> str:
        parts = decode_header(value)
        decoded: list[str] = []
        for text, charset in parts:
            if isinstance(text, bytes):
                decoded.append(text.decode(charset or "utf-8", errors="ignore"))
            else:
                decoded.append(text)
        return "".join(decoded)

    def _preview(self, message) -> str:
        if message.is_multipart():
            for part in message.walk():
                if part.get_content_type() == "text/plain":
                    payload = part.get_payload(decode=True)
                    if payload:
                        return payload.decode(part.get_content_charset() or "utf-8", errors="ignore")[:180]
            return ""
        payload = message.get_payload(decode=True)
        if not payload:
            return ""
        return payload.decode(message.get_content_charset() or "utf-8", errors="ignore")[:180]

