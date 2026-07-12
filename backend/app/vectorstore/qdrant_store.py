from uuid import uuid5, NAMESPACE_URL

from qdrant_client import AsyncQdrantClient
from qdrant_client.http.models import Distance, FieldCondition, Filter, FilterSelector, MatchValue, PointStruct, VectorParams

from app.config.settings import settings
from app.vectorstore.base import RetrievedChunk, VectorStore


class QdrantVectorStore(VectorStore):
    def __init__(self, dimensions: int):
        self.client = AsyncQdrantClient(url=settings.qdrant_url)
        self.collection = settings.qdrant_collection
        self.dimensions = dimensions

    async def ensure_collection(self) -> None:
        collections = await self.client.get_collections()
        if self.collection not in [item.name for item in collections.collections]:
            await self.client.create_collection(
                collection_name=self.collection,
                vectors_config=VectorParams(size=self.dimensions, distance=Distance.COSINE),
            )

    async def upsert(self, document_id: str, vectors: list[list[float]], chunks: list[str], metadata: list[dict]) -> None:
        await self.ensure_collection()
        points = [
            PointStruct(id=str(uuid5(NAMESPACE_URL, f"{document_id}:{index}")), vector=vector, payload={**metadata[index], "text": chunks[index]})
            for index, vector in enumerate(vectors)
        ]
        await self.client.upsert(collection_name=self.collection, points=points)

    async def search(self, query_vector: list[float], user_id: str, document_id: str | None = None, limit: int = 5) -> list[RetrievedChunk]:
        await self.ensure_collection()
        conditions = [FieldCondition(key="user_id", match=MatchValue(value=user_id))]
        if document_id:
            conditions.append(FieldCondition(key="document_id", match=MatchValue(value=document_id)))
        result = await self.client.search(
            collection_name=self.collection,
            query_vector=query_vector,
            query_filter=Filter(must=conditions),
            limit=limit,
        )
        return [
            RetrievedChunk(
                text=str(hit.payload.get("text", "")),
                score=float(hit.score),
                document_id=str(hit.payload.get("document_id", "")),
                citation=str(hit.payload.get("citation", "document")),
            )
            for hit in result
        ]

    async def delete_document(self, user_id: str, document_id: str) -> None:
        await self.ensure_collection()
        await self.client.delete(
            collection_name=self.collection,
            points_selector=FilterSelector(
                filter=Filter(
                    must=[
                        FieldCondition(key="user_id", match=MatchValue(value=user_id)),
                        FieldCondition(key="document_id", match=MatchValue(value=document_id)),
                    ]
                )
            ),
        )
