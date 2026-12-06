from datetime import datetime, time, timedelta, timezone
import re

from .i18n import EN
from .storage import UserInput

WEEK = ("day.monday", "day.tuesday", "day.wednesday", "day.thursday", "day.friday", "day.saturday", "day.sunday")
SHORT = ("day.mon", "day.tue", "day.wed", "day.thu", "day.fri", "day.sat", "day.sun")


def local_timestamp(day, wall, tz):
    """First occurrence in a repeated hour. Reject local times skipped by DST."""
    naive = datetime.combine(day, wall)
    local = naive.replace(tzinfo=tz, fold=0)
    utc = local.astimezone(timezone.utc)
    if utc.astimezone(tz).replace(tzinfo=None) != naive:
        raise UserInput("error.clock_change")
    return int(utc.timestamp())


def next_time(rule, after, tz):
    if not rule:
        return None
    if rule["mode"] == "once":
        return rule["at"] if rule["at"] > after else None
    today = datetime.fromtimestamp(after, tz).date()
    day = today + timedelta(days=(rule["day"] - today.weekday()) % 7)
    wall = time.fromisoformat(rule["time"])
    for _ in range(3):
        try:
            stamp = local_timestamp(day, wall, tz)
        except UserInput:
            # A weekly reminder in the missing hour runs at the first valid minute.
            dt = datetime.combine(day, wall)
            while True:
                dt += timedelta(minutes=1)
                try:
                    stamp = local_timestamp(dt.date(), dt.time(), tz)
                    break
                except UserInput:
                    continue
        if stamp > after:
            return stamp
        day += timedelta(days=7)
    raise ValueError("cannot resolve weekly occurrence")


def parse_day(value):
    for fmt in ("%d.%m.%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            pass
    raise UserInput("error.date")


def parse_wall(value):
    if re.fullmatch(r"(?:[01]?\d|2[0-3]):[0-5]\d", value.strip()):
        h, m = map(int, value.split(":"))
        return time(h, m)
    raise UserInput("error.time")


def parse_when(value, now, tz):
    parts = value.split()
    if len(parts) != 2:
        raise UserInput("error.datetime")
    stamp = local_timestamp(parse_day(parts[0]), parse_wall(parts[1]), tz)
    if stamp <= now:
        raise UserInput("error.past")
    return stamp


def display(stamp, tz, t=EN):
    return datetime.fromtimestamp(stamp, tz).strftime(t.date_format + " %H:%M") if stamp else t("timing.unset")


def describe_rule(rule, tz, t=EN):
    if not rule:
        return t("timing.unset")
    if rule["mode"] == "once":
        return display(rule["at"], tz, t) + t("timing.once_suffix")
    return t("timing.weekly", day=t(WEEK[rule["day"]]), time=rule["time"])
