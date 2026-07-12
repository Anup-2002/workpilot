from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.integration import CalendarEvent, EmailDelivery


class EmailDeliveryRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(
        self,
        user_id: str,
        recipient: str,
        subject: str,
        body: str,
        status: str,
        provider_message_id: str | None = None,
        error: str | None = None,
    ) -> EmailDelivery:
        delivery = EmailDelivery(
            user_id=user_id,
            recipient=recipient,
            subject=subject,
            body=body,
            status=status,
            provider_message_id=provider_message_id,
            error=error,
        )
        self.session.add(delivery)
        await self.session.flush()
        return delivery


class CalendarEventRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(
        self,
        user_id: str,
        title: str,
        description: str,
        starts_at: datetime,
        ends_at: datetime,
        location: str | None,
        attendees: str,
        ics_path: str,
    ) -> CalendarEvent:
        event = CalendarEvent(
            user_id=user_id,
            title=title,
            description=description,
            starts_at=starts_at,
            ends_at=ends_at,
            location=location,
            attendees=attendees,
            ics_path=ics_path,
        )
        self.session.add(event)
        await self.session.flush()
        return event

    async def list_for_user(self, user_id: str) -> list[CalendarEvent]:
        result = await self.session.execute(
            select(CalendarEvent).where(CalendarEvent.user_id == user_id).order_by(CalendarEvent.starts_at.desc())
        )
        return list(result.scalars().all())

    async def get_for_user(self, user_id: str, event_id: str) -> CalendarEvent | None:
        result = await self.session.execute(select(CalendarEvent).where(CalendarEvent.id == event_id, CalendarEvent.user_id == user_id))
        return result.scalar_one_or_none()
