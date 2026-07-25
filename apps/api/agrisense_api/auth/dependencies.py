from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, Header, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agrisense_api.auth.security import hash_session_token
from agrisense_api.core.errors import APIError
from agrisense_api.db.models.entities import Farm, FarmProfile, User, UserSession
from agrisense_api.db.session import get_db_session

SessionDependency = Annotated[AsyncSession, Depends(get_db_session)]


async def require_bearer_header(
    authorization: Annotated[str | None, Header()] = None,
) -> str:
    """Reject missing or malformed auth before opening a database session."""
    if authorization is None:
        raise _unauthorized()
    scheme, separator, token = authorization.partition(" ")
    if separator != " " or scheme.casefold() != "bearer" or not token:
        raise _unauthorized()
    return token


async def optional_account(
    session: SessionDependency,
    authorization: Annotated[str | None, Header()] = None,
) -> tuple[User, Farm, FarmProfile, UserSession] | None:
    if authorization is None:
        return None
    scheme, separator, token = authorization.partition(" ")
    if separator != " " or scheme.casefold() != "bearer" or not token:
        raise _unauthorized()

    result = await session.execute(
        select(UserSession, User, Farm, FarmProfile)
        .join(User, User.id == UserSession.user_id)
        .join(Farm, Farm.user_id == User.id)
        .join(FarmProfile, FarmProfile.farm_id == Farm.id)
        .where(
            UserSession.token_hash == hash_session_token(token),
            UserSession.revoked_at.is_(None),
            UserSession.expires_at > datetime.now(UTC),
            User.is_active.is_(True),
        )
        .order_by(Farm.created_at.asc())
        .limit(1)
    )
    row = result.one_or_none()
    if row is None:
        raise _unauthorized()
    user_session, user, farm, profile = row
    return user, farm, profile, user_session


async def require_account(
    account: Annotated[
        tuple[User, Farm, FarmProfile, UserSession] | None,
        Depends(optional_account),
    ],
) -> tuple[User, Farm, FarmProfile, UserSession]:
    if account is None:
        raise _unauthorized()
    return account


def _unauthorized() -> APIError:
    return APIError(
        status_code=status.HTTP_401_UNAUTHORIZED,
        code="AUTHENTICATION_REQUIRED",
        message="Please sign in to access this profile.",
    )
