CHECK_FIELDS = [
    "programmes", "birth_date", "english_level", "study.status", "nationality",
    "spheres_or_activities", "background_ids", "skill_ids", "desired_countries", "duration", "start_window",
]


def _get(d: dict, path: str):
    cur = d
    for part in path.split("."):
        if not isinstance(cur, dict):
            return None
        cur = cur.get(part)
    return cur


def matching_fields_count(body: dict) -> tuple[int, int]:
    filled = sum(bool(_get(body, field)) for field in CHECK_FIELDS
                 if field not in {"spheres_or_activities", "duration"})
    filled += bool(body.get("spheres") or body.get("activities"))
    filled += any(_get(body, f"duration.{bound}") is not None for bound in ("min_weeks", "max_weeks"))
    return filled, len(CHECK_FIELDS)


def completeness(body: dict) -> float:
    filled, total = matching_fields_count(body)
    return round(filled / total, 3)


def missing_for_match(body: dict) -> list[str]:
    miss: list[str] = []
    if not _get(body, "english_level"):
        miss.append("english_level")
    if not _get(body, "study.status"):
        miss.append("study.status")
    if not body.get("birth_date"):
        miss.append("birth_date")
    if not (body.get("programmes") or body.get("spheres") or body.get("activities")):
        miss.append("programmes")
    return miss
