"""Воспроизводимые примеры к ТЗ 1.1. Запускать интерпретатором среды Matcher."""
from __future__ import annotations

import json
import sys
from datetime import date, timedelta
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "matcher"))
from app.config import Settings
from app.domain.filters import hard_filter
from app.domain.models import Opportunity
from app.domain.profile import build_profile
from app.domain.scoring import load_weights, rank_programme
from app.routers.match import match
from app.schemas import MatchFilters, MatchRequest, ProfileSnapshot

def domain_module(name):
    spec = spec_from_file_location(name, ROOT / "backend" / "app" / "domain" / (name + ".py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

age = domain_module("age")
completeness = domain_module("completeness")
DAY = date(2026, 12, 13)
observations = []

def record(case, target, actual):
    observations.append(dict(case=case, expected=target, actual=actual, passed=(target == actual)))

def vacancy(number=1, **fields):
    return Opportunity(number, "talent", **fields)

def group(items, fields=None):
    class Reader:
        def list_open(self, kind):
            return [x for x in items if x.programme_kind == kind]
    request = MatchRequest(profile=ProfileSnapshot(programmes=["talent"], **(fields or {})))
    return match(request, reader=Reader(), s=Settings(_env_file=None))

def main():
    for years in (17, 18, 30, 31, 32):
        birth = DAY.replace(year=DAY.year-years)
        try:
            age.validate_birth_date(birth, today=DAY)
            accepted = True
        except ValueError:
            accepted = False
        record("AGE-" + str(years), 18 <= years <= 30, accepted)

    minimal = dict(birth_date="2000-01-01", english_level="B1",
                   programmes=["talent"], study={"status":"bachelor"})
    record("FORM-01", [[], 0.364], [completeness.missing_for_match(minimal),
                                    completeness.completeness(minimal)])
    profile = ProfileSnapshot(**minimal, spheres=["marketing"], skill_ids=[501],
                              background_ids=[10253], duration={"min_weeks":6,"max_weeks":12},
                              start_window="asap", financial={"max_budget_rub":10000})
    p = build_profile(profile)
    def admit(rows):
        return [v.opportunity_id for v in hard_filter(rows, p, MatchFilters(), "B1", DAY,
                                                       require_known_currency=True)]
    record("OPEN-01", [1, 2], admit([
        vacancy(1, applications_close_date=DAY), vacancy(2, applications_close_date=None),
        vacancy(3, applications_close_date=DAY-timedelta(days=1)),
        vacancy(4, available_openings=0), vacancy(5, is_open=False)]))
    record("COST-01", [1, 3], admit([
        vacancy(1, cost_total=10000, cost_currency="RUB"),
        vacancy(2, cost_total=10001, cost_currency="RUB"),
        vacancy(3, cost_total=10001, cost_currency=None)]))
    check = group([vacancy()])
    record("DEF-01", ["weighted_v2", 0.5, {}], [check.strategy, check.groups[0].items[0].score,
                                                  check.groups[0].items[0].breakdown])
    record("SUM-01", [1.0,1.0,1.0], [round(sum(load_weights("weighted_v2")[name].values()),10)
                                      for name in ("talent","teacher","volunteer")])
    sample = vacancy(1, backgrounds={10253:"required"}, languages={10018:"required"},
                     skills={501:"required",502:"required"}, duration_weeks=16,
                     earliest_start_date=DAY+timedelta(days=45),cost_total=9900,cost_currency="RUB")
    def rank(rows, limit=10):
        return rank_programme(rows,p,"talent",p.languages_for("B1"),limit,True,0.75,0.55,
                              today=DAY,strategy="weighted_v2")
    first = rank([sample]).items[0] if admit([sample]) else None
    record("SCORE-01", [1,1,0.5,1,0.5,0.5,1,0.75], [
        first.breakdown.get(k) for k in ("interest","education","skill","language","duration","start","cost")
    ]+[first.score] if first else None)
    record("WHY-01", ["skill_matched","skill_missing"], sorted(
        r.code for r in first.reasons if r.code.startswith("skill_")) if first else [])
    example = [vacancy(8, family_key="a",date_opened=DAY-timedelta(days=1)),
               vacancy(7, family_key="a",date_opened=DAY),vacancy(2, family_key="b",date_opened=DAY)]
    for i, data in enumerate((example, list(reversed(example))),1):
        ranked = rank(data)
        record("TIE-0"+str(i), [3,[[2,1,0],[7,2,1]]],
               [ranked.total_candidates,[[v.opportunity_id,v.rank,v.siblings_count] for v in ranked.items]])
    record("LIMIT-01", [2], [v.opportunity_id for v in rank(example,1).items])
    record("EMPTY-01", [0,[]], [rank([]).total_candidates, rank([]).items])
    record("SKILL-01", [1], admit([vacancy(skills={999:"required"})]))
    print(json.dumps(dict(reference_date=DAY.isoformat(), cases=observations,
                          passed=sum(x["passed"] for x in observations),total=len(observations)),
                     indent=2,ensure_ascii=False))
    return int(any(not row["passed"] for row in observations))

if __name__ == "__main__":
    sys.exit(main())
