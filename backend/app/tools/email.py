import smtplib
from email.message import EmailMessage
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.config.settings import settings
from app.repositories.integration_repository import EmailDeliveryRepository
from app.tools.base import Tool, ToolResult


class EmailTool(Tool):
    name = "email"
    description = "Send an email through the configured SMTP provider, or draft when SMTP is not configured."

    def __init__(self, session: AsyncSession):
        self.repository = EmailDeliveryRepository(session)

    async def run(self, user_id: str, arguments: dict[str, Any]) -> ToolResult:
        recipient = str(arguments.get("recipient", "team@example.com"))
        subject = str(arguments.get("subject", "Follow up"))
        body = str(arguments.get("body", "Draft message"))

        if settings.email_provider.lower() != "smtp":
            delivery = await self.repository.create(user_id, recipient, subject, body, "draft")
            return ToolResult(self.name, f"Email saved as draft for {recipient}: {subject}", {"id": delivery.id, "status": "draft"})

        try:
            provider_id = await self._send_smtp(recipient, subject, body)
            delivery = await self.repository.create(user_id, recipient, subject, body, "sent", provider_message_id=provider_id)
            return ToolResult(self.name, f"Email sent to {recipient}: {subject}", {"id": delivery.id, "status": "sent"})
        except Exception as exc:
            delivery = await self.repository.create(user_id, recipient, subject, body, "failed", error=str(exc))
            return ToolResult(
                self.name,
                f"Email could not be sent, but the attempt was saved. Reason: {exc}",
                {"id": delivery.id, "status": "failed"},
            )

    async def _send_smtp(self, recipient: str, subject: str, body: str) -> str:
        if not settings.smtp_host or not settings.smtp_from_email:
            raise ValueError("SMTP is enabled but SMTP_HOST or SMTP_FROM_EMAIL is missing")

        message = EmailMessage()
        message["From"] = settings.smtp_from_email
        message["To"] = recipient
        message["Subject"] = subject
        message.set_content(body)

        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20) as client:
            if settings.smtp_use_tls:
                client.starttls()
            if settings.smtp_username and settings.smtp_password:
                client.login(settings.smtp_username, settings.smtp_password)
            refused = client.send_message(message)
            if refused:
                raise RuntimeError(f"SMTP refused recipients: {', '.join(refused.keys())}")
        return message["Message-ID"] or f"smtp:{recipient}:{subject}"
