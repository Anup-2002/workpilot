from app.embeddings.base import EmbeddingProvider
from app.vectorstore.base import RetrievedChunk, VectorStore


class Retriever:
    def __init__(self, embeddings: EmbeddingProvider, vector_store: VectorStore):
        self.embeddings = embeddings
        self.vector_store = vector_store

    async def retrieve(self, user_id: str, query: str, document_id: str | None = None) -> list[RetrievedChunk]:
        query_vector = (await self.embeddings.embed([query]))[0]
        return await self.vector_store.search(query_vector, user_id=user_id, document_id=document_id)

