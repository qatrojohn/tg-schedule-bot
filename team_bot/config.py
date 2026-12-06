"""Configuration shared by the server setup command and the running bot."""
import os
from pathlib import Path
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .i18n import EN


def token_number(token, t=EN):
    if not re.fullmatch(r"[1-9][0-9]{0,15}:[A-Za-z0-9_-]+", token):
        raise ValueError(t("setup.bad_token"))
    return int(token.split(":", 1)[0])


def admin_id(value, t=EN):
    if not re.fullmatch(r"[0-9]{1,16}", value) or not 0 < int(value) < 2**52:
        raise ValueError(t("setup.bad_owner"))
    return int(value)


def time_zone(value, t=EN):
    try:
        return ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError):
        raise ValueError(t("setup.bad_zone")) from None


def config():
    token = os.environ.get("BOT_TOKEN", "").strip()
    token_number(token)
    owner = admin_id(os.environ.get("ADMIN_ID", "").strip())
    tz = time_zone(os.environ.get("BOT_TZ", "UTC").strip())
    return token, owner, tz, Path(os.environ.get("BOT_DATA", "data"))
