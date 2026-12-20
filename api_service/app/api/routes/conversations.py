from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.api.dependencies import get_conversation_service
from app.models import Conversation
from app.schemas.conversation import ConversationCreate, ConversationResponse
from app.services.conversation_service import ConversationService

router = APIRouter(prefix="/conversations", tags=["conversations"])


@router.post(
    "",
    response_model=ConversationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a conversation",
)
async def create_conversation(
    payload: ConversationCreate,
    service: Annotated[
        ConversationService,
        Depends(get_conversation_service),
    ],
) -> Conversation:
    return await service.create_conversation(title=payload.title)
