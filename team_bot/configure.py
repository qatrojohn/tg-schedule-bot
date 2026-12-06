"""Run on the server with Python's standard library: python3 -m team_bot.configure."""
import argparse
import fcntl
from getpass import getpass, GetPassWarning
from http.client import HTTPSConnection, HTTPException
import json
import os
from pathlib import Path
import re
import sys
from tempfile import NamedTemporaryFile
import warnings

from .i18n import EN, LANGUAGES
from .config import admin_id, time_zone, token_number


ASSIGNMENT = re.compile(r"^[ \t]*(?:export[ \t]+)?(BOT_TOKEN|ADMIN_ID|BOT_TZ|LEGACY_BOT_ID)[ \t]*=[ \t]*(.*)$")


def verify_bot(token, t=EN):
    connection = HTTPSConnection("api.telegram.org", timeout=12)
    try:
        connection.request("POST", f"/bot{token}/getMe", body=b"")
        reply = connection.getresponse()
        if reply.status in (401, 404):
            raise ValueError(t("setup.rejected"))
        if reply.status != 200:
            raise ValueError(t("setup.try_later"))
        payload = json.loads(reply.read(65536))
        bot = payload.get("result") if isinstance(payload, dict) and payload.get("ok") is True else None
        if not isinstance(bot, dict) or bot.get("is_bot") is not True or bot.get("id") != token_number(token, t):
            raise ValueError(t("setup.bad_reply"))
        return bot.get("username")
    except (OSError, HTTPException, json.JSONDecodeError, UnicodeDecodeError):
        raise ValueError(t("setup.network")) from None
    finally:
        connection.close()


def file_text(path):
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None


def fields(text):
    settings = {}
    for line in text.splitlines():
        match = ASSIGNMENT.fullmatch(line)
        if match:
            # The managed fields are single-line values without spaces.
            value = re.split(r"\s+#", match[2], maxsplit=1)[0].strip()
            settings[match[1]] = value.strip("\"'")
    return settings


def replace_fields(text, changes):
    output, seen = [], set()
    for line in text.splitlines():
        match = ASSIGNMENT.fullmatch(line)
        if match and match[1] in changes:
            key = match[1]
            if key not in seen:
                output.append(f"{key}={changes[key]}")
                seen.add(key)
        else:
            output.append(line)
    output.extend(f"{k}={v}" for k, v in changes.items() if k not in seen)
    return "\n".join(output) + "\n"


def save(path, previous, updated, t=EN):
    directory = os.open(path.parent, os.O_RDONLY)
    temp = None
    try:
        fcntl.flock(directory, fcntl.LOCK_EX)
        if file_text(path) != previous:
            raise ValueError(t("setup.changed"))
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, prefix=".env.", delete=False) as f:
            temp = Path(f.name)
            f.write(updated)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, path)
        os.fsync(directory)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
        os.close(directory)


def configure(path, t=EN):
    previous = file_text(path)
    current = fields(previous or "")
    old_token = current.get("BOT_TOKEN", "")
    prompt = t("setup.token_change") if old_token else t("setup.token")
    token = getpass(prompt).strip() or old_token
    number = token_number(token, t)
    if token != old_token:
        username = verify_bot(token, t)
        label = f"@{username}" if username else t("setup.bot_number", number=number)
        print(t("setup.verified", label=label))
    default_owner = current.get("ADMIN_ID", "")
    raw = input(t("setup.owner", default=default_owner)).strip() or default_owner
    owner = admin_id(raw, t)
    if owner == number:
        raise ValueError(t("setup.owner_is_bot"))
    default_tz = current.get("BOT_TZ", "UTC") or "UTC"
    tz = time_zone(input(t("setup.zone", default=default_tz)).strip() or default_tz, t)
    changes = {"BOT_TOKEN": token, "ADMIN_ID": str(owner), "BOT_TZ": tz.key}
    # Versions through 1.1 did not store the Telegram identity in SQLite.
    # Only the public number of the previous bot is needed to recognize that database.
    if previous and not current.get("LEGACY_BOT_ID") and old_token:
        try:
            changes["LEGACY_BOT_ID"] = str(token_number(old_token, t))
        except ValueError:
            pass  # The runtime will safely re-establish contacts if the old token is unknown.
    changes = {key: value for key, value in changes.items() if current.get(key) != value}
    save(path, previous, replace_fields(previous or "", changes), t)
    print(t("setup.saved", owner=owner, zone=tz.key))
    print(t("setup.apply"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Configure the bot connection on this server.")
    parser.add_argument("--lang", choices=LANGUAGES, default="en", help="Setup language (en or ru)")
    t = LANGUAGES[parser.parse_args().lang]
    try:
        if not sys.stdin.isatty():
            raise ValueError(t("setup.terminal"))
        with warnings.catch_warnings():
            warnings.simplefilter("error", GetPassWarning)
            configure(Path.cwd() / ".env", t)
    except (EOFError, KeyboardInterrupt, GetPassWarning):
        sys.exit(t("setup.interrupted"))
    except (ValueError, OSError) as error:
        sys.exit(str(error))
