"""Приведение ответа AIESEC к колонкам БД."""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from statistics import median_low
from typing import Any

_MISSING = object()

SCALARS = {
    "title": "title",
    "status": "status",
    "current_status": "current_status",
    "location": "location",
    "openings": "openings",
    "available_openings": "available_openings",
    "applicants_count": "applicants_count",
    "accepted_count": "accepted_count",
    "duration": "duration",
    "experience_type": "experience_type",
    "remote_updated_at": "updated_at",
    "date_opened": "date_opened",
    "applications_close_date": "applications_close_date",
    "earliest_start_date": "earliest_start_date",
    "latest_end_date": "latest_end_date",
    "skills": "skills",
    "backgrounds": "backgrounds",
    "languages": "languages",
    "study_levels": "study_levels",
    "nationalities": "nationalities",
    "skills_developments": "skills_developments",
}

NESTED = {
    "programme_id": [("programme", "id")],
    "programme_name": [("programme", "short_name_display"), ("programme", "short_name"), ("programme", "name")],
    "home_mc_id": [("home_mc", "id")],
    "home_mc_name": [("home_mc", "name"), ("home_mc", "full_name")],
    "home_lc_id": [("home_lc", "id")],
    "home_lc_name": [("home_lc", "name"), ("home_lc", "full_name")],
    "host_lc_id": [("host_lc", "id")],
    "host_lc_name": [("host_lc", "name"), ("host_lc", "full_name")],
    "organisation_id": [("organisation", "id")],
    "organisation_name": [("organisation", "name")],
}

INT_COLS = {"programme_id", "home_mc_id", "home_lc_id", "host_lc_id", "organisation_id",
            "openings", "available_openings", "applicants_count", "accepted_count", "duration"}
DATE_COLS = {"date_opened", "applications_close_date", "earliest_start_date", "latest_end_date"}
DATETIME_COLS = {"remote_updated_at"}


def to_int(v: Any) -> int | None:
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def to_date(v: Any) -> date | None:
    if not v:
        return None
    try:
        return date.fromisoformat(str(v)[:10])
    except ValueError:
        return None


def to_datetime(v: Any) -> datetime | None:
    """ISO-8601 из AIESEC (обычно с 'Z') -> naive UTC datetime."""
    if not v:
        return None
    try:
        s = str(v).replace("Z", "+00:00")
        return datetime.fromisoformat(s).replace(tzinfo=None)
    except ValueError:
        return None


def _dig(raw: dict, path: tuple[str, ...]) -> Any:
    cur: Any = raw
    for i, k in enumerate(path):
        if not isinstance(cur, dict) or k not in cur:
            return None if (i > 0 and cur is None) else _MISSING
        cur = cur[k]
    return cur


def _apply_slot_schedule(raw: dict, out: dict) -> None:
    slots = raw.get("available_slots")
    if not isinstance(slots, list):
        # Пустые поля без списка слотов не подтверждают, что расписание исчезло.
        for column in ("earliest_start_date", "latest_end_date", "duration"):
            if out.get(column) is None:
                out.pop(column, None)
        return

    live_dates = [
        (to_date(slot.get("start_date")), to_date(slot.get("end_date")))
        for slot in slots if isinstance(slot, dict) and slot.get("status") == "live"
    ]
    starts = [start for start, _ in live_dates if start is not None]
    ends = [end for _, end in live_dates if end is not None]
    out["earliest_start_date"] = out.get("earliest_start_date") or min(starts, default=None)
    out["latest_end_date"] = out.get("latest_end_date") or max(ends, default=None)
    if (out.get("duration") or 0) <= 0:
        days = [(end - start).days for start, end in live_dates if start and end and end > start]
        # Один типичный срок из фактических слотов, округлённый до целых недель.
        out["duration"] = max(1, round(median_low(days) / 7)) if days else None


def _apply_fee(raw: dict, out: dict) -> None:
    fee = raw.get("opportunity_cost", _MISSING)
    if fee is None:
        out.update(cost_source_total=None, cost_source_currency=None)
        return
    if not isinstance(fee, dict) or str(fee.get("country", "")).strip().casefold() != "russia":
        return
    try:
        amount = Decimal(str(fee.get("total")))
    except InvalidOperation:
        return
    if not amount.is_finite() or amount < 0:
        return
    currency = str(fee.get("currency") or "").strip().upper()
    currency_code = currency if len(currency) == 3 and currency.isascii() and currency.isalpha() else None
    out.update(cost_source_total=amount, cost_source_currency=currency_code)


def normalize(raw: dict, full: bool = True) -> dict:
    out: dict[str, Any] = {"opportunity_id": int(raw["id"])}
    for col, key in SCALARS.items():
        if key in raw:
            out[col] = raw[key]
    for col, paths in NESTED.items():
        vals = [_dig(raw, p) for p in paths]
        present = [v for v in vals if v is not _MISSING]
        if present:
            out[col] = next((v for v in present if v not in (None, "")), None)
    for col in INT_COLS & out.keys():
        out[col] = to_int(out[col])
    for col in DATE_COLS & out.keys():
        out[col] = to_date(out[col])
    _apply_slot_schedule(raw, out)
    for col in DATETIME_COLS & out.keys():
        out[col] = to_datetime(out[col])
    _apply_fee(raw, out)
    if full:
        out["raw"] = raw
    return out
