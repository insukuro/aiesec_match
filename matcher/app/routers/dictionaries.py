from __future__ import annotations

from collections import defaultdict
from typing import Literal

from app.deps import load_dictionaries
from app.domain.profile import load_taxonomy
from app.schemas import Dictionary
from fastapi import APIRouter

router = APIRouter()

NAMES = ("backgrounds", "languages", "skills")


@router.get("/dictionaries", response_model=list[str], tags=["service"])
def dictionary_names() -> list[str]:
    """Какие справочники можно запросить (BUG-M-04: раньше ручка отвечала 500)."""
    return list(NAMES)


@router.get("/dictionaries/interest-skills", tags=["service"])
def interest_skills() -> dict[int, list[str]]:
    interests_by_skill = defaultdict(list)
    for code, mapping in load_taxonomy()["spheres"].items():
        if not code.endswith("*"):
            for skill_id in mapping.get("skills", []):
                interests_by_skill[skill_id].append(code)
    return dict(interests_by_skill)


@router.get("/dictionaries/{name}", response_model=list[Dictionary], tags=["service"])
def get_dictionary_name(name:Literal["skills","languages","backgrounds"]):
    return load_dictionaries()[name]
