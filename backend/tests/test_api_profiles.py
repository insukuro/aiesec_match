import pytest

from app.infrastructure.matcher_client import MatcherClient
from tests.conftest import VALID_PROFILE


@pytest.mark.asyncio
async def test_matching_form_uses_catalog_options(client, catalog_opps, monkeypatch):
    async def interest_skills(self):
        return {"10162": ["education", "teaching"]}

    monkeypatch.setattr(MatcherClient, "interest_skills", interest_skills)
    schema = (await client.get("/api/v1/meta/form-schema")).json()
    options = (await client.get("/api/v1/meta/form-options")).json()
    fields = {field["id"]: field for step in schema["steps"] for field in step["fields"]}
    assert fields["background_ids"]["options_source"] == "backgrounds"
    assert fields["skill_ids"]["options_source"] == "skills"
    assert fields["completed_study_levels"]["kind"] == "multi"
    assert fields["completed_study_levels"]["maps_to"] == "study.completed_levels"
    assert "motivation_text" not in fields
    assert any(country["code"] == "TR" and country["count"] > 0 for country in options["countries"])
    assert any(item["code"] == "10253" for item in options["backgrounds"])
    teaching = next(item for item in options["skills"] if item["code"] == "10162")
    assert teaching["related_interests"] == ["education", "teaching"]
    assert {"bachelor", "master", "postgraduate"} <= {item["code"] for item in options["completed_study_levels"]}


@pytest.mark.asyncio
async def test_get_me_profile_not_found(client, auth_headers):
    r = await client.get("/api/v1/profiles/me", headers=auth_headers)
    assert r.status_code == 404
    assert r.json()["type"] == "/problems/profile-not-found"


@pytest.mark.asyncio
async def test_requirement_matches_compare_the_current_saved_profile(client, auth_headers, monkeypatch):
    expected = {"talent": {"study_level": [10782, 10785], "language": [10018, 10043]}}

    async def requirement_matches(self, snapshot):
        assert snapshot["study"] == {"status": "graduate", "completed_levels": ["bachelor"]}
        assert snapshot["english_level"] == "B2"
        assert snapshot["other_languages"] == ["ru"]
        assert "birth_date" not in snapshot
        return expected

    monkeypatch.setattr(MatcherClient, "requirement_matches", requirement_matches)
    consent = await client.post("/api/v1/me/consents", headers=auth_headers,
                                json={"kind": "pd_processing", "version": "2.0"})
    assert consent.status_code == 204
    profile = {**VALID_PROFILE, "study": {"status": "graduate", "completed_levels": ["bachelor"]}}
    saved = await client.put("/api/v1/profiles/me", headers=auth_headers, json=profile)
    assert saved.status_code == 200

    path = "/api/v1/profiles/me/requirement-matches"
    assert (await client.get(path)).status_code == 401
    response = await client.get(path, headers=auth_headers)
    assert response.status_code == 200, response.text
    assert response.json() == expected


@pytest.mark.asyncio
async def test_put_profile_without_consent(client, bare_user):
    r = await client.put("/api/v1/profiles/me", json=VALID_PROFILE, headers=bare_user.headers)
    assert r.status_code == 409
    assert r.json()["type"] == "/problems/consent-required"


@pytest.mark.asyncio
async def test_put_profile_creates_v1(client, user_with_consent, monkeypatch):
    from app.application.auth_service import issue_token
    user, _ = user_with_consent
    tok, _ = issue_token(user.user_id, 3600)
    h = {"Authorization": f"Bearer {tok}"}

    r = await client.put("/api/v1/profiles/me", json=VALID_PROFILE, headers=h)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["profile_version"] == 1
    assert body["age_years"] is not None
    assert body["completeness"] > 0
    assert r.headers["ETag"] == '"1"'


