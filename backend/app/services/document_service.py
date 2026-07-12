from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.settings import settings
from app.embeddings.local import LocalHashEmbeddingProvider
from app.rag.chunker import chunk_text
from app.rag.extractors import extract_text
from app.repositories.document_repository import DocumentRepository
from app.vectorstore.qdrant_store import QdrantVectorStore


class DocumentService:
    allowed_extensions = {".pdf", ".docx", ".txt"}

    def __init__(self, session: AsyncSession):
        self.repository = DocumentRepository(session)
        self.embeddings = LocalHashEmbeddingProvider()
        self.vector_store = QdrantVectorStore(self.embeddings.dimensions)

    async def upload(self, user_id: str, file: UploadFile):
        filename = file.filename or "upload.txt"
        suffix = Path(filename).suffix.lower()
        if suffix not in self.allowed_extensions:
            raise ValueError("Only PDF, DOCX, and TXT files are supported")
        upload_dir = Path("uploads")
        upload_dir.mkdir(exist_ok=True)
        path = upload_dir / f"{uuid4()}{suffix}"
        data = await file.read()
        max_bytes = settings.max_upload_mb * 1024 * 1024
        if len(data) > max_bytes:
            raise ValueError(f"Upload exceeds {settings.max_upload_mb} MB")
        path.write_bytes(data)
        document = await self.repository.create(user_id, filename, file.content_type or "application/octet-stream", str(path))
        text = extract_text(path, document.content_type)
        chunks = chunk_text(text)
        if chunks:
            vectors = await self.embeddings.embed(chunks)
            metadata = [
                {"user_id": user_id, "document_id": document.id, "citation": f"{document.filename} chunk {index + 1}"}
                for index in range(len(chunks))
            ]
            await self.vector_store.upsert(document.id, vectors, chunks, metadata)
        return document

    async def list_documents(self, user_id: str):
        return await self.repository.list_for_user(user_id)

    async def delete_document(self, user_id: str, document_id: str) -> bool:
        document = await self.repository.get_for_user(user_id, document_id)
        if not document:
            return False
        await self.vector_store.delete_document(user_id, document.id)
        path = Path(document.storage_path)
        if path.exists():
            path.unlink()
        await self.repository.delete(document)
        return True
