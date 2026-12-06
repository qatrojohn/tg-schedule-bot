from datetime import date
import re
import unicodedata

from .clock import SHORT, parse_day
from .i18n import EN
from .storage import UserInput

PAGE = 8


def button(label, action):
    return {"text": label, "callback_data": action}


def pages(items, requested, size=PAGE):
    """Page number and slice; a removed last item never leaves a blank last page."""
    count = max(1, (len(items) + size - 1) // size)
    page = min(max(0, requested), count - 1)
    return page, count, items[page * size:(page + 1) * size]


def pager(page, count, make):
    if count < 2:
        return []
    row = []
    if page:
        row.append(make(f"‹ {page}/{count}", page - 1))
    if page + 1 < count:
        row.append(make(f"{page+2}/{count} ›", page + 1))
    return [row]


def clean_label(raw, error_key, limit=70):
    value = " ".join(raw.split())
    if not value or len(value) > limit or any(
        unicodedata.category(c) in ("Cc", "Cs") or c in "\ufffe\uffff" for c in value
    ):
        raise UserInput(error_key, limit=limit)
    return value


def role_names(raw):
    lines = [clean_label(x, "label.role") for x in raw.splitlines() if x.strip()]
    if not lines:
        raise UserInput("error.role")
    return lines


def add_unique(existing, additions):
    known = {v.casefold() for v in existing}
    added = []
    for name in additions:
        if name.casefold() not in known:
            added.append(name)
            known.add(name.casefold())
    return added


def slot_label(slot, t=EN):
    day = date.fromisoformat(slot["date"])
    text = f"{day.strftime(t.date_format)} · {t(SHORT[day.weekday()])}"
    return text + (" · " + slot["label"] if slot["label"] else "")


def parse_slots(raw, roles):
    result = []
    for line in raw.splitlines():
        if not line.strip():
            continue
        day_text, sep, label = line.partition("|")
        day = parse_day(day_text.strip())
        name = clean_label(label, "label.shift", 55) if sep else ""
        result.append({"date": day.isoformat(), "label": name, "roles": list(roles)})
    if not result:
        raise UserInput("error.dates_empty")
    return result


def parse_member(raw):
    match = re.fullmatch(r"\s*(\d{1,16})\s+(.+?)\s*", raw)
    if not match or not 0 < int(match[1]) < 2**52:
        raise UserInput("error.member")
    return int(match[1]), clean_label(match[2], "label.member")
