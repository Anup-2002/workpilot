from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.note import Note


class NoteRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, user_id: str, title: str, body: str) -> Note:
        note = Note(user_id=user_id, title=title[:160], body=body)
        self.session.add(note)
        await self.session.flush()
        return note

    async def list_for_user(self, user_id: str) -> list[Note]:
        result = await self.session.execute(select(Note).where(Note.user_id == user_id).order_by(Note.created_at.desc()))
        return list(result.scalars().all())
