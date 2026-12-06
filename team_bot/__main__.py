import fcntl
import logging
import os
import signal
import sys
import time

from . import __version__
from .app import Bot
from .config import config
from .delivery import Delivery
from .i18n import EN
from .storage import Store
from .telegram import Telegram, TelegramError
from .workflow import tick

LOG = logging.getLogger("team_bot")


def run():
    t = EN
    token, owner, tz, directory = config()
    directory.mkdir(parents=True, exist_ok=True)
    lock = (directory / "process.lock").open("a")
    try:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        raise ValueError(t("runtime.locked")) from None
    db = Store(directory / "team.sqlite3")
    t = db.locale
    api = Telegram(token)
    bot, delivery = Bot(db, owner, tz), Delivery(db, api, owner)
    stopping = False

    def stop(*_):
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    ready, failures, wait = False, 0, 0
    try:
        while not stopping:
            try:
                if not ready:
                    identity = api.call("getMe", {})
                    info = api.call("getWebhookInfo", {})
                    if info.get("url"):
                        raise ValueError(t("runtime.webhook"))
                    if not isinstance(identity, dict) or identity.get("is_bot") is not True or not identity.get("id"):
                        raise ValueError(t("runtime.identity"))
                    if owner == identity["id"]:
                        raise ValueError(t("runtime.owner"))
                    predecessor = os.environ.get("LEGACY_BOT_ID", "")
                    old_bot = int(predecessor) if predecessor.isascii() and predecessor.isdigit() and len(predecessor) <= 16 else None
                    db.bind_telegram(identity["id"], owner, old_bot)
                    LOG.info(t("runtime.started"), __version__, tz.key)
                    ready = True
                # On restart, apply already waiting replies before checking an
                # overdue deadline. A final reply can close the poll immediately.
                updates = api.call("getUpdates", {"offset": bot.offset(int(time.time())), "timeout": wait, "limit": 100,
                                                   "allowed_updates": ["message", "callback_query"]})
                for update in updates:
                    bot.handle(update, int(time.time()))
                now = int(time.time())
                with db.conn:
                    tick(db, owner, now, tz)
                # Use short polling windows when busy; run timers even during bursts of replies.
                sent = 0
                while sent < 20 and not stopping and delivery.one(int(time.time())):
                    sent += 1
                    time.sleep(.045)
                wait = 0 if sent == 20 or len(updates) == 100 else 4
                failures = 0
            except TelegramError as err:
                t = db.locale
                if err.code == 401:
                    raise ValueError(t("runtime.token")) from None
                if err.code == 409:
                    raise ValueError(t("runtime.conflict")) from None
                failures += 1
                delay = max(err.retry_after, min(30, 2**min(failures, 5)))
                LOG.warning(t("runtime.offline"), err.code, delay)
                for _ in range(delay):
                    if stopping:
                        break
                    time.sleep(1)
    finally:
        api.close()
        db.conn.close()
        lock.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    try:
        run()
    except ValueError as error:
        LOG.error("%s", error)
        sys.exit(2)
