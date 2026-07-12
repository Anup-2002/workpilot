from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import Document


class DocumentRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, user_id: str, filename: str, content_type: str, storage_path: str) -> Document:
        document = Document(user_id=user_id, filename=filename, content_type=content_type, storage_path=storage_path)
        self.session.add(document)
        await self.session.flush()
        return document

    async def list_for_user(self, user_id: str) -> list[Document]:
        result = await self.session.execute(select(Document).where(Document.user_id == user_id).order_by(Document.created_at.desc()))
        return list(result.scalars().all())

    async def get_for_user(self, user_id: str, document_id: str) -> Document | None:
        result = await self.session.execute(select(Document).where(Document.id == document_id, Document.user_id == user_id))
        return result.scalar_one_or_none()

    async def delete(self, document: Document) -> None:
        await self.session.delete(document)
        await self.session.flush()
