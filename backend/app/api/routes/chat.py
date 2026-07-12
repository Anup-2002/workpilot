from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import current_user_id
from app.core.database import get_session
from app.schemas.chat import ChatRequest, ConversationOut, MessageOut
from app.services.chat_service import ChatService

router = APIRouter(tags=["chat"])


@router.post("/chat/stream")
async def stream_chat(
    request: ChatRequest,
    session: AsyncSession = Depends(get_session),
    user_id: str = Depends(current_user_id),
):
    service = ChatService(session)
    return StreamingResponse(
        service.stream(user_id, request.message, request.conversation_id, request.document_id),
        media_type="text/event-stream",
    )


@router.get("/conversations/{conversation_id}", response_model=ConversationOut)
async def conversation_history(
    conversation_id: str,
    session: AsyncSession = Depends(get_session),
    user_id: str = Depends(current_user_id),
):
    conversation = await ChatService(session).history(user_id, conversation_id)
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return ConversationOut(
        id=conversation.id,
        title=conversation.title,
        messages=[MessageOut(id=message.id, role=message.role, content=message.content) for message in conversation.messages],
    )

