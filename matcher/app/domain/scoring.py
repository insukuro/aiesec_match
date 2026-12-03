from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional, Set

import yaml

from app.domain.features import NEUTRAL, chance_scores, compute_features
from app.domain.fit import explain_fit, fit_signals
from app.domain.models import Opportunity
from app.domain.profile import Profile
from app.schemas import MatchItem, ProgrammeGroup, Reason

REASONS = {
    "background": ("background_match", "Сфера стажировки совпадает с вашими интересами"),
    "skill": ("skill_match", "Требуемые навыки связаны с вашими интересами"),
    "language": ("language_preferred", "Вы знаете желательные языки"),
    "city": ("city_pref", "Город из ваших предпочтений"),
    "duration": ("duration_fit", "Длительность в вашем диапазоне"),
    "cost": ("cost_fit", "Укладывается в бюджет"),
    "chance": ("chance_high", "Оценка шанса выше, чем у большинства стажировок программы"),
    "freshness": ("fresh", "Вакансия открылась недавно"),
}


@lru_cache
def load_weights(strategy: str = "weighted_v1") -> dict:
    filename = "weights.v2.yaml" if strategy == "weighted_v2" else "weights.yaml"
    with open(Path(__file__).resolve().parent.parent / filename, encoding="utf-8") as f:
        return yaml.safe_load(f)


def label(score: float, excellent: float, good: float) -> str:
    return "excellent" if score >= excellent else "good" if score >= good else "fair"


def make_reasons(f: Dict[str, float], w: Dict[str, float]) -> List[Reason]:
    pos = sorted(((w[k] * v, k) for k, v in f.items() if w.get(k, 0) > 0 and v >= 0.7), reverse=True)
    out = [Reason(code=REASONS[k][0], polarity="positive", weight=round(c, 3), text=REASONS[k][1])
           for c, k in pos[:3]]
    if w.get("chance", 0) > 0 and f["chance"] < 0.3:
        out.append(Reason(code="chance_low", polarity="negative",
                          weight=round(w["chance"] * (1 - f["chance"]), 3),
                          text="Оценка шанса ниже, чем у большинства стажировок программы"))
    return out


def rank_programme(opps: List[Opportunity], p: Profile, kind: str, langs: Set[int],
                   limit: int, explain: bool, excellent: float, good: float,
                   today: Optional[date] = None, *,
                   reference_opps: Optional[List[Opportunity]] = None,
                   strategy: str = "weighted_v1") -> ProgrammeGroup:
    if not opps:
        return ProgrammeGroup(programme_kind=kind, total_candidates=0, items=[])
    today = today or date.today()
    w = load_weights(strategy)[kind]
    is_v2 = strategy == "weighted_v2"
    chance = {} if is_v2 else chance_scores(opps if reference_opps is None else reference_opps)

    scored = []
    for o in opps:
        f = (fit_signals(o, p, kind, langs, today) if is_v2
             else compute_features(o, p, langs, chance[o.opportunity_id], today))
        u = sum(w.get(k, 0) * (NEUTRAL if v is None else v) for k, v in f.items())
        scored.append((u, o, f))
    scored.sort(key=lambda t: (
        -t[0],
        -t[1].date_opened.toordinal() if is_v2 and t[1].date_opened else 0,
        t[1].opportunity_id,
    ))

    # схлопывание семей: от каждой семьи остаётся лучшая вакансия
    best, siblings = [], {}
    for u, o, f in scored:
        key = o.family_key or f"id:{o.opportunity_id}"
        if key in siblings:
            siblings[key] += 1
            continue
        siblings[key] = 0
        best.append((u, o, f, key))

    items = []
    for rank, (u, o, f, key) in enumerate(best[:limit], start=1):
        reasons = []
        if explain:
            reasons = explain_fit(o, p, kind, langs, f, w) if is_v2 else make_reasons(f, w)
        score = round(u, 4)
        items.append(MatchItem(
            opportunity_id=o.opportunity_id, rank=rank, score=score,
            label=label(score, excellent, good), family_key=o.family_key,
            siblings_count=siblings[key],
            reasons=reasons,
            breakdown={k: round(v, 4) for k, v in f.items() if v is not None},
        ))
    return ProgrammeGroup(programme_kind=kind, total_candidates=len(opps), items=items)
