from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from agrisense_api.auth.dependencies import (
    SessionDependency,
    require_account,
)
from agrisense_api.auth.security import (
    hash_password,
    issue_session_token,
    normalize_bd_mobile,
    verify_password,
)
from agrisense_api.core.errors import APIError
from agrisense_api.db.models.entities import Farm, FarmProfile, User, UserSession
from agrisense_api.schemas.account import (
    AccountProfile,
    AuthSession,
    ProfileUpdate,
    SignInRequest,
    SignOutResponse,
    SignUpRequest,
)

router = APIRouter(tags=["authentication"])
AccountDependency = Annotated[
    tuple[User, Farm, FarmProfile, UserSession],
    Depends(require_account),
]
SESSION_LIFETIME = timedelta(days=30)


def _profile(user: User, farm: Farm, profile: FarmProfile) -> AccountProfile:
    return AccountProfile.model_validate(
        {
            "user_id": user.id,
            "farm_id": farm.id,
            "display_name": user.display_name or "Farmer",
            "phone_e164": user.phone_e164 or "",
            "mobile_operator": user.mobile_operator,
            "preferred_language": user.preferred_language,
            "location": farm.location_text or "",
            "farm_size_value": profile.farm_size_value,
            "farm_size_unit": profile.farm_size_unit,
            "soil_type": profile.soil_type,
            "water_availability": profile.water_availability,
            "budget_bdt": profile.budget_bdt,
            "target_season": profile.target_season,
        }
    )


def _session_response(
    token: str,
    user: User,
    farm: Farm,
    profile: FarmProfile,
) -> AuthSession:
    return AuthSession(
        access_token=token,
        expires_in_seconds=int(SESSION_LIFETIME.total_seconds()),
        profile=_profile(user, farm, profile),
    )


@router.post("/auth/signup", response_model=AuthSession, status_code=status.HTTP_201_CREATED)
async def sign_up(payload: SignUpRequest, session: SessionDependency) -> AuthSession:
    phone_e164, operator = normalize_bd_mobile(payload.phone)
    existing = await session.scalar(select(User.id).where(User.phone_e164 == phone_e164))
    if existing is not None:
        raise APIError(
            status_code=status.HTTP_409_CONFLICT,
            code="PHONE_ALREADY_REGISTERED",
            message="This mobile number already has an account. Please sign in.",
        )

    user_id, farm_id = uuid4(), uuid4()
    password_hash, password_salt = hash_password(payload.password)
    token, token_hash = issue_session_token()
    user = User(
        id=user_id,
        external_subject=f"account:{user_id}",
        phone_e164=phone_e164,
        mobile_operator=operator.value,
        password_hash=password_hash,
        password_salt=password_salt,
        display_name=payload.display_name.strip(),
        preferred_language=payload.preferred_language,
    )
    farm = Farm(
        id=farm_id,
        user_id=user_id,
        name=f"{payload.display_name.strip()}'s farm",
        location_text=payload.location.strip(),
    )
    profile = FarmProfile(
        id=uuid4(),
        farm_id=farm_id,
        farm_size_value=payload.farm_size_value,
        farm_size_unit=payload.farm_size_unit.value,
        soil_type=payload.soil_type.value,
        water_availability=payload.water_availability.value,
        budget_bdt=payload.budget_bdt,
        target_season=payload.target_season.value,
        preferred_language=payload.preferred_language,
        confirmed_at=datetime.now(UTC),
    )
    expires_at = datetime.now(UTC) + SESSION_LIFETIME
    login_session = UserSession(
        id=uuid4(),
        user_id=user_id,
        token_hash=token_hash,
        expires_at=expires_at,
    )
    session.add(user)
    await session.flush()
    session.add(farm)
    await session.flush()
    session.add_all([profile, login_session])
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise APIError(
            status_code=status.HTTP_409_CONFLICT,
            code="PHONE_ALREADY_REGISTERED",
            message="This mobile number already has an account. Please sign in.",
        ) from None
    return _session_response(token, user, farm, profile)


@router.post("/auth/signin", response_model=AuthSession)
async def sign_in(payload: SignInRequest, session: SessionDependency) -> AuthSession:
    phone_e164, _ = normalize_bd_mobile(payload.phone)
    result = await session.execute(
        select(User, Farm, FarmProfile)
        .join(Farm, Farm.user_id == User.id)
        .join(FarmProfile, FarmProfile.farm_id == Farm.id)
        .where(User.phone_e164 == phone_e164, User.is_active.is_(True))
        .order_by(Farm.created_at.asc())
        .limit(1)
    )
    row = result.one_or_none()
    if row is None:
        raise _invalid_credentials()
    user, farm, profile = row
    if (
        user.password_hash is None
        or user.password_salt is None
        or not verify_password(payload.password, user.password_hash, user.password_salt)
    ):
        raise _invalid_credentials()

    token, token_hash = issue_session_token()
    session.add(
        UserSession(
            id=uuid4(),
            user_id=user.id,
            token_hash=token_hash,
            expires_at=datetime.now(UTC) + SESSION_LIFETIME,
        )
    )
    await session.commit()
    return _session_response(token, user, farm, profile)


@router.post("/auth/signout", response_model=SignOutResponse)
async def sign_out(account: AccountDependency, session: SessionDependency) -> SignOutResponse:
    account[3].revoked_at = datetime.now(UTC)
    await session.commit()
    return SignOutResponse()


@router.get("/auth/me", response_model=AccountProfile)
@router.get("/profile", response_model=AccountProfile)
async def get_profile(account: AccountDependency) -> AccountProfile:
    user, farm, profile, _ = account
    return _profile(user, farm, profile)


@router.put("/profile", response_model=AccountProfile)
async def update_profile(
    payload: ProfileUpdate,
    account: AccountDependency,
    session: SessionDependency,
) -> AccountProfile:
    user, farm, profile, _ = account
    user.display_name = payload.display_name.strip()
    user.preferred_language = payload.preferred_language
    farm.location_text = payload.location.strip()
    farm.normalized_location = None
    farm.latitude = None
    farm.longitude = None
    farm.timezone = None
    profile.farm_size_value = payload.farm_size_value
    profile.farm_size_unit = payload.farm_size_unit.value
    profile.soil_type = payload.soil_type.value
    profile.water_availability = payload.water_availability.value
    profile.budget_bdt = payload.budget_bdt
    profile.target_season = payload.target_season.value
    profile.preferred_language = payload.preferred_language
    profile.confirmed_at = datetime.now(UTC)
    await session.commit()
    return _profile(user, farm, profile)


def _invalid_credentials() -> APIError:
    return APIError(
        status_code=status.HTTP_401_UNAUTHORIZED,
        code="INVALID_CREDENTIALS",
        message="The mobile number or password is incorrect.",
    )
