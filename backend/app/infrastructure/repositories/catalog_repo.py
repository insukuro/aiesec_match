from __future__ import annotations

from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import OpportunityRequirementV1, OpportunityV1, SyncStateV1


class CatalogRepo:
    def __init__(self, session: AsyncSession):
        self._s = session

    async def fetch_cards(self, ids: list[int]) -> dict[int, OpportunityV1]:
        if not ids:
            return {}
        rows = (await self._s.execute(
            select(OpportunityV1).where(OpportunityV1.opportunity_id.in_(ids))
        )).scalars().all()
        return {r.opportunity_id: r for r in rows}

    async def fetch_requirements(self, ids: list[int]) -> dict[int, list[OpportunityRequirementV1]]:
        if not ids:
            return {}
        rows = (await self._s.execute(
            select(OpportunityRequirementV1).where(
                OpportunityRequirementV1.opportunity_id.in_(ids)
            )
        )).scalars().all()
        out: dict[int, list[OpportunityRequirementV1]] = {}
        for r in rows:
            out.setdefault(r.opportunity_id, []).append(r)
        return out

    async def list_opportunities(
        self, *,
        q: str | None,
        programme_kind: str | None,
        country_code: str | None,
        lc_id: int | None,
        family_key: str | None,
        only_open: bool,
        sort: str,
        limit: int,
        offset: int,
    ) -> tuple[list[OpportunityV1], int]:
        stmt = select(OpportunityV1)
        if q:
            stmt = stmt.where(OpportunityV1.title.ilike(f"%{q}%"))
        if programme_kind:
            stmt = stmt.where(OpportunityV1.programme_kind == programme_kind)
        if country_code:
            stmt = stmt.where(OpportunityV1.country_code == country_code)
        if lc_id is not None:
            stmt = stmt.where(OpportunityV1.lc_id == lc_id)
        if family_key:
            stmt = stmt.where(OpportunityV1.family_key == family_key)
        if only_open:
            stmt = stmt.where(
                OpportunityV1.is_open.is_(True),
                OpportunityV1.available_openings > 0,
            )

        total = (await self._s.execute(
            select(func.count()).select_from(stmt.subquery())
        )).scalar_one()

        if sort == "closing":
            stmt = stmt.order_by(
                OpportunityV1.applications_close_date.asc().nulls_last(),
                OpportunityV1.opportunity_id.asc(),
            )
        elif sort == "chance":
            ratio = (
                OpportunityV1.available_openings.cast(float)
                / func.greatest(OpportunityV1.applicants_count, 1)
            )
            stmt = stmt.order_by(ratio.desc().nulls_last(), OpportunityV1.opportunity_id)
        else:
            stmt = stmt.order_by(
                OpportunityV1.remote_updated_at.desc().nulls_last(),
                OpportunityV1.opportunity_id.desc(),
            )

        rows = (await self._s.execute(
            stmt.limit(limit).offset(offset)
        )).scalars().all()
        return list(rows), int(total)

    async def current_watermark(self):
        result = await self._s.execute(
            select(SyncStateV1.committed_watermark).limit(1)
        )
        return result.scalar_one_or_none()

    async def programme_stats(self) -> list[dict[str, Any]]:
        rows = (await self._s.execute(
            select(
                OpportunityV1.programme_kind,
                func.count().filter(
                    OpportunityV1.is_open.is_(True),
                    OpportunityV1.available_openings > 0,
                ).label("cnt"),
            ).group_by(OpportunityV1.programme_kind)
        )).all()
        return [{"code": r.programme_kind, "count": int(r.cnt or 0)} for r in rows]

    async def matching_form_options(self) -> dict[str, list[dict[str, Any]]]:
        c, r = OpportunityV1, OpportunityRequirementV1
        open_for_matching = (c.is_open.is_(True), c.available_openings > 0)
        countries = (await self._s.execute(
            select(c.country_code, func.max(c.country_name), func.count())
            .where(*open_for_matching, c.country_code.is_not(None))
            .group_by(c.country_code)
            .order_by(func.count().desc(), c.country_code)
        )).all()
        study_level_ids = select(r.constant_id).where(r.kind == "study_level", r.constant_id.is_not(None))
        requirements = (await self._s.execute(
            select(r.kind, r.constant_id, func.max(r.constant_name))
            .join(c, c.opportunity_id == r.opportunity_id)
            .where(*open_for_matching, r.kind.in_(("background", "skill")),
                   r.constant_id > 0, r.constant_name.is_not(None), r.constant_name != "",
                   or_(r.kind != "skill", r.constant_id.not_in(study_level_ids)))
            .group_by(r.kind, r.constant_id)
            .order_by(func.max(r.constant_name), r.constant_id)
        )).all()
        options = {
            "countries": [{"code": code, "label": name or code, "count": count} for code, name, count in countries],
            "backgrounds": [],
            "skills": [],
        }
        for kind, constant_id, name in requirements:
            options["backgrounds" if kind == "background" else "skills"].append({
                "code": str(constant_id), "label": name,
            })
        return options
