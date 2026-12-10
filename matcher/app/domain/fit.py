from collections.abc import Iterable
from datetime import date

from app.domain.features import NEUTRAL, coverage, duration_score
from app.domain.models import Opportunity
from app.domain.profile import ENGLISH_ID, Profile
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
        "interest": coverage(o.backgrounds, interests) if o.backgrounds and interests else None,
        "education": coverage(o.backgrounds, p.reported_background_ids)
        if o.backgrounds and p.reported_background_ids else None,
        "skill": coverage(skills, p.reported_skill_ids) if skills and p.reported_skill_ids else None,
        "language": coverage(o.languages, langs) if o.languages else None,
        "duration": duration_score(o, p) if has_duration_pref and o.duration_weeks is not None else None,
        "start": start,
        "cost": cost,
    }


def _terms(o: Opportunity, kind: str, ids: Iterable[int]) -> str:
    names = (o.requirement_names.get((kind, cid)) or f"пункт №{cid}" for cid in ids)
    return ", ".join(sorted(names, key=lambda name: (name.casefold(), name)))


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
    if signals["interest"] is not None:
        matched_topics = interests & o.backgrounds.keys()
        other_topics = o.backgrounds.keys() - interests
        if matched_topics:
            add("interest_match", "positive",
                f"Пересечение с вашими интересами — {_terms(o, 'background', matched_topics)}.", "interest")
            if other_topics:
                add("interest_other_topics", "neutral",
                    f"Другие темы вакансии — {_terms(o, 'background', other_topics)}.")
        else:
            add("interest_mismatch", "negative",
                f"Темы вакансии вне ваших интересов — {_terms(o, 'background', other_topics)}.", "interest")

    matched_levels = o.study_levels & p.study_level_ids
    if levels := _terms(o, "study_level", matched_levels):
        add("study_level_matched", "positive", f"Уровень образования подходит под требования — {levels}.")

    for key, kind_name, required, reported, label in (
        ("education", "background", o.backgrounds, p.reported_background_ids, "Направления образования"),
        ("skill", "skill", skills, p.reported_skill_ids, "Навыки"),
        ("language", "language", o.languages, langs, "Языки"),
    ):
        shared = reported & required.keys()
        if shared:
            terms = _terms(o, kind_name, shared)
            text = f"{label} — совпало {len(shared)} из {len(required)}. {terms}."
            if key == "language" and ENGLISH_ID in shared and p.english_level:
                text = f"{text} В анкете указан английский {p.english_level}."
            add(f"{key}_matched", "positive", text, key)
        missing = required.keys() - reported
        if key == "language" and ENGLISH_ID in missing and p.english_level:
            add("english_below_threshold", "negative",
                f"Английский {p.english_level} ниже порога программы.", key)
            missing.remove(ENGLISH_ID)
        if missing:
            terms = _terms(o, kind_name, missing)
            add(f"{key}_missing", "negative",
                f"{label} — в анкете не отмечено {len(missing)} из {len(required)}. {terms}.", key)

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
