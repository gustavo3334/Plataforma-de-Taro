from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import require_vip
from app.db.session import get_db
from app.models.entities import AIConversation, AIMessage, User
from app.schemas.api import AIMessageOut, AIMessageRequest, ConversationCreate, ConversationOut
from app.services.ai_provider import generate_ai_response

router = APIRouter(prefix="/ai", tags=["IA Keli"])


@router.post("/conversations", response_model=ConversationOut, status_code=status.HTTP_201_CREATED)
async def create_conversation(payload: ConversationCreate, current_user: User = Depends(require_vip), db: AsyncSession = Depends(get_db)):
    conversation = AIConversation(user_id=current_user.id, title=payload.title)
    db.add(conversation)
    await db.commit()
    await db.refresh(conversation)
    return conversation


@router.get("/conversations", response_model=list[ConversationOut])
async def list_conversations(current_user: User = Depends(require_vip), db: AsyncSession = Depends(get_db)):
    return list((await db.scalars(select(AIConversation).where(AIConversation.user_id == current_user.id).order_by(AIConversation.updated_at.desc()))).all())


@router.get("/conversations/{conversation_id}/messages", response_model=list[AIMessageOut])
async def list_messages(conversation_id: str, current_user: User = Depends(require_vip), db: AsyncSession = Depends(get_db)):
    conversation = await db.scalar(select(AIConversation).where(AIConversation.id == conversation_id, AIConversation.user_id == current_user.id))
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversa não encontrada")
    return list((await db.scalars(select(AIMessage).where(AIMessage.conversation_id == conversation_id).order_by(AIMessage.created_at))).all())


@router.post("/conversations/{conversation_id}/messages", response_model=list[AIMessageOut])
async def send_message(
    conversation_id: str,
    payload: AIMessageRequest,
    current_user: User = Depends(require_vip),
    db: AsyncSession = Depends(get_db),
):
    conversation = await db.scalar(select(AIConversation).where(AIConversation.id == conversation_id, AIConversation.user_id == current_user.id))
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversa não encontrada")
    user_message = AIMessage(conversation_id=conversation.id, role="user", content=payload.message)
    assistant_message = AIMessage(
        conversation_id=conversation.id,
        role="assistant",
        content=await generate_ai_response(payload.message, current_user.name),
    )
    db.add_all([user_message, assistant_message])
    conversation.title = payload.message[:80]
    await db.commit()
    await db.refresh(user_message)
    await db.refresh(assistant_message)
    return [user_message, assistant_message]


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_conversation(conversation_id: str, current_user: User = Depends(require_vip), db: AsyncSession = Depends(get_db)):
    conversation = await db.scalar(select(AIConversation).where(AIConversation.id == conversation_id, AIConversation.user_id == current_user.id))
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversa não encontrada")
    await db.delete(conversation)
    await db.commit()
