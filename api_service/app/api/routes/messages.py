from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.dependencies import get_message_service
from app.models import Message
from app.schemas.message import MessageCreate, MessageResponse
from app.services.exceptions import ConversationNotFoundError
from app.services.message_service import MessageService

router = APIRouter(
    prefix="/conversations/{conversation_id}/messages",
    tags=["messages"],
)


@router.post(
    "",
    response_model=MessageResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a user message in a conversation",
)
async def create_message(
    conversation_id: UUID,
    payload: MessageCreate,
    service: Annotated[MessageService, Depends(get_message_service)],
) -> Message:
    try:
        return await service.create_user_message(
            conversation_id=conversation_id,
            content=payload.content,
        )
    except ConversationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found",
        ) from exc
