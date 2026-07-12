from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.graph import AssistantGraph
from app.embeddings.local import LocalHashEmbeddingProvider
from app.memory.redis_memory import ShortTermMemory
from app.rag.retriever import Retriever
from app.repositories.conversation_repository import ConversationRepository
from app.services.llm import get_chat_model
from app.tools.registry import ToolRegistry
from app.vectorstore.qdrant_store import QdrantVectorStore


class ChatService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.conversations = ConversationRepository(session)
        self.memory = ShortTermMemory()
        self.embeddings = LocalHashEmbeddingProvider()
        self.retriever = Retriever(self.embeddings, QdrantVectorStore(self.embeddings.dimensions))
        self.tools = ToolRegistry(session)
        self.llm = get_chat_model()

    async def respond(self, user_id: str, message: str, conversation_id: str | None, document_id: str | None) -> tuple[str, str]:
        try:
            conversation = await self.conversations.get_or_create(user_id, conversation_id, message[:80] or "New conversation")
            await self.conversations.add_message(conversation.id, "user", message)
            await self.memory.append(conversation.id, "user", message)
            graph = AssistantGraph(self.conversations, self.memory, self.retriever, self.tools, self.llm)
            result = await graph.run(
                {"user_id": user_id, "conversation_id": conversation.id, "document_id": document_id, "message": message}
            )
            response = result["response"]
            await self.conversations.add_message(conversation.id, "assistant", response)
            await self.memory.append(conversation.id, "assistant", response)
            await self.session.commit()
            return conversation.id, response
        except Exception as exc:
            await self.session.rollback()
            raise RuntimeError(f"/api/chat/stream failed in ChatService.respond: {exc}") from exc

    async def stream(self, user_id: str, message: str, conversation_id: str | None, document_id: str | None) -> AsyncIterator[str]:
        try:
            conversation_id, response = await self.respond(user_id, message, conversation_id, document_id)
            yield f"event: conversation\ndata: {conversation_id}\n\n"
            for token in response.split(" "):
                lines = token.split("\n")
                sse_lines = "\n".join(f"data: {line}" for line in lines)
                yield f"{sse_lines} \n\n"
            yield "event: done\ndata: ok\n\n"
        except Exception as exc:
            yield "event: error\n"
            yield f"data: Route /api/chat/stream failed: {exc}\n\n"

    async def history(self, user_id: str, conversation_id: str):
        return await self.conversations.history(user_id, conversation_id)
