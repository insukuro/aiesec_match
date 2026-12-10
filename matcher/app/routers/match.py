import logging
import time
from datetime import date
from typing import Dict, get_args

from fastapi import APIRouter, Depends, HTTPException

from app.config import Settings, get_settings
from app.deps import get_catalog_reader
from app.domain.filters import hard_filter, is_open_for_applications
from app.domain.profile import build_profile
from app.domain.scoring import rank_programme
from app.schemas import MatchRequest, MatchResponse, ProfileSnapshot, ProgrammeKind

log = logging.getLogger("matcher")
router = APIRouter(prefix="/v1", tags=["match"])
DEFAULT_STRATEGY = "weighted_v2"
STRATEGIES = {"weighted_v1", DEFAULT_STRATEGY}
DEFAULT_MIN_ENGLISH = "B1"


@router.post("/requirement-matches")
def requirement_matches(
    profile: ProfileSnapshot, s: Settings = Depends(get_settings),
) -> dict[ProgrammeKind, dict[str, list[int]]]:
    p = build_profile(profile)
    common = {
        "study_level": sorted(p.study_level_ids),
        "background": sorted(p.reported_background_ids),
        "skill": sorted(p.reported_skill_ids),
        "nationality": [p.nationality_id] if p.nationality_id is not None else [],
    }
    return {
        kind: {**common, "language": sorted(p.languages_for(s.min_english.get(kind, DEFAULT_MIN_ENGLISH)))}
        for kind in get_args(ProgrammeKind)
    }


def route_programmes(req: MatchRequest) -> Dict[str, float]:
    """Роутер v0 из ТЗ 2.2: какие программы искать и с каким приором."""
    explicit = req.filters.programme_kinds or req.profile.programmes
    if explicit:
        return {k: 1.0 for k in dict.fromkeys(explicit)}       # без дублей, порядок сохранён
    kinds = []
    spheres = req.profile.spheres
    if any(s.startswith("teaching_") for s in spheres):
        kinds.append("teacher")
    if any(not s.startswith("teaching_") for s in spheres):
        kinds.append("talent")
    if req.profile.activities:
        kinds.append("volunteer")
    return {k: round(1 / len(kinds), 3) for k in kinds}


@router.post("/match", response_model=MatchResponse)
def match(req: MatchRequest,
          reader=Depends(get_catalog_reader),
          s: Settings = Depends(get_settings)):
    started = time.perf_counter()

    strategy = req.strategy or DEFAULT_STRATEGY
    if strategy not in STRATEGIES:
        raise HTTPException(422, detail={"type": "unknown-strategy"})
    prior = route_programmes(req)
    if not prior:
        raise HTTPException(422, detail={"type": "profile-incomplete", "missing": ["programmes"]})

    p = build_profile(req.profile)
    if p.max_budget_eur is not None and p.max_budget_rub is None:
        try:
            p.rub_per_eur = reader.rub_per_eur()
        except Exception:
            log.exception("EUR rate unavailable; legacy budget can only be compared with EUR fees")
    today = date.today()
    groups = []
    for kind in prior:
        min_en = s.min_english.get(kind, DEFAULT_MIN_ENGLISH)
        try:
            opps = reader.list_open(kind)
        except Exception as e:                       # БД недоступна
            log.exception("catalog read failed kind=%s", kind)
            raise HTTPException(503, detail={"type": "catalog-unavailable"}) from e
        cands = hard_filter(opps, p, req.filters, min_en, today,
                            require_known_currency=strategy == "weighted_v2")
        reference_opps = [o for o in opps if is_open_for_applications(o, today)] if strategy == "weighted_v1" else None
        groups.append(rank_programme(cands, p, kind, p.languages_for(min_en),
                                     req.limit_per_programme, req.explain,
                                     s.label_excellent, s.label_good, today,
                                     reference_opps=reference_opps, strategy=strategy))

    took = int((time.perf_counter() - started) * 1000)
    log.info("match profile_id=%s kinds=%s took_ms=%s", req.profile_id, list(prior), took)
    return MatchResponse(request_id=req.request_id, profile_id=req.profile_id, strategy=strategy,
                         programme_prior=prior, took_ms=took, groups=groups)
