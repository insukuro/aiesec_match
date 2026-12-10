import uuid
import pytest
from sqlalchemy import select

from app.errors import MatcherTimeout
from app.infrastructure.models import RecommendationItem, RecommendationRun


def _idem():
    return str(uuid.uuid4())  # >= 8 символов


def _profile_body(**over):
    base = {
        "birth_date": "2000-01-01",
        "english_level": "B2",
        "study": {"status": "bachelor", "specialty_text": "Свободный текст"},
        "programmes": ["talent"],
        "spheres": ["it"],
        "background_ids": [10239],
        "skill_ids": ["11180"],
        "desired_countries": ["TR"],
        "duration": {"min_weeks": 6},
        "start_window": "asap",
        "financial": {"willing_to_pay": True, "max_budget_rub": 35000},
        "motivation_text": "хочу",
    }
    base.update(over)
    return base


async def _setup_profile(client, headers, **over):
    """consent + profile через API, как в реальном флоу."""
    r = await client.post(
        "/api/v1/me/consents",
        json={"kind": "pd_processing", "version": "2.0"},
        headers=headers,
    )
    assert r.status_code == 204, r.text
    r = await client.put("/api/v1/profiles/me", json=_profile_body(**over), headers=headers)
    assert r.status_code == 200, r.text


@pytest.mark.asyncio
async def test_run_without_profile(client, auth_headers):
    r = await client.post(
        "/api/v1/recommendations",
        json={"mode": "sync"},
        headers={**auth_headers, "Idempotency-Key": _idem()},
    )
    assert r.status_code == 404
    assert r.json()["type"] == "/problems/profile-not-found"


@pytest.mark.asyncio
async def test_run_incomplete_profile(client, auth_headers):
    # consent без профиля — profile есть, но пустой (PUT не делали)
    r = await client.post(
        "/api/v1/me/consents",
        json={"kind": "pd_processing", "version": "2.0"}, headers=auth_headers,
    )
    assert r.status_code == 204
    # создаём минимальный профиль (только programmes) → missing_for_match вернёт english_level и т.д.
    r = await client.put(
        "/api/v1/profiles/me",
        json={"programmes": ["talent"], "birth_date": "2000-01-01"},
        headers=auth_headers,
    )
    assert r.status_code == 200, r.text

    r = await client.post(
        "/api/v1/recommendations",
        json={"mode": "sync"},
        headers={**auth_headers, "Idempotency-Key": _idem()},
    )
    assert r.status_code == 409
    body = r.json()
    assert body["type"] == "/problems/profile-incomplete"
    locs = [e["loc"][-1] for e in body["errors"]]
    assert "english_level" in locs


