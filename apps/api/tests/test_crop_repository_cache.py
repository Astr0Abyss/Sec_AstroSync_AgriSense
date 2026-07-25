from unittest.mock import AsyncMock

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from agrisense_api.engines.repository import SqlAlchemyCropDataRepository
from tests.support.crop_engines import crop_bundle


@pytest.mark.asyncio
async def test_selected_crop_bundle_is_reused_within_one_agent_request() -> None:
    session = AsyncMock(spec=AsyncSession)
    session.scalar.return_value = object()
    repository = SqlAlchemyCropDataRepository(session)
    loaded = crop_bundle("mustard")
    loader = AsyncMock(return_value=[loaded])
    repository._load_bundles = loader  # type: ignore[method-assign]

    first = await repository.get_crop("mustard")
    second = await repository.get_crop("mustard")

    assert first is loaded
    assert second is loaded
    assert session.scalar.await_count == 1
    loader.assert_awaited_once()


@pytest.mark.asyncio
async def test_missing_optional_soil_table_is_cached_as_unavailable() -> None:
    session = AsyncMock(spec=AsyncSession)
    session.scalar.return_value = False
    repository = SqlAlchemyCropDataRepository(session)

    assert await repository._has_soil_requirements_table() is False
    assert await repository._has_soil_requirements_table() is False
    session.scalar.assert_awaited_once()
