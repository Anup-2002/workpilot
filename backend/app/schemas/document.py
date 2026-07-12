from datetime import datetime

from pydantic import BaseModel


class DocumentOut(BaseModel):
    id: str
    filename: str
    content_type: str
    created_at: datetime


class DocumentAskRequest(BaseModel):
    question: str
    conversation_id: str | None = None

