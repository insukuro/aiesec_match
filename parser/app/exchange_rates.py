from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from xml.etree import ElementTree
from zoneinfo import ZoneInfo

import requests
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from .models import Opportunity, SyncState, utcnow

log = logging.getLogger("aiesec.exchange_rates")
CBR_URL = "https://www.cbr.ru/scripts/XML_daily.asp"
CBR_MIRROR_URL = "https://www.cbr-xml-daily.ru/daily.xml"
RATES_KEY = "cbr_rub_rates"
KOPECK = Decimal("0.01")


@dataclass(frozen=True)
class Rates:
    effective_date: date
    values: dict[str, Decimal]

    def dump(self) -> str:
        return json.dumps({
            "date": self.effective_date.isoformat(),
            "rates": {code: str(rate) for code, rate in self.values.items()},
        })

    @classmethod
    def load(cls, value: str) -> Rates:
        data = json.loads(value)
        return cls(date.fromisoformat(data["date"]), {
            code: Decimal(rate) for code, rate in data["rates"].items()
        })


def parse_rates(payload: bytes) -> Rates:
    root = ElementTree.fromstring(payload)
    if root.tag != "ValCurs":
        raise ValueError("unexpected CBR XML root")
    effective = datetime.strptime(root.attrib["Date"], "%d.%m.%Y").date()
    rates = {}
    for currency in root.findall("Valute"):
        code = currency.findtext("CharCode", "").strip()
        nominal = Decimal(currency.findtext("Nominal", "0"))
        value = Decimal(currency.findtext("Value", "").replace(",", "."))
        if len(code) != 3 or not code.isascii() or not code.isalpha() or code in rates:
            raise ValueError("invalid currency in CBR response")
        if not value.is_finite() or not nominal.is_finite() or nominal <= 0 or value <= 0:
            raise ValueError("invalid rate in CBR response")
        rates[code] = value / nominal
    if not {"EUR", "USD"} <= rates.keys():
        raise ValueError("incomplete CBR rates")
    return Rates(effective, rates)


def fetch_rates(today: date) -> Rates | None:
    sources = (
        (CBR_URL, {"date_req": today.strftime("%d/%m/%Y")}),
        (CBR_MIRROR_URL, None),
    )
    for url, params in sources:
        try:
            response = requests.get(url, params=params, timeout=(4, 8))
            response.raise_for_status()
            rates = parse_rates(response.content)
            if rates.effective_date > today:
                raise ValueError("rates take effect after the requested day")
            return rates
        except (requests.RequestException, ElementTree.ParseError, ValueError, KeyError, InvalidOperation) as exc:
            log.warning("Курсы валют недоступны через %s (%s)", url, type(exc).__name__)
    return None


def stored_rates(session: Session) -> Rates | None:
    row = session.get(SyncState, RATES_KEY, with_for_update=True)
    return Rates.load(row.value) if row and row.value else None


def ruble_cost(amount: Decimal | None, currency: str | None, rates: Rates | None) -> dict:
    if amount is not None and (currency == "RUB" or amount == 0):
        return {"cost_total": float(amount.quantize(KOPECK, rounding=ROUND_HALF_UP)),
                "cost_currency": "RUB", "cost_fx_date": None}
    rate = rates.values.get(currency) if rates is not None and currency is not None else None
    if amount is not None and rate is not None:
        total = (amount * rate).quantize(KOPECK, rounding=ROUND_HALF_UP)
        return {"cost_total": float(total), "cost_currency": "RUB", "cost_fx_date": rates.effective_date}
    return {"cost_total": None, "cost_currency": None, "cost_fx_date": None}


def refresh_rates(session_factory: sessionmaker, today: date | None = None) -> Rates | None:
    today = today or datetime.now(ZoneInfo("Europe/Moscow")).date()
    incoming = fetch_rates(today)
    with session_factory.begin() as session:
        current = stored_rates(session)
        if incoming is None or (current and current.effective_date > incoming.effective_date):
            return current
        if incoming == current:
            return current

        session.merge(SyncState(key=RATES_KEY, value=incoming.dump()))
        priced_in_foreign_currency = select(Opportunity).where(
            Opportunity.cost_source_total.is_not(None),
            Opportunity.cost_source_currency != "RUB",
        )
        for opportunity in session.scalars(priced_in_foreign_currency):
            # Если котировка исчезла из ответа, последняя оценка сохраняет свою дату.
            if opportunity.cost_source_currency not in incoming.values:
                continue
            price = ruble_cost(
                opportunity.cost_source_total, opportunity.cost_source_currency, incoming,
            )
            if any(getattr(opportunity, key) != value for key, value in price.items()):
                for key, value in price.items():
                    setattr(opportunity, key, value)
                opportunity.updated_at = utcnow()
        log.info("Курсы ЦБ за %s обновлены (%d валют)", incoming.effective_date, len(incoming.values))
        return incoming
