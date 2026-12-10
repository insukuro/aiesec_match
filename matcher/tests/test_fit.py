from datetime import date, timedelta

import pytest

from app.domain.scoring import load_weights
from tests.factories import make_opp


def test_interest_and_reported_skill_use_separate_evidence(make_client):
    opp = make_opp(
        1, backgrounds={11289: "required"}, skills={10162: "required"},
        requirement_names={("background", 11289): "Languages", ("skill", 10162): "Language Teaching"},
    )
    client = make_client([opp])
    profile = {"programmes": ["talent"], "spheres": ["education"], "skill_ids": [11180]}

    def item_for(profile):
        response = client.post("/v1/match", json={"profile": profile})
        assert response.status_code == 200
        return response.json()["groups"][0]["items"][0]

    without_skill = item_for(profile)
    reasons = {reason["code"]: reason["text"] for reason in without_skill["reasons"]}
    assert "Languages" in reasons["interest_match"] and "Language Teaching" not in reasons["interest_match"]
    assert "Language Teaching" in reasons["skill_missing"]
    assert without_skill["breakdown"]["skill"] == 0

    with_skill = item_for({**profile, "skill_ids": [10162, 11180]})
    reasons = {reason["code"]: reason["text"] for reason in with_skill["reasons"]}
    assert "skill_missing" not in reasons
    assert "Language Teaching" in reasons["skill_matched"]
    assert with_skill["breakdown"]["skill"] == with_skill["breakdown"]["interest"] == 1


def test_explanation_lists_every_compared_skill(make_client):
    skills = {
        501: "Adaptability", 502: "Analysis", 503: "Communication", 504: "Collaboration", 505: "Planning",
        506: "Creativity", 507: "Negotiation", 508: "Writing", 509: "Research", 510: None,
    }
    opp = make_opp(
        1, skills=dict.fromkeys(skills, "required"),
        requirement_names={("skill", cid): name for cid, name in skills.items() if name},
    )
    client = make_client([opp])
    profile = {"programmes": ["talent"], "skill_ids": [501, 502, 503, 504, 505]}
    response = client.post("/v1/match", json={"profile": profile})
    assert response.status_code == 200
    item = response.json()["groups"][0]["items"][0]
    reasons = {reason["code"]: reason["text"] for reason in item["reasons"]}
    assert reasons["skill_matched"] == "Навыки — совпало 5 из 10. Adaptability, Analysis, Collaboration, Communication, Planning."
    assert reasons["skill_missing"] == "Навыки — в анкете не отмечено 5 из 10. Creativity, Negotiation, Research, Writing, пункт №510."
    assert item["breakdown"]["skill"] == 0.5


@pytest.mark.parametrize("backgrounds, skills", [
    ([], [11170]),
    ([], []),
    ([10253], [11170]),
])
def test_unlisted_requirements_are_shown_even_when_profile_fields_are_empty(make_client, backgrounds, skills):
    opp = make_opp(
        1, title="Media Coverage", backgrounds={10253: "required"},
        skills={11170: "required", 11178: "required"},
        requirement_names={
            ("background", 10253): "Marketing",
            ("skill", 11170): "Adaptability",
            ("skill", 11178): "Creativity",
        },
    )
    response = make_client([opp]).post("/v1/match", json={
        "profile": {
            "programmes": ["talent"], "spheres": ["marketing"],
            "background_ids": backgrounds, "skill_ids": skills,
        },
    })
    assert response.status_code == 200
    item = response.json()["groups"][0]["items"][0]
    reasons = {reason["code"]: reason for reason in item["reasons"]}
    assert "Marketing" in reasons["interest_match"]["text"]
    assert reasons["skill_missing"]["polarity"] == "negative"
    assert "Creativity" in reasons["skill_missing"]["text"]
    if not skills:
        assert "Adaptability" in reasons["skill_missing"]["text"]
        assert reasons["skill_missing"]["weight"] == 0
        assert "skill" not in item["breakdown"]
    if backgrounds:
        assert "Marketing" in reasons["education_matched"]["text"]
        assert "education_missing" not in reasons
    else:
        background_reason = reasons["education_missing"]
        assert background_reason["text"] == "Направления образования — в анкете не отмечено 1 из 1. Marketing."
        assert background_reason["polarity"] == "negative"
        assert background_reason["weight"] == 0
        assert "education" not in item["breakdown"]


@pytest.mark.parametrize("study, expected_ids", [
    ({"status": "postgraduate"}, {1, 2, 3}),
    ({"status": "postgraduate", "level": "bachelor"}, {1, 2, 3}),
    ({"status": "bachelor"}, {1, 2}),
    ({"level": "master"}, {1, 2, 3}),
    ({"status": "graduate", "completed_levels": ["bachelor", "associate"]}, {1, 2, 4}),
])
def test_study_level_matches_prerequisites_and_declared_degrees(make_client, study, expected_ids):
    opps = [make_opp(i, study_levels={level}, requirement_names={("study_level", level): name})
            for i, (level, name) in enumerate(
                [(10782, "High School"), (10785, "Bachelor"), (10787, "Masters"), (10783, "Associate Degree")], 1,
            )]
    response = make_client(opps).post("/v1/match", json={
        "profile": {"programmes": ["talent"], "study": study},
    })
    assert response.status_code == 200
    items = response.json()["groups"][0]["items"]
    assert {item["opportunity_id"] for item in items} == expected_ids
    bachelor = next(item for item in items if item["opportunity_id"] == 2)
    assert any(reason["code"] == "study_level_matched" and "Bachelor" in reason["text"]
               for reason in bachelor["reasons"])


def test_english_reports_the_actual_level_when_it_covers_the_programme_threshold(make_client):
    opp = make_opp(1, languages={10018: "required"}, requirement_names={("language", 10018): "English"})
    response = make_client([opp]).post("/v1/match", json={
        "profile": {"programmes": ["talent"], "english_level": "C2"},
    })
    assert response.status_code == 200
    item = response.json()["groups"][0]["items"][0]
    assert item["breakdown"]["language"] == 1
    assert any(reason["code"] == "language_matched" and "C2" in reason["text"] for reason in item["reasons"])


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
