from typing import TypedDict

from app.vectorstore.base import RetrievedChunk


class AgentState(TypedDict, total=False):
    user_id: str
    conversation_id: str
    document_id: str | None
    message: str
    intent: str
    selected_tools: list[str]
    plan: list[dict]
    recent_messages: list[dict[str, str]]
    memory: list[dict[str, str]]
    chunks: list[RetrievedChunk]
    tool_outputs: list[str]
    google_tool_outputs: list[str]
    prompt: str
    response: str
    errors: list[str]

