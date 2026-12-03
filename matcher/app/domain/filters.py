from datetime import date
from typing import List, Optional

from app.domain.models import Opportunity
from app.domain.profile import Profile
from app.schemas import MatchFilters


def is_open_for_applications(o: Opportunity, today: date) -> bool:
    return o.is_open and o.available_openings > 0 and (
        o.applications_close_date is None or o.applications_close_date >= today
    )


def hard_filter(opps: List[Opportunity], p: Profile, filters: MatchFilters,
                min_english: str, today: Optional[date] = None, *,
                require_known_currency: bool = False) -> List[Opportunity]:
    today = today or date.today()
    langs = p.languages_for(min_english)
    countries = {code.strip().upper() for code in filters.country_codes if code.strip()} or p.desired_countries
    excluded = set(filters.exclude_opportunity_ids)
    budget_currencies = ("EUR",) if require_known_currency else ("EUR", None)
    out = []
    for o in opps:
        if not is_open_for_applications(o, today):
            continue
        # все ОБЯЗАТЕЛЬНЫЕ языки вакансии есть у кандидата
        required = {cid for cid, opt in o.languages.items() if opt == "required"}
        if not required <= langs:
            continue
        # гражданство (если кандидат его не указал, не режем)
        if o.nationalities and p.nationality_id is not None and p.nationality_id not in o.nationalities:
            continue
        # уровень учёбы (если обе стороны его знают)
        if o.study_levels and p.study_level_ids and not (o.study_levels & p.study_level_ids):
            continue
        # бюджет: платная вакансия и кандидат не готов платить или не укладывается
        if o.cost_total and o.cost_total > 0:
            if p.willing_to_pay is False:
                continue
            if (p.max_budget_eur is not None and o.cost_currency in budget_currencies
                    and o.cost_total > p.max_budget_eur):
                continue
        if countries and (o.country_code or "").strip().upper() not in countries:
            continue
        if o.opportunity_id in excluded:
            continue
        out.append(o)
    return out
