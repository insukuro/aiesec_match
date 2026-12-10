from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_UP
from functools import lru_cache
from pathlib import Path
from typing import List, Optional, Set

import yaml

from app.schemas import ProfileSnapshot, Study

CEFR = ["A1", "A2", "B1", "B2", "C1", "C2"]
ENGLISH_ID = 10018
START_WINDOWS = {"asap": 30, "within_3_months": 90, "within_6_months": 180}


@lru_cache
def load_taxonomy() -> dict:
    with open(Path(__file__).parent / "taxonomy.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


@dataclass
class Profile:
    programmes: List[str]
    background_ids: Set[int]
    skill_ids: Set[int]
    language_ids: Set[int]            # все языки, кроме английского
    english_level: Optional[str]
    study_level_ids: Set[int]
    nationality_id: Optional[int]
    min_weeks: Optional[int]
    max_weeks: Optional[int]
    max_budget_eur: Optional[float]
    willing_to_pay: Optional[bool]
    preferred_lc_ids: Set[int]
    desired_countries: Set[str] = field(default_factory=set)
    reported_background_ids: Set[int] = field(default_factory=set)
    reported_skill_ids: Set[int] = field(default_factory=set)
    sphere_interests: Set[int] = field(default_factory=set)
    activity_interests: Set[int] = field(default_factory=set)
    start_within_days: Optional[int] = None
    max_budget_rub: Optional[float] = None
    rub_per_eur: Optional[Decimal] = None

    @property
    def has_budget(self) -> bool:
        return self.max_budget_rub is not None or self.max_budget_eur is not None

    def budget_for(self, currency: str | None) -> float | None:
        if currency == "RUB":
            if self.max_budget_rub is not None:
                return self.max_budget_rub
            if self.max_budget_eur is not None and self.rub_per_eur is not None:
                budget = Decimal(str(self.max_budget_eur)) * self.rub_per_eur
                return float(budget.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
        if currency == "EUR" and self.max_budget_rub is None:
            return self.max_budget_eur
        return None

    def languages_for(self, min_english: str) -> Set[int]:
        """Английский засчитываем, только если уровень не ниже порога программы."""
        ids = set(self.language_ids)
        if self.english_level and CEFR.index(self.english_level) >= CEFR.index(min_english):
            ids.add(ENGLISH_ID)
        return ids


def _sphere(name: str, tax: dict) -> dict:
    spheres = tax["spheres"]
    if name in spheres:
        return spheres[name]
    for key, val in spheres.items():          # teaching_* ловит teaching_kids и т.п.
        if key.endswith("*") and name.startswith(key[:-1]):
            return val
    return {}


def _interest_backgrounds(names: list[str], tax: dict) -> set[int]:
    return {cid for name in names for cid in _sphere(name, tax).get("backgrounds", [])}


def _study_level_ids(study: Study | None, tax: dict) -> set[int]:
    if study is None:
        return set()
    pending = list(study.completed_levels or [])
    # Старые клиенты могли передавать study.level вместо study.status.
    pending.extend(level for level in (study.status, study.level) if level)
    levels: set[str] = set()
    while pending:
        level = pending.pop()
        if level not in levels:
            levels.add(level)
            pending.extend(tax["study_level_prerequisites"].get(level, []))
    return {cid for level, cid in tax["study_levels"].items() if level in levels}


def build_profile(s: ProfileSnapshot) -> Profile:
    tax = load_taxonomy()
    study, dur, fin = s.study, s.duration, s.financial
    names = list(s.spheres) + list(s.activities) + ([study.field] if study and study.field else [])

    bg, sk = set(), set()
    for name in names:
        m = _sphere(name, tax)
        bg.update(m.get("backgrounds", []))
        sk.update(m.get("skills", []))

    # коды языков и стран сравниваем без учёта регистра (BUG-M-07)
    langs = {c.lower() for c in s.other_languages}
    nationality = s.nationality.upper() if s.nationality else None
    return Profile(
        programmes=list(s.programmes),
        background_ids=bg,
        skill_ids=sk,
        language_ids={tax["languages"][c] for c in langs if c in tax["languages"]},
        english_level=s.english_level,
        study_level_ids=_study_level_ids(study, tax),
        nationality_id=tax["nationalities"].get(nationality) if nationality else None,
        min_weeks=dur.min_weeks if dur else None,
        max_weeks=dur.max_weeks if dur else None,
        max_budget_eur=fin.max_budget_eur if fin else None,
        max_budget_rub=fin.max_budget_rub if fin else None,
        willing_to_pay=fin.willing_to_pay if fin else None,
        preferred_lc_ids=set(s.preferred_lc_ids),
        desired_countries={code.strip().upper() for code in s.desired_countries if code.strip()},
        reported_background_ids=set(s.background_ids),
        reported_skill_ids=set(s.skill_ids),
        sphere_interests=_interest_backgrounds(s.spheres, tax),
        activity_interests=_interest_backgrounds(s.activities, tax),
        start_within_days=START_WINDOWS.get(s.start_window) if s.start_window else None,
    )
