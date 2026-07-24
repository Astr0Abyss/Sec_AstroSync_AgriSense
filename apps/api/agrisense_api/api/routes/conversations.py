from __future__ import annotations

from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from agrisense_api.auth.dependencies import optional_account
from agrisense_api.db.models.entities import (
    Conversation,
    Farm,
    FarmProfile,
    User,
    UserSession,
)
from agrisense_api.db.session import get_db_session
from agrisense_api.schemas.conversation import ConversationCreate, ConversationCreated

router = APIRouter(prefix="/conversations", tags=["conversations"])

SessionDependency = Annotated[AsyncSession, Depends(get_db_session)]
OptionalAccountDependency = Annotated[
    tuple[User, Farm, FarmProfile, UserSession] | None,
    Depends(optional_account),
]


@router.post(
    "",
    response_model=ConversationCreated,
    status_code=status.HTTP_201_CREATED,
)
async def create_conversation(
    payload: ConversationCreate,
    session: SessionDependency,
    account: OptionalAccountDependency,
) -> ConversationCreated:
    """Create a graph thread, hydrating a signed-in farmer's saved profile."""

    if account is not None:
        user, farm, _, _ = account
        user_id = user.id
        farm_id = farm.id
        conversation_id = uuid4()
        session.add(
            Conversation(
                id=conversation_id,
                user_id=user_id,
                farm_id=farm_id,
                language=user.preferred_language,
                status="active",
                current_stage="intake",
            )
        )
        await session.commit()
        return ConversationCreated(
            conversation_id=conversation_id,
            user_id=user_id,
            farm_id=farm_id,
            thread_id=conversation_id,
        )

    user_id = uuid4()
    farm_id = uuid4()
    conversation_id = uuid4()
    session.add(
        User(
            id=user_id,
            external_subject=f"anonymous:{user_id}",
            display_name=payload.farmer_name,
            preferred_language=payload.language,
        )
    )
    await session.flush()
    session.add(Farm(id=farm_id, user_id=user_id, name=payload.farm_name or "My farm"))
    await session.flush()
    session.add_all(
        [
            FarmProfile(
                id=uuid4(),
                farm_id=farm_id,
                preferred_language=payload.language,
            ),
            Conversation(
                id=conversation_id,
                user_id=user_id,
                farm_id=farm_id,
                language=payload.language,
                status="active",
                current_stage="intake",
            ),
        ]
    )
    await session.commit()
    return ConversationCreated(
        conversation_id=conversation_id,
        user_id=user_id,
        farm_id=farm_id,
        thread_id=conversation_id,
    )