@pytest.mark.asyncio
async def test_put_profile_increments_version(client, user_with_consent):
    from app.application.auth_service import issue_token
    user, _ = user_with_consent
    tok, _ = issue_token(user.user_id, 3600)
    h = {"Authorization": f"Bearer {tok}"}

    r1 = await client.put("/api/v1/profiles/me", json=VALID_PROFILE, headers=h)
    assert r1.status_code == 200
    r2 = await client.put("/api/v1/profiles/me", json=VALID_PROFILE, headers=h)
    assert r2.status_code == 200
    assert r2.json()["profile_version"] == 2
    assert r2.headers["ETag"] == '"2"'


@pytest.mark.asyncio
async def test_put_profile_if_match_conflict(client, user_with_consent):
    from app.application.auth_service import issue_token
    user, _ = user_with_consent
    tok, _ = issue_token(user.user_id, 3600)
    h = {"Authorization": f"Bearer {tok}"}

    await client.put("/api/v1/profiles/me", json=VALID_PROFILE, headers=h)  # v1
    h_conflict = {**h, "If-Match": '"99"'}
    r = await client.put("/api/v1/profiles/me", json=VALID_PROFILE, headers=h_conflict)
    assert r.status_code == 412
    assert r.json()["type"] == "/problems/version-conflict"


@pytest.mark.asyncio
async def test_put_profile_if_match_ok(client, user_with_consent):
    from app.application.auth_service import issue_token
    user, _ = user_with_consent
    tok, _ = issue_token(user.user_id, 3600)
    h = {"Authorization": f"Bearer {tok}"}

    await client.put("/api/v1/profiles/me", json=VALID_PROFILE, headers=h)  # v1
    h_ok = {**h, "If-Match": '"1"'}
    r = await client.put("/api/v1/profiles/me", json=VALID_PROFILE, headers=h_ok)
    assert r.status_code == 200
    assert r.json()["profile_version"] == 2


@pytest.mark.asyncio
async def test_put_profile_invalid_age(client, user_with_consent):
    from app.application.auth_service import issue_token
    user, _ = user_with_consent
    tok, _ = issue_token(user.user_id, 3600)
    h = {"Authorization": f"Bearer {tok}"}

    bad = {**VALID_PROFILE, "birth_date": "2020-01-01"}  # 6 лет
    r = await client.put("/api/v1/profiles/me", json=bad, headers=h)
    assert r.status_code == 422
    assert any("birth_date_too_young" in e["msg"] for e in r.json()["errors"])


@pytest.mark.asyncio
async def test_get_profile_returns_etag(client, user_with_profile):
    from app.application.auth_service import issue_token
    user, _ = user_with_profile
    tok, _ = issue_token(user.user_id, 3600)
    h = {"Authorization": f"Bearer {tok}"}

    r = await client.get("/api/v1/profiles/me", headers=h)
    assert r.status_code == 200
    assert r.headers["ETag"] == '"1"'
    assert r.json()["profile_version"] == 1


@pytest.mark.asyncio
async def test_list_versions_desc(client, user_with_profile):
    from app.application.auth_service import issue_token
    user, _ = user_with_profile
    tok, _ = issue_token(user.user_id, 3600)
    h = {"Authorization": f"Bearer {tok}"}

    r = await client.get("/api/v1/profiles/me/versions", headers=h)
    assert r.status_code == 200
    versions = [v["version"] for v in r.json()]
    assert versions == sorted(versions, reverse=True)
    assert 1 in versions


@pytest.mark.asyncio
async def test_get_version_snapshot(client, user_with_profile):
    from app.application.auth_service import issue_token
    user, _ = user_with_profile
    tok, _ = issue_token(user.user_id, 3600)
    h = {"Authorization": f"Bearer {tok}"}

    r = await client.get("/api/v1/profiles/me/versions/1", headers=h)
    assert r.status_code == 200
    assert r.json()["version"] == 1


@pytest.mark.asyncio
async def test_get_version_not_found(client, user_with_profile):
    from app.application.auth_service import issue_token
    user, _ = user_with_profile
    tok, _ = issue_token(user.user_id, 3600)
    h = {"Authorization": f"Bearer {tok}"}

    r = await client.get("/api/v1/profiles/me/versions/999", headers=h)
    assert r.status_code == 404

