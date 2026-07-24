from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import ConfigDict, Field

from agrisense_api.schemas.common import APIModel


class ConversationCreate(APIModel):
    model_config = ConfigDict(extra="forbid")

    language: str = Field(default="en", min_length=2, max_length=16)
    farmer_name: str | None = Field(default=None, min_length=1, max_length=160)
    farm_name: str | None = Field(default=None, min_length=1, max_length=160)


class ConversationCreated(APIModel):
    conversation_id: UUID
    user_id: UUID
    farm_id: UUID
    thread_id: UUID
    status: Literal["active"] = "active"
