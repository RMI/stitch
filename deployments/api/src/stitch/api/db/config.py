from collections.abc import AsyncIterator
from functools import lru_cache
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from stitch.core.observability import setup_sqlalchemy_tracing

from stitch.api.observability import register_query_timing
from stitch.api.settings import get_settings


class UnitOfWork:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]):
        self._session_factory = session_factory
        self._session: AsyncSession | None = None

    @property
    def session(self) -> AsyncSession:
        if self._session is None:
            raise RuntimeError("UnitOfWork not started. Use 'async with uow:'")
        return self._session

    async def __aenter__(self) -> "UnitOfWork":
        self._session = self._session_factory()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        session = self.session
        try:
            if exc_type is not None:
                await self.rollback()
            else:
                try:
                    await self.commit()
                except BaseException:
                    await self.rollback()
                    raise
        finally:
            self._session = None
            await session.close()

    async def commit(self) -> None:
        await self.session.commit()

    async def rollback(self) -> None:
        await self.session.rollback()


@lru_cache
def get_engine() -> AsyncEngine:
    settings = get_settings()
    engine = create_async_engine(
        settings.get_database_url(),
        echo=not settings.is_prod,
        pool_pre_ping=True,
    )
    register_query_timing(
        engine.sync_engine,
        slow_query_ms=settings.slow_query_ms,
        log_all_queries=settings.log_all_queries,
    )
    # Per-query spans (separate from the aggregate timing listener above).
    # get_engine is @lru_cache'd, so this instruments the engine once per
    # process — SQLAlchemyInstrumentor is not safely re-entrant per engine.
    # setup_sqlalchemy_tracing is a no-op when tracing is disabled.
    setup_sqlalchemy_tracing(engine.sync_engine, settings=settings)
    return engine


@lru_cache
def get_session_factory() -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(get_engine(), expire_on_commit=False)


SessionFactoryDep = Annotated[
    async_sessionmaker[AsyncSession], Depends(get_session_factory)
]


async def get_uow(session_factory: SessionFactoryDep) -> AsyncIterator[UnitOfWork]:
    async with UnitOfWork(session_factory) as uow:
        yield uow


async def dispose_engine() -> None:
    await get_engine().dispose()
    get_engine.cache_clear()
    get_session_factory.cache_clear()


EngineDep = Annotated[AsyncEngine, Depends(get_engine)]
UnitOfWorkDep = Annotated[UnitOfWork, Depends(get_uow, scope="function")]
