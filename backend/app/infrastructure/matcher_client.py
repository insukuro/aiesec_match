from __future__ import annotations

import httpx
from typing import Literal
from pydantic import BaseModel, Field, TypeAdapter, ValidationError, model_validator

from ..config import get_settings
from ..errors import MatcherRejected, MatcherTimeout, MatcherUnavailable
from ..schemas import MatchLabel, ProgrammeKind, RequirementMatches

_INTEREST_SKILLS = TypeAdapter(dict[str, list[str]])
_REQUIREMENT_MATCHES = TypeAdapter(RequirementMatches)


class MatcherItem(BaseModel):
    opportunity_id: int
    rank: int = Field(ge=1)
    score: float = Field(ge=0, le=1)
    label: MatchLabel
    breakdown: dict[str, float] = Field(default_factory=dict)
    reasons: list[dict] = Field(default_factory=list)


class MatcherGroup(BaseModel):
    programme_kind: ProgrammeKind
    total_candidates: int = Field(ge=0)
    items: list[MatcherItem]

    @model_validator(mode="after")
    def check_items(self):
        if len({item.rank for item in self.items}) != len(self.items):
            raise ValueError("duplicate ranks")
        if len(self.items) > self.total_candidates:
            raise ValueError("more ranked items than candidates")
        return self


class MatcherResult(BaseModel):
    strategy: Literal["weighted_v1", "weighted_v2"]
    programme_prior: dict[ProgrammeKind, float]
    groups: list[MatcherGroup]

    @model_validator(mode="after")
    def check_groups(self):
        kinds = {group.programme_kind for group in self.groups}
        if len(kinds) != len(self.groups):
            raise ValueError("duplicate programme groups")
        if kinds != self.programme_prior.keys():
            raise ValueError("programme groups differ from programme prior")
        return self

    @classmethod
    def from_response(cls, response: object) -> MatcherResult:
        try:
            return cls.model_validate(response)
        except ValidationError as exc:
            raise MatcherUnavailable("invalid scoring result from matcher") from exc


class MatcherClient:
    def __init__(self) -> None:
        s = get_settings()
        self._client = httpx.AsyncClient(
            base_url=s.matcher_base_url, timeout=s.matcher_timeout_s,
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    async def interest_skills(self) -> dict[str, list[str]]:
        try:
            response = await self._client.get("/dictionaries/interest-skills", timeout=1.0)
            response.raise_for_status()
            return _INTEREST_SKILLS.validate_json(response.content)
        except (httpx.HTTPError, ValidationError):
            return {}

    async def requirement_matches(self, profile: dict) -> RequirementMatches:
        try:
            response = await self._client.post("/v1/requirement-matches", json=profile)
            response.raise_for_status()
            return _REQUIREMENT_MATCHES.validate_json(response.content)
        except httpx.TimeoutException as exc:
            raise MatcherTimeout() from exc
        except (httpx.HTTPError, ValidationError) as exc:
            raise MatcherUnavailable("could not compare profile requirements") from exc

    async def match(self, payload: dict) -> dict:
        try:
            r = await self._client.post("/v1/match", json=payload)
        except httpx.TimeoutException as e:
            raise MatcherTimeout() from e
        except httpx.HTTPError as e:
            raise MatcherUnavailable(str(e)) from e

        if r.status_code >= 500:
            raise MatcherUnavailable(f"matcher {r.status_code}: {r.text[:200]}")

        if r.status_code >= 400:
            try:
                detail = r.json()
            except ValueError:
                detail = r.text
            raise MatcherRejected(r.status_code, detail)

        try:
            return r.json()
        except ValueError as e:
            raise MatcherUnavailable("invalid json from matcher") from e
