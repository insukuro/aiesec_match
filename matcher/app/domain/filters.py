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
        amount = o.cost_total if o.cost_total is not None else o.cost_source_total
        if p.willing_to_pay is False and amount is not None and amount > 0:
            continue
        currency = o.cost_currency if require_known_currency else o.cost_currency or "EUR"
        budget = p.budget_for(currency)
        if o.cost_total is not None and budget is not None and o.cost_total > budget:
            continue
        if countries and (o.country_code or "").strip().upper() not in countries:
            continue
        if o.opportunity_id in excluded:
            continue
        out.append(o)
    return out
