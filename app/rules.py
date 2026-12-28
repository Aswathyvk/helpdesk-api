ALLOWED = {
    "open": ["in_progress"],
    "in_progress": ["open", "closed"],
    "closed": [],
}


def can_change(current: str, new: str) -> bool:
    return new in ALLOWED.get(current, [])