from __future__ import annotations

import json
import logging
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Dict, List, Optional
import threading
import time
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from app.domain.models import Opportunity

log = logging.getLogger("matcher.catalog")

KIND_TO_FIELD = {"background": "backgrounds", "skill": "skills", "language": "languages"}


def _d(v) -> Optional[date]:
    if v is None or isinstance(v, date):
        return v
    return date.fromisoformat(str(v)[:10])


def build_opportunity(row: dict, reqs: List[dict]) -> Opportunity:
    """Строка вью opportunity_v1 + её строки из opportunity_requirement_v1 -> Opportunity."""
    opp = Opportunity(
        opportunity_id=int(row["opportunity_id"]),
        programme_kind=row["programme_kind"],
        title=row.get("title") or "",
        family_key=row.get("family_key"),
        country_code=row.get("country_code"),
        country_name=row.get("country_name"),
        lc_id=row.get("lc_id"),
        is_open=bool(row.get("is_open", True)),
        openings=row.get("openings") or 0,
        available_openings=row.get("available_openings") or 0,
        applicants_count=row.get("applicants_count") or 0,
        accepted_count=row.get("accepted_count") or 0,
        date_opened=_d(row.get("date_opened")),
        applications_close_date=_d(row.get("applications_close_date")),
        earliest_start_date=_d(row.get("earliest_start_date")),
        duration_weeks=row.get("duration_weeks"),
        cost_total=float(row["cost_total"]) if row.get("cost_total") is not None else None,
        cost_currency=row.get("cost_currency"),
        cost_source_total=float(row["cost_source_total"]) if row.get("cost_source_total") is not None else None,
        cost_source_currency=row.get("cost_source_currency"),
    )
    for r in reqs:
        cid = int(r["constant_id"])
        kind = r["kind"]
        if r.get("constant_name"):
            opp.requirement_names[kind, cid] = r["constant_name"]
        if kind in KIND_TO_FIELD:
            getattr(opp, KIND_TO_FIELD[kind])[cid] = r.get("option") or "required"
        elif kind == "study_level":
            opp.study_levels.add(cid)
        elif kind == "nationality" and r.get("option") == "required":
            opp.nationalities.add(cid)
    return opp


class FakeCatalogReader:
    """Вакансии из JSON-файла: для разработки и тестов."""

    def __init__(self, path: str):
        resolved = Path(path)
        if not resolved.is_absolute():
            # app/repo/catalog_reader.py -> parents[2] == корень проекта
            resolved = Path(__file__).resolve().parents[2] / path
        with resolved.open(encoding="utf-8") as f:
            data = json.load(f)
        self._all = [build_opportunity(o, o.get("requirements", [])) for o in data]

    def list_open(self, programme_kind: str) -> List[Opportunity]:
        return [
            o for o in self._all
            if o.programme_kind == programme_kind and o.is_open and o.available_openings > 0
        ]

    def rub_per_eur(self) -> Decimal | None:
        return None


class DbCatalogReader:
    """Чтение из вью catalog.* под ролью только для SELECT."""

    def __init__(
        self,
        database_url: str,
        *,
        pool_size: int = 20,
        max_overflow: int = 10,
    ):
        # Драйвер должен совпадать с тем, что установлен в образе (psycopg[binary]).
        # SQLAlchemy 2.x по умолчанию выбирает psycopg.
        if database_url.startswith("postgresql+asyncpg://"):
            database_url = database_url.replace(
                "postgresql+asyncpg://", "postgresql+psycopg://", 1,
            )
        elif database_url.startswith("postgresql://"):
            database_url = database_url.replace(
                "postgresql://", "postgresql+psycopg://", 1,
            )
        self._engine: Engine = create_engine(
            database_url,
            pool_size=pool_size,
            max_overflow=max_overflow,
            pool_pre_ping=True,
            future=True,
        )

    def list_open(self, programme_kind: str) -> List[Opportunity]:
        with self._engine.connect() as conn:
            # Явная read-only транзакция: SET TRANSACTION действует только
            # внутри уже начатой транзакции.
            with conn.begin():
                conn.execute(text("SET TRANSACTION READ ONLY"))
                rows = conn.execute(
                    text("""
                        SELECT o.*, fee.cost_source_total, fee.cost_source_currency
                        FROM catalog.opportunity_v1 o
                        LEFT JOIN catalog.opportunity_fee_v1 fee USING (opportunity_id)
                        WHERE o.programme_kind = :k AND o.is_open AND o.available_openings > 0
                        ORDER BY opportunity_id
                    """),
                    {"k": programme_kind},
                ).mappings().all()

                ids = [r["opportunity_id"] for r in rows]
                reqs: Dict[int, List[dict]] = {i: [] for i in ids}
                if ids:
                    for r in conn.execute(
                        text("""
                            SELECT opportunity_id, kind, constant_id, option, constant_name
                            FROM catalog.opportunity_requirement_v1
                            WHERE opportunity_id = ANY(:ids)
                            ORDER BY opportunity_id, kind, constant_id
                        """),
                        {"ids": ids},
                    ).mappings():
                        reqs[r["opportunity_id"]].append(dict(r))

        return [build_opportunity(dict(r), reqs[r["opportunity_id"]]) for r in rows]

    def rub_per_eur(self) -> Decimal | None:
        with self._engine.connect() as conn:
            return conn.execute(text("""
                SELECT rub_per_unit FROM catalog.rub_exchange_rate_v1 WHERE currency = 'EUR'
            """)).scalar_one_or_none()


class CachedCatalogReader:
    """Держит ответ list_open в памяти ttl_s секунд, чтобы не читать БД на каждый запрос.

    Зачем: нагрузочный тест показал, что около 90% времени подбора уходит на чтение каталога.
    Каталог меняется редко (парсер обновляет его раз в несколько часов), поэтому одну минуту
    можно отдавать копию из памяти. Объекты Opportunity никто не изменяет, их можно делить между запросами.
    Ошибка чтения не кэшируется: если БД недоступна, клиент получает 503, как и без кэша.
    """

    def __init__(self, inner, ttl_s: float, clock=time.monotonic):
        self._inner, self._ttl, self._clock = inner, ttl_s, clock
        self._lock = threading.Lock()
        self._data: Dict[str, tuple] = {}            # programme_kind -> (когда прочитали, список)

    def _fresh(self, kind: str):
        hit = self._data.get(kind)
        return hit[1] if hit and self._clock() - hit[0] < self._ttl else None

    def rub_per_eur(self) -> Decimal | None:
        return self._inner.rub_per_eur()

    def list_open(self, programme_kind: str) -> List[Opportunity]:
        rows = self._fresh(programme_kind)
        if rows is not None:
            return rows
        with self._lock:                             # в БД идёт один поток, остальные ждут готовый ответ
            rows = self._fresh(programme_kind)
            if rows is None:
                rows = self._inner.list_open(programme_kind)
                self._data[programme_kind] = (self._clock(), rows)
        return rows
