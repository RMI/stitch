"""Pytest fixtures for stitch-api tests."""

from collections.abc import AsyncIterator, Callable, Collection
from functools import partial
from unittest.mock import AsyncMock, MagicMock

import pytest
from httpx import ASGITransport, AsyncClient
from polyfactory.pytest_plugin import register_fixture
from sqlalchemy import event, insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from stitch.ogsi.model import SOURCE_PRIORITY

from stitch.api.db.config import UnitOfWork, get_session_factory, get_uow
from stitch.api.db.model import (
    FacilitySourcePriority,
    StitchBase,
    UserModel,
)
from stitch.api.auth import StaticAuthProvider, TokenClaims, get_auth_provider
from stitch.api.auth.permissions import ALL_PERMISSIONS
from stitch.api.entities import User
from stitch.api.main import app
from stitch.api.settings import PostgresConfig, Settings, SqliteConfig, get_settings
from .factories import FacilityBaseFactory, ResourceFactory
from .utils import make_create_resource, make_resource, make_source


# The settings classes read a ``.env`` file relative to the working directory,
# and ``make`` runs the suite from the repo root, so ``Settings()`` would
# otherwise pick up a developer's local ``.env`` and mask the declared code
# defaults that tests assert against. Disable dotenv loading here; real env vars
# (e.g. OTEL_TRACES_EXPORTER, set in the rootdir conftest) still win. Importing
# ``app`` above already built the cached settings singleton off ``.env``, so
# clear it — the next read rebuilds it from defaults.
for _settings_cls in (PostgresConfig, Settings, SqliteConfig):
    _settings_cls.model_config["env_file"] = None
get_settings.cache_clear()


@pytest.fixture
def anyio_backend() -> str:
    """Use asyncio backend only (aiosqlite doesn't support trio)."""
    return "asyncio"


@pytest.fixture
def test_user() -> User:
    """Test user entity for dependency injection."""
    return User(
        id=1, sub="test|user-1", email="test@test.com", name="Test User", role="admin"
    )


@pytest.fixture
def test_user_model() -> UserModel:
    """Test user ORM model for database seeding."""
    return UserModel(
        id=1,
        sub="test|user-1",
        name="Test User",
        email="test@test.com",
    )


@pytest.fixture
def mock_session() -> MagicMock:
    """Mock AsyncSession with common methods."""
    session = MagicMock(spec=AsyncSession)
    session.get = AsyncMock(return_value=None)
    session.add = MagicMock()
    session.flush = AsyncMock()
    session.commit = AsyncMock()
    session.rollback = AsyncMock()
    session.close = AsyncMock()
    return session


@pytest.fixture
def mock_session_factory(mock_session: MagicMock) -> MagicMock:
    """Mock async_sessionmaker that returns mock_session."""
    factory = MagicMock(spec=async_sessionmaker)
    factory.return_value = mock_session
    return factory


@pytest.fixture
def mock_uow(mock_session: MagicMock) -> MagicMock:
    """Mock UnitOfWork, installed as the app's unit of work for this test."""
    uow = MagicMock(spec=UnitOfWork)
    uow.session = mock_session
    uow.commit = AsyncMock()
    uow.rollback = AsyncMock()

    async def override_get_uow() -> AsyncIterator[UnitOfWork]:
        yield uow

    app.dependency_overrides[get_uow] = override_get_uow
    return uow


@pytest.fixture
def grant(
    integration_session_factory: async_sessionmaker[AsyncSession],
) -> Callable[..., None]:
    """Authenticate requests as a caller holding exactly the given permissions."""

    def _grant(permissions: Collection[str], sub: str = "test|user-1") -> None:
        provider = StaticAuthProvider(
            TokenClaims(
                sub=sub,
                email="test@test.com",
                name="Test User",
                permissions=frozenset(permissions),
            )
        )
        app.dependency_overrides[get_auth_provider] = lambda: provider
        app.dependency_overrides[get_session_factory] = lambda: (
            integration_session_factory
        )

    return _grant


@pytest.fixture(autouse=True)
def reset_dependency_overrides():
    """Reset FastAPI dependency overrides and auth caches after each test."""
    yield
    # clear() rather than rebind: the mounted v2 app shares this dict.
    app.dependency_overrides.clear()
    get_auth_provider.cache_clear()
    get_settings.cache_clear()


@pytest.fixture
async def integration_engine():
    """In-memory SQLite async engine for integration tests."""
    non_view_tables = [
        t for t in StitchBase.metadata.sorted_tables if not t.info.get("is_view")
    ]
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        echo=False,
    )

    @event.listens_for(engine.sync_engine, "connect")
    def _enforce_foreign_keys(dbapi_connection, _record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    async with engine.begin() as conn:
        await conn.run_sync(StitchBase.metadata.create_all, tables=non_view_tables)
        # Production seeds facility_source_priority via Alembic; the test schema
        # is built with create_all, so seed the priority order here from the
        # canonical SOURCE_PRIORITY constant.
        await conn.execute(
            insert(FacilitySourcePriority),
            [
                {"source": source, "priority": i + 1}
                for i, source in enumerate(SOURCE_PRIORITY)
            ],
        )
    yield engine
    await engine.dispose()


@pytest.fixture
async def integration_session_factory(
    integration_engine,
) -> async_sessionmaker[AsyncSession]:
    """Session factory bound to integration test engine."""
    return async_sessionmaker(
        integration_engine,
        expire_on_commit=False,
    )


@pytest.fixture
async def integration_session(
    integration_session_factory: async_sessionmaker[AsyncSession],
) -> AsyncIterator[AsyncSession]:
    """Fresh async session for integration tests."""
    async with integration_session_factory() as session:
        yield session


@pytest.fixture
async def seeded_integration_session(
    integration_session: AsyncSession,
    test_user_model: UserModel,
) -> AsyncSession:
    """Integration session with test user already created."""
    integration_session.add(test_user_model)
    await integration_session.commit()
    return integration_session


@pytest.fixture
async def client(
    integration_session_factory: async_sessionmaker[AsyncSession],
    test_user_model: UserModel,
    grant: Callable[..., None],
) -> AsyncIterator[AsyncClient]:
    """AsyncClient on a fresh SQLite database, as user 1 holding every permission."""

    async with integration_session_factory() as session:
        session.add(test_user_model)
        await session.commit()

    grant(ALL_PERMISSIONS)

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test/api/v1",
    ) as ac:
        yield ac


register_fixture(ResourceFactory, name="facility_resource_factory", scope="function")
register_fixture(FacilityBaseFactory, name="facility_base_factory", scope="function")


@pytest.fixture(scope="function")
def source_maker(facility_base_factory: FacilityBaseFactory):
    return partial(make_source, fact=facility_base_factory)


@pytest.fixture(scope="function")
def og_res_fact(
    facility_resource_factory: ResourceFactory,
    facility_base_factory: FacilityBaseFactory,
):
    fact = partial(
        make_resource, fact=facility_resource_factory, base_fact=facility_base_factory
    )
    return fact


@pytest.fixture(scope="function")
def og_create_res_fact(
    facility_resource_factory: ResourceFactory,
    facility_base_factory: FacilityBaseFactory,
):
    fact = partial(
        make_create_resource,
        factory=facility_resource_factory,
        base_factory=facility_base_factory,
    )
    return fact
