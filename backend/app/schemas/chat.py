from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=8000)
    conversation_id: str | None = None
    document_id: str | None = None


class MessageOut(BaseModel):
    id: str
    role: str
    content: str


class ConversationOut(BaseModel):
    id: str
    title: str
    messages: list[MessageOut]

