from datetime import date, timedelta

import pytest

from app.domain.scoring import load_weights
from tests.factories import make_opp


def test_new_fit_uses_reported_skills_and_explains_comparisons(make_client):
    today = date.today()
    long = make_opp(1, backgrounds={10253: "required"}, skills={11186: "required"},
                    duration_weeks=52, earliest_start_date=today + timedelta(days=45))
    short = make_opp(2, backgrounds={10253: "required"}, skills={11186: "required", 10785: "required"},
                     study_levels={10785},
                     duration_weeks=8, earliest_start_date=today + timedelta(days=14),
                     cost_total=800, cost_currency="USD",
                     requirement_names={("background", 10253): "Marketing", ("skill", 11186): "SEO"})
    c = make_client([long, short])
    profile = {"programmes": ["talent"], "spheres": ["marketing"],
               "duration": {"min_weeks": 6, "max_weeks": 12}, "start_window": "asap",
               "background_ids": [10253], "financial": {"willing_to_pay": True, "max_budget_eur": 500}}
    response = c.post("/v1/match", json={"profile": profile}).json()
    assert response["strategy"] == "weighted_v2"
    best, worst = response["groups"][0]["items"]
    assert (best["opportunity_id"], worst["opportunity_id"]) == (2, 1)
    assert "skill" not in best["breakdown"]
    assert "cost" not in best["breakdown"]
    assert worst["breakdown"]["duration"] == 0
    assert worst["breakdown"]["start"] < best["breakdown"]["start"] == 1
    w = load_weights("weighted_v2")["talent"]
    assert best["score"] == pytest.approx(sum(best["breakdown"].get(k, 0.5) * v for k, v in w.items()))
    reported = c.post("/v1/match", json={"profile": {**profile, "skill_ids": [11186]}}).json()
    top = reported["groups"][0]["items"][0]
    reasons = {reason["code"]: reason for reason in top["reasons"]}
    assert top["score"] > best["score"]
    assert top["breakdown"]["skill"] == 1
    assert "SEO" in reasons["skill_matched"]["text"]
    assert "8 нед." in reasons["duration_comparison"]["text"]
    assert "800 USD" in reasons["cost_unknown"]["text"]
    assert reasons["cost_unknown"]["polarity"] == "neutral"
    assert {"chance_high", "chance_low", "fresh"}.isdisjoint(reasons)


def test_old_start_date_is_unknown_for_a_future_window(make_client):
    opp = make_opp(1, earliest_start_date=date.today() - timedelta(days=3))
    response = make_client([opp]).post("/v1/match", json={
        "profile": {"programmes": ["talent"], "start_window": "asap"},
    }).json()
    result = response["groups"][0]["items"][0]
    assert "start" not in result["breakdown"]
    assert any(reason["code"] == "start_unknown" for reason in result["reasons"])
    assert result["score"] == 0.5
