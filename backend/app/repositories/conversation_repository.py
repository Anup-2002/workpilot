from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.conversation import Conversation, Message


class ConversationRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_or_create(self, user_id: str, conversation_id: str | None, title: str) -> Conversation:
        if conversation_id:
            found = await self.session.get(Conversation, conversation_id)
            if found and found.user_id == user_id:
                return found
        conversation = Conversation(user_id=user_id, title=title[:160])
        self.session.add(conversation)
        await self.session.flush()
        return conversation

    async def add_message(self, conversation_id: str, role: str, content: str) -> Message:
        message = Message(conversation_id=conversation_id, role=role, content=content)
        self.session.add(message)
        await self.session.flush()
        return message

    async def history(self, user_id: str, conversation_id: str) -> Conversation | None:
        result = await self.session.execute(
            select(Conversation)
            .where(Conversation.id == conversation_id, Conversation.user_id == user_id)
            .options(selectinload(Conversation.messages))
        )
        return result.scalar_one_or_none()

    async def recent_messages(self, conversation_id: str, limit: int = 10) -> list[Message]:
        result = await self.session.execute(
            select(Message).where(Message.conversation_id == conversation_id).order_by(Message.created_at.desc()).limit(limit)
        )
        return list(reversed(result.scalars().all()))

