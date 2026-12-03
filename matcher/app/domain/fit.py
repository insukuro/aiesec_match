from datetime import date

from app.domain.features import NEUTRAL, coverage, duration_score
from app.domain.models import Opportunity
from app.domain.profile import Profile
from app.schemas import Reason


def interests_for(p: Profile, kind: str) -> set[int]:
    return p.activity_interests if kind == "volunteer" else p.sphere_interests


def _skills(o: Opportunity) -> dict[int, str]:
    # У AIESEC один и тот же уровень образования встречается и в skills, и в study_levels.
    return {cid: option for cid, option in o.skills.items() if cid not in o.study_levels}


def fit_signals(o: Opportunity, p: Profile, kind: str, langs: set[int],
                today: date) -> dict[str, float | None]:
    interests = interests_for(p, kind)
    skills = _skills(o)
    topics = o.backgrounds | skills
    has_duration_pref = p.min_weeks is not None or p.max_weeks is not None
    start = None
    if p.start_within_days and o.earliest_start_date and o.earliest_start_date >= today:
        days = (o.earliest_start_date - today).days
        delay = max(0, days - p.start_within_days)
        start = max(0.0, 1 - delay / p.start_within_days)
    cost = None
    budget = p.budget_for(o.cost_currency)
    if p.has_budget or p.willing_to_pay is False:
        if o.cost_total == 0:
            cost = 1.0
        elif o.cost_total is not None and budget is not None:
            cost = float(o.cost_total <= budget)

    return {
        "interest": coverage(topics, interests) if topics and interests else None,
        "education": coverage(o.backgrounds, p.reported_background_ids)
        if o.backgrounds and p.reported_background_ids else None,
        "skill": coverage(skills, p.reported_skill_ids) if skills and p.reported_skill_ids else None,
        "language": coverage(o.languages, langs) if o.languages else None,
        "duration": duration_score(o, p) if has_duration_pref and o.duration_weeks is not None else None,
        "start": start,
        "cost": cost,
    }


def _terms(o: Opportunity, terms: set[tuple[str, int]]) -> str:
    names = sorted({o.requirement_names[term] for term in terms if term in o.requirement_names})
    shown = ", ".join(names[:3])
    return f"{shown} и ещё {len(names) - 3}" if len(names) > 3 else shown


def _duration_preference(p: Profile) -> str:
    if p.min_weeks is not None and p.max_weeks is not None:
        return f"{p.min_weeks}–{p.max_weeks} нед."
    if p.min_weeks is not None:
        return f"от {p.min_weeks} нед."
    return f"до {p.max_weeks} нед."


def explain_fit(o: Opportunity, p: Profile, kind: str, langs: set[int],
                signals: dict[str, float | None], weights: dict[str, float]) -> list[Reason]:
    reasons = []

    def add(code, polarity, text, feature=None):
        value = signals.get(feature)
        weight = weights[feature] * abs(value - NEUTRAL) if value is not None else 0.0
        reasons.append(Reason(code=code, polarity=polarity, text=text, weight=round(weight, 4)))

    interests = interests_for(p, kind)
    skills = _skills(o)
    if signals["interest"]:
        matched_topics = {(key, cid) for key, ids in (("background", o.backgrounds), ("skill", skills))
                          for cid in interests & ids.keys()}
        named = _terms(o, matched_topics)
        text = f"Пересечение с вашими интересами — {named}." if named else (
            f"Совпадения с интересами по позициям каталога — {len(matched_topics)}."
        )
        add("interest_match", "positive", text, "interest")
    elif signals["interest"] is not None:
        add("interest_mismatch", "negative", "Тематика из каталога расходится с указанными интересами.", "interest")

    for key, kind_name, required, reported, label in (
        ("education", "background", o.backgrounds, p.reported_background_ids, "Образование"),
        ("skill", "skill", skills, p.reported_skill_ids, "Навыки"),
        ("language", "language", o.languages, langs, "Языки"),
    ):
        if signals[key] is None:
            if required and not reported:
                add(f"{key}_unknown", "neutral", f"{label} — для сравнения нужны данные из анкеты.")
            continue
        shared = reported & required.keys()
        if shared:
            terms = _terms(o, {(kind_name, cid) for cid in shared})
            text = f"{label} — совпало {len(shared)} из {len(required)}."
            add(f"{key}_matched", "positive",
                f"{text} {terms}." if terms else text, key)
        if missing := required.keys() - reported:
            terms = _terms(o, {(kind_name, cid) for cid in missing})
            add(f"{key}_missing", "negative",
                f"{label} — в анкете отсутствуют {terms}." if terms else
                f"{label} — в анкете не указано {len(missing)} из {len(required)} позиций.", key)

    if p.min_weeks is not None or p.max_weeks is not None:
        if signals["duration"] is None:
            add("duration_unknown", "neutral", "Каталог не указал длительность.")
        else:
            polarity = "positive" if signals["duration"] == 1 else "negative"
            add("duration_comparison", polarity,
                f"Длительность — {o.duration_weeks} нед. Ваш ориентир — {_duration_preference(p)}", "duration")
    if p.start_within_days:
        if signals["start"] is None:
            add("start_unknown", "neutral", "Каталог не подтверждает ближайшую будущую дату начала.")
        elif o.earliest_start_date:
            polarity = "positive" if signals["start"] == 1 else "negative"
            shown = o.earliest_start_date.strftime("%d.%m.%Y")
            add("start_comparison", polarity,
                f"Самый ранний старт — {shown}. Ваш ориентир — ближайшие {p.start_within_days} дней.", "start")
    if signals["cost"] is not None:
        text = "Взнос за участие — 0."
        if o.cost_total:
            budget = p.budget_for(o.cost_currency)
            text = f"Взнос — {o.cost_total:g} {o.cost_currency}. Ваш бюджет — {budget:g} {o.cost_currency}."
        add("cost_comparison", "positive" if signals["cost"] == 1 else "negative", text, "cost")
    elif p.has_budget:
        amount = o.cost_total if o.cost_total is not None else o.cost_source_total
        currency = o.cost_currency or o.cost_source_currency
        budget_currency = "RUB" if p.max_budget_rub is not None else "EUR"
        text = (f"Взнос — {amount:g} {currency}. Сравнение с бюджетом в {budget_currency} недоступно."
                if amount is not None and currency else "Каталог не указал сумму или валюту взноса.")
        add("cost_unknown", "neutral", text)
    if o.country_code and o.country_code.strip().upper() in p.desired_countries:
        add("country_filter", "neutral", f"Страна из вашей анкеты — {o.country_name or o.country_code}.")

    checked = sum(value is not None for value in signals.values())
    if checked:
        add("fit_evidence", "neutral", f"Для оценки есть данные по {checked} из {len(signals)} критериев.")
    else:
        add("fit_evidence", "neutral", "Пока недостаточно данных, чтобы оценить совпадение с анкетой.")
    return sorted(reasons, key=lambda reason: -reason.weight)
