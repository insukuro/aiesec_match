from app.deps import get_catalog_reader
from app.main import app
from tests.factories import BrokenReader, make_opp

BODY = {"profile_id": "t",
        "profile": {"programmes": ["talent"], "english_level": "B2",
                    "spheres": ["marketing", "sales"]},
        "filters": {}}
def test_health(client):
    assert client.get("/health").status_code == 200

def test_dictionary(client):
    r = client.get("/dictionaries/skills")
    assert r.status_code == 200
    assert "id" in r.json()[0] and "name" in r.json()[0]

def test_dictionary_unknown(client):
    assert client.get("/dictionaries/foo").status_code == 422

def test_match_ok(client):
    r = client.post("/v1/match", json=BODY)
    assert r.status_code == 200
    assert r.json()["strategy"] == "weighted_v2"
    groups = r.json()["groups"]
    assert [g["programme_kind"] for g in groups] == ["talent"]
    first = groups[0]["items"][0]
    assert first["opportunity_id"] == 1        
    assert first["breakdown"]["interest"] > 0
    assert "skill" not in first["breakdown"]
    assert 0 <= first["score"] <= 1

def test_match_ignores_unknown_profile_fields(client):
    body = {**BODY, "profile": {**BODY["profile"], "something_new": 1}}
    assert client.post("/v1/match", json=body).status_code == 200


def test_profile_country_filters_and_explicit_country_takes_precedence(make_client):
    c = make_client([make_opp(1, country_code="TR"), make_opp(2, country_code="EG"), make_opp(3)])
    body = {**BODY, "profile": {**BODY["profile"], "desired_countries": [" tr "]}}
    profile_items = c.post("/v1/match", json=body).json()["groups"][0]["items"]
    override = {**body, "filters": {"country_codes": ["eg"]}}
    override_items = c.post("/v1/match", json=override).json()["groups"][0]["items"]
    assert [item["opportunity_id"] for item in profile_items] == [1]
    assert [item["opportunity_id"] for item in override_items] == [2]


def test_hiding_an_opportunity_does_not_change_scores_for_others(make_client):
    c = make_client([
        make_opp(1, applicants_count=30, accepted_count=20, openings=100, available_openings=80),
        make_opp(2, applicants_count=100, accepted_count=2, openings=10, available_openings=8),
    ])
    legacy = {**BODY, "strategy": "weighted_v1"}
    baseline = c.post("/v1/match", json=legacy).json()["groups"][0]["items"][0]
    filtered = {**legacy, "filters": {"exclude_opportunity_ids": [2]}}
    remaining = c.post("/v1/match", json=filtered).json()["groups"][0]["items"][0]
    assert remaining == baseline

def test_match_without_programmes_422(client):
    assert client.post("/v1/match", json={"profile": {}}).status_code == 422

def test_unknown_strategy_422(client):
    assert client.post("/v1/match", json={**BODY, "strategy": "magic"}).status_code == 422

def test_catalog_down_503(client):
    app.dependency_overrides[get_catalog_reader] = lambda: BrokenReader()
    assert client.post("/v1/match", json=BODY).status_code == 503
