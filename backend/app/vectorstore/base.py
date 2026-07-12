from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class RetrievedChunk:
    text: str
    score: float
    document_id: str
    citation: str


class VectorStore(ABC):
    @abstractmethod
    async def upsert(self, document_id: str, vectors: list[list[float]], chunks: list[str], metadata: list[dict]) -> None:
        raise NotImplementedError

    @abstractmethod
    async def search(self, query_vector: list[float], user_id: str, document_id: str | None = None, limit: int = 5) -> list[RetrievedChunk]:
        raise NotImplementedError

    async def delete_document(self, user_id: str, document_id: str) -> None:
        raise NotImplementedError
