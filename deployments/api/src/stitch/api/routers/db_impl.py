from stitch.api.db.utils import resource_model_to_entity
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from stitch.api.db.model import ResourceModel
from sqlalchemy import select
from stitch.ogsi.model import OGFieldResource

from .errors import EntityNotFoundError


class ResourceRepository:
    session: AsyncSession

    async def get_by_id(self, id: int) -> OGFieldResource:
        stmt = (
            select(ResourceModel)
            .options(selectinload(ResourceModel.memberships))
            .where(ResourceModel.id == id)
        )
        model = await self.session.scalar(stmt)
        if model is None:
            raise EntityNotFoundError(f"No Resource with id `{id}` found.")
        await self.session.refresh(model, ["memberships"])
        return await resource_model_to_entity(
            self.session, model, licensed_sources=licensed_sources
        )