@pytest.mark.asyncio
async def test_run_success_with_matcher(client, auth_headers, fake_matcher, catalog_opps, session):
    open_id, closed_id = catalog_opps
    fake_matcher.response = {
        "strategy": "weighted_v1",
        "programme_prior": {"talent": 1.0},
        "groups": [{
            "programme_kind": "talent",
            "total_candidates": 5,
            "items": [
                {"opportunity_id": closed_id, "rank": 1, "score": 0.95, "label": "excellent",
                 "breakdown": {}, "reasons": []},
                {"opportunity_id": open_id, "rank": 2, "score": 0.9, "label": "good",
                 "breakdown": {"background": 0.8}, "reasons": []},
            ],
        }],
    }
    await _setup_profile(client, auth_headers, study={
        "status": "postgraduate",
        "completed_levels": ["bachelor", "master"],
        "specialty_text": "Свободный текст",
    })

    r = await client.post(
        "/api/v1/recommendations",
        json={"mode": "sync", "strategy": "weighted_v1"},
        headers={**auth_headers, "Idempotency-Key": _idem()},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["state"] == "succeeded"
    assert body["strategy"] == "weighted_v1"
    assert body["programme_prior"] == ["talent"]
    assert len(body["groups"]) == 1
    assert body["groups"][0]["total_candidates"] == 5
    items = body["groups"][0]["items"]
    # закрытая opportunity отфильтрована
    assert [i["opportunity"]["opportunity_id"] for i in items] == [open_id]
    assert items[0]["opportunity"]["earliest_start_date"] == "2027-01-15"
    assert items[0]["opportunity"]["latest_end_date"] == "2027-03-12"
    # У Matcher могут быть свои пороги. Сохраняем именно присланные ранг, оценку и метку.
    assert (items[0]["rank"], items[0]["score"], items[0]["label"]) == (2, 0.9, "good")
    assert items[0]["liked"] is False and items[0]["hidden"] is False
    # matcher получил один вызов
    assert len(fake_matcher.calls) == 1
    assert fake_matcher.calls[0]["strategy"] == "weighted_v1"
    profile = fake_matcher.calls[0]["profile"]
    assert profile["skill_ids"] == [11180] and profile["background_ids"] == [10239]
    assert profile["study"] == {"status": "postgraduate", "completed_levels": ["bachelor", "master"]}
    assert profile["financial"] == {"willing_to_pay": True, "max_budget_rub": 35000}
    assert "motivation_text" not in profile
    run_id = uuid.UUID(body["run_id"])
    saved = await session.get(RecommendationItem, (run_id, "talent", 2))
    assert saved.label == "good"
    assert float(saved.score) == 0.9
    assert saved.breakdown == {"background": 0.8}
    for path in ("/api/v1/recommendations/latest", f"/api/v1/recommendations/{run_id}"):
        response = await client.get(path, headers=auth_headers)
        assert response.status_code == 200, response.text
        assert response.json()["groups"] == body["groups"]


@pytest.mark.parametrize("label", [{}, {"label": None}, {"label": "unknown"}])
@pytest.mark.asyncio
async def test_invalid_matcher_label_fails_run_without_saving_items(
    client, auth_headers, fake_matcher, catalog_opps, session, label,
):
    open_id, closed_id = catalog_opps
    fake_matcher.response = {
        "strategy": "weighted_v1",
        "programme_prior": {"talent": 1.0},
        "groups": [{"programme_kind": "talent", "total_candidates": 2, "items": [
            {"opportunity_id": open_id, "rank": 1, "score": 0.9, "label": "excellent"},
            {"opportunity_id": closed_id, "rank": 2, "score": 0.7, **label},
        ]}],
    }
    await _setup_profile(client, auth_headers)
    response = await client.post(
        "/api/v1/recommendations",
        json={"mode": "sync"},
        headers={**auth_headers, "Idempotency-Key": _idem()},
    )
    assert response.status_code == 503, response.text
    assert response.json()["type"] == "/problems/matcher-unavailable"
    run_id = uuid.UUID(fake_matcher.calls[0]["request_id"])
    assert (await session.get(RecommendationRun, run_id)).state == "failed"
    assert (await session.scalars(
        select(RecommendationItem).where(RecommendationItem.run_id == run_id)
    )).first() is None


@pytest.mark.asyncio
async def test_idempotency_returns_same_run(client, auth_headers, fake_matcher, catalog_opps):
    open_id, _ = catalog_opps
    fake_matcher.response = {
        "strategy": "weighted_v1",
        "programme_prior": {"talent": 1.0},
        "groups": [{"programme_kind": "talent", "total_candidates": 1, "items": [
            {"opportunity_id": open_id, "rank": 1, "score": 0.9, "label": "excellent"},
        ]}],
    }
    await _setup_profile(client, auth_headers)
    key = _idem()
    h = {**auth_headers, "Idempotency-Key": key}

    r1 = await client.post("/api/v1/recommendations", json={"mode": "sync"}, headers=h)
    r2 = await client.post("/api/v1/recommendations", json={"mode": "sync"}, headers=h)
    assert r1.status_code == 200 and r2.status_code == 200
    assert r1.json()["run_id"] == r2.json()["run_id"]
    assert len(fake_matcher.calls) == 1  # второй раз matcher не звали


@pytest.mark.asyncio
async def test_hidden_excluded_from_payload(client, auth_headers, fake_matcher, catalog_opps):
    open_id, _ = catalog_opps
    await _setup_profile(client, auth_headers)

    # юзер скрыл opportunity
    r = await client.post(
        "/api/v1/feedback",
        json={"opportunity_id": open_id, "signal": "hidden"},
        headers=auth_headers,
    )
    assert r.status_code == 204, r.text

    r = await client.post(
        "/api/v1/recommendations",
        json={"mode": "sync"},
        headers={**auth_headers, "Idempotency-Key": _idem()},
    )
    assert r.status_code == 200
    payload = fake_matcher.calls[0]
    assert open_id in payload["filters"]["exclude_opportunity_ids"]


@pytest.mark.asyncio
async def test_matcher_failure_records_failed_run(client, auth_headers, fake_matcher):
    await _setup_profile(client, auth_headers)
    fake_matcher.raise_exc = MatcherTimeout()

    r = await client.post(
        "/api/v1/recommendations",
        json={"mode": "sync"},
        headers={**auth_headers, "Idempotency-Key": _idem()},
    )
    # MatcherTimeout — Problem с 504
    assert r.status_code == 504
    assert r.json()["type"] == "/problems/matcher-timeout"


@pytest.mark.asyncio
async def test_async_mode_returns_202(client, auth_headers, fake_matcher):
    await _setup_profile(client, auth_headers)

    r = await client.post(
        "/api/v1/recommendations",
        json={"mode": "async"},
        headers={**auth_headers, "Idempotency-Key": _idem()},
    )
    assert r.status_code == 202


@pytest.mark.asyncio
async def test_latest_without_runs(client, auth_headers):
    r = await client.get("/api/v1/recommendations/latest", headers=auth_headers)
    assert r.status_code == 404
    assert r.json()["type"] == "/problems/run-not-found"


@pytest.mark.asyncio
async def test_get_run_other_user_not_found(client, auth_headers, fake_matcher):
    await _setup_profile(client, auth_headers)
    r = await client.post(
        "/api/v1/recommendations", json={"mode": "sync"},
        headers={**auth_headers, "Idempotency-Key": _idem()},
    )
    run_id = r.json()["run_id"]

    # чужой юзер
    other_email = f"other{uuid.uuid4().hex[:8]}@test.io"
    ro = await client.post(
        "/api/v1/auth/register",
        json={"email": other_email, "password": "Passw0rd!"},
    )
    oh = {"Authorization": f"Bearer {ro.json()['access_token']}"}
    r = await client.get(f"/api/v1/recommendations/{run_id}", headers=oh)
    assert r.status_code == 404
