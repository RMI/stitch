"""Integration tests for JIT user provisioning in require_user."""

import pytest
from sqlalchemy import select

from stitch.api.auth import TokenClaims, require_user
from stitch.api.db.config import UnitOfWork
from stitch.api.db.model.user import User as UserModel

OLD = ("Old Name", "old@example.com")
NEW = ("New Name", "new@example.com")


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("existing", "claim_name", "claim_email", "expected"),
    [
        pytest.param(None, *NEW, NEW, id="create"),
        pytest.param(None, None, None, (None, None), id="create-without-claims"),
        pytest.param(None, "", "  ", (None, None), id="create-blank-claims-as-null"),
        pytest.param(OLD, *NEW, NEW, id="update-existing"),
        pytest.param(OLD, "   ", "", OLD, id="blank-claims-keep-existing"),
    ],
)
async def test_require_user_provisions_user_row(
    integration_session_factory, existing, claim_name, claim_email, expected
):
    sub = "auth0|user-1"
    if existing:
        async with integration_session_factory() as session:
            session.add(UserModel(sub=sub, name=existing[0], email=existing[1]))
            await session.commit()

    claims = TokenClaims(sub=sub, name=claim_name, email=claim_email)
    user = await require_user()(claims, integration_session_factory)

    async with integration_session_factory() as session:
        rows = (await session.execute(select(UserModel))).scalars().all()
    assert [(r.id, r.sub, r.name, r.email) for r in rows] == [(user.id, sub, *expected)]
    assert (user.name, user.email, user.claims) == (*expected, claims)


@pytest.mark.anyio
@pytest.mark.parametrize(
    "existing",
    [pytest.param(None, id="create"), pytest.param(OLD, id="update-existing")],
)
async def test_provisioned_user_survives_request_rollback(
    integration_session_factory, existing
):
    """Provisioning commits in its own session, so a failing request keeps the row.

    Steps run in request order: provisioning (a dependency), then a handler
    write through the request's session, then a failure. The handler's row
    must be gone, proving the request really rolled back. The in-memory test
    database shares one connection between sessions, so a handler write made
    before provisioning would be committed along with it.
    """
    sub = "auth0|user-1"
    if existing:
        async with integration_session_factory() as session:
            session.add(UserModel(sub=sub, name=existing[0], email=existing[1]))
            await session.commit()

    claims = TokenClaims(sub=sub, name=NEW[0], email=NEW[1])
    with pytest.raises(RuntimeError):
        async with UnitOfWork(integration_session_factory) as uow:
            await require_user()(claims, integration_session_factory)
            uow.session.add(UserModel(sub="auth0|handler-write"))
            await uow.session.flush()
            raise RuntimeError("simulated handler failure")

    async with integration_session_factory() as session:
        rows = (await session.execute(select(UserModel))).scalars().all()
    assert [(r.sub, r.name, r.email) for r in rows] == [(sub, *NEW)]
