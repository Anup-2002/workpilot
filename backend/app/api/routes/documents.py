from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import current_user_id
from app.core.database import get_session
from app.schemas.document import DocumentAskRequest, DocumentOut
from app.services.chat_service import ChatService
from app.services.document_service import DocumentService

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("/upload", response_model=DocumentOut)
async def upload_document(
    file: UploadFile = File(...),
    session: AsyncSession = Depends(get_session),
    user_id: str = Depends(current_user_id),
):
    try:
        document = await DocumentService(session).upload(user_id, file)
        await session.commit()
        return document
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("", response_model=list[DocumentOut])
async def list_documents(session: AsyncSession = Depends(get_session), user_id: str = Depends(current_user_id)):
    return await DocumentService(session).list_documents(user_id)


@router.delete("/{document_id}")
async def delete_document(
    document_id: str,
    session: AsyncSession = Depends(get_session),
    user_id: str = Depends(current_user_id),
):
    deleted = await DocumentService(session).delete_document(user_id, document_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Document not found")
    await session.commit()
    return {"deleted": True, "document_id": document_id}


@router.post("/{document_id}/ask")
async def ask_document(
    document_id: str,
    request: DocumentAskRequest,
    session: AsyncSession = Depends(get_session),
    user_id: str = Depends(current_user_id),
):
    conversation_id, response = await ChatService(session).respond(user_id, request.question, request.conversation_id, document_id)
    return {"conversation_id": conversation_id, "response": response}
