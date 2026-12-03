from datetime import date
from decimal import Decimal

import requests

from app import exchange_rates as fx
from app.client import AiesecClient
from app.models import Opportunity
from .conftest import make_row


DAILY_XML = b"""<ValCurs Date="04.12.2026">
<Valute><CharCode>EUR</CharCode><Nominal>1</Nominal><Value>89,9289</Value></Valute>
<Valute><CharCode>USD</CharCode><Nominal>1</Nominal><Value>80,00</Value></Valute>
<Valute><CharCode>KZT</CharCode><Nominal>100</Nominal><Value>15,125</Value></Valute>
</ValCurs>"""


def test_official_failure_uses_mirror_and_nominal(monkeypatch):
    attempts = []

    def get(url, **kwargs):
        attempts.append(url)
        if url == fx.CBR_URL:
            raise requests.Timeout()
        response = requests.Response()
        response.status_code = 200
        response._content = DAILY_XML
        return response

    monkeypatch.setattr(fx.requests, "get", get)
    rates = fx.fetch_rates(date(2026, 12, 4))
    assert attempts == [fx.CBR_URL, fx.CBR_MIRROR_URL]
    assert rates.values["KZT"] == Decimal("0.15125")
    assert fx.ruble_cost(Decimal(100), "KZT", rates) == {
        "cost_total": 15.13, "cost_currency": "RUB", "cost_fx_date": date(2026, 12, 4),
    }


def test_refresh_reprices_existing_fees_and_outage_keeps_cached_rate(make_service, monkeypatch):
    def raw(oid, total, country="Russia"):
        return {**make_row(oid), "opportunity_cost": {"total": total, "currency": "EUR", "country": country}}

    service, client, factory = make_service([raw(1, 10), raw(2, 50, "Mexico")])
    service.run_sync_for_test("full")
    with factory() as session:
        assert session.get(Opportunity, 1).cost_total is None
        assert session.get(Opportunity, 1).cost_source_total == Decimal(10)
        assert session.get(Opportunity, 2).cost_source_total is None

    rates = fx.parse_rates(DAILY_XML)
    monkeypatch.setattr(fx, "fetch_rates", lambda _today: rates)
    fx.refresh_rates(factory, rates.effective_date)
    with factory() as session:
        first = session.get(Opportunity, 1)
        assert (first.cost_total, first.cost_currency, first.cost_fx_date) == (899.29, "RUB", rates.effective_date)

    monkeypatch.setattr(fx, "fetch_rates", lambda _today: None)
    assert fx.refresh_rates(factory, rates.effective_date) == rates
    client.remote = [raw(1, 100, "Mexico"), raw(2, 20)]
    service.run_sync_for_test("full")
    with factory() as session:
        assert session.get(Opportunity, 1).cost_total == 899.29
        assert session.get(Opportunity, 1).cost_source_currency == "EUR"
        assert session.get(Opportunity, 2).cost_total == 1798.58


def test_russian_market_is_explicit_and_never_falls_back_to_default(monkeypatch):
    client = AiesecClient("test-token", "https://example.invalid")
    cost_args = [{"name": "mc_id", "type": {"kind": "SCALAR", "name": "Int"}}]
    fields = [{"name": "opportunity_cost", "type": {"kind": "SCALAR", "name": "JSON"}, "args": cost_args}]
    monkeypatch.setattr(client, "get_type", lambda _name: {"fields": fields})
    assert client._auto_select("Opportunity") == "opportunity_cost(mc_id:1618)"
    assert client._auto_select("Opportunity", {"opportunity_cost"}) == "opportunity_cost(mc_id:1618)"
    fields[0]["args"] = []
    assert client._auto_select("Opportunity") == ""
