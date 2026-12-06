"""SQLite repository. A Telegram update or scheduler tick is one transaction."""
import json
import sqlite3
from pathlib import Path

from .i18n import EN, LANGUAGES

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS members (
    uid INTEGER PRIMARY KEY,
    name TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS contacts (uid INTEGER PRIMARY KEY);
CREATE TABLE IF NOT EXISTS polls (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    status TEXT NOT NULL CHECK(status IN ('draft','scheduled','open','complete')),
    spec TEXT NOT NULL,
    created INTEGER NOT NULL,
    send_at INTEGER,
    check_at INTEGER,
    checked INTEGER NOT NULL DEFAULT 0,
    invitation TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS answers (
    poll INTEGER NOT NULL REFERENCES polls(id),
    uid INTEGER NOT NULL,
    name TEXT NOT NULL,
    delivery TEXT NOT NULL CHECK(delivery IN ('waiting','queued','sent','blocked')),
    step INTEGER NOT NULL DEFAULT 1 CHECK(step BETWEEN 1 AND 4),
    roles TEXT NOT NULL DEFAULT '[]',
    available TEXT NOT NULL DEFAULT '[]',
    desired TEXT NOT NULL DEFAULT '[]',
    PRIMARY KEY (poll, uid)
);
CREATE TABLE IF NOT EXISTS outbox (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,
    chat INTEGER NOT NULL,
    poll INTEGER,
    body TEXT NOT NULL,
    priority INTEGER NOT NULL DEFAULT 1,
    due INTEGER NOT NULL DEFAULT 0,
    tries INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS outbox_due ON outbox(priority, due, id);
CREATE INDEX IF NOT EXISTS outbox_chat ON outbox(chat, id) WHERE priority>0;
CREATE INDEX IF NOT EXISTS answers_uid ON answers(uid, step);
"""

DEFAULT_INVITE = ("invitation.default")


class UserInput(Exception):
    """Render input errors after rolling back the invalid update."""
    def __init__(self, key, **values):
        self.key, self.values = key, values
        super().__init__(self.render(EN))

    def render(self, locale):
        return locale(self.key, **self.values)


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


class Store:
    def __init__(self, path):
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys=ON")
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.executescript(SCHEMA)

    def run(self, sql, args=()):
        return self.conn.execute(sql, args)

    def one(self, sql, args=()):
        return self.run(sql, args).fetchone()

    def all(self, sql, args=()):
        return self.run(sql, args).fetchall()

    def get(self, key, default=None):
        row = self.one("SELECT value FROM settings WHERE key=?", (key,))
        return json.loads(row["value"]) if row else default

    def set(self, key, value):
        self.run("INSERT INTO settings VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                 (key, encode(value)))

    def bind_telegram(self, bot_id, owner, legacy_bot=None):
        """Bind a team's database to the verified bot and the configured administrator."""
        with self.conn:
            self.run("BEGIN IMMEDIATE")
            recorded_bot = self.get("telegram_bot_id")
            old_bot = recorded_bot if recorded_bot is not None else legacy_bot
            menu = self.get("admin_ui", {})
            old_owner = self.get("telegram_admin_id", menu.get("owner"))
            if bot_id != old_bot:
                # Update offsets, message IDs and the ability to write to a private chat belong to one bot.
                self.run("DELETE FROM settings WHERE key IN ('offset','last_update_time','pause_api')")
                self.run("DELETE FROM contacts")
                self.run("DELETE FROM outbox WHERE kind IN ('api','admin_api','invite')")
                self.run("""UPDATE answers SET delivery='waiting' WHERE step<4
                            AND poll IN (SELECT id FROM polls WHERE status='open')""")
            elif old_owner != owner:
                self.run("DELETE FROM outbox WHERE kind='admin_api'")
                if recorded_bot is None:
                    # Older versions used untyped Telegram messages for menus and private summaries.
                    self.run("DELETE FROM outbox WHERE kind='api' AND (? IS NULL OR chat=?)", (old_owner, old_owner))
            elif recorded_bot is None and owner and menu.get("owner") == owner:
                # Legacy administrators could open /admin without first using /start.
                self.run("INSERT OR IGNORE INTO contacts VALUES (?)", (owner,))
                self.run("UPDATE outbox SET kind='admin_api' WHERE kind='api' AND chat=?", (owner,))
            if bot_id != old_bot or owner != old_owner:
                self.run("""UPDATE outbox SET chat=?,due=0,tries=0
                            WHERE kind IN ('report','checkpoint','notice')""", (owner,))
                if menu:
                    self.set("admin_ui", {"owner": owner, "version": menu.get("version", 0) + 1,
                                          "state": {"view": "home"}})
            self.set("telegram_bot_id", bot_id)
            self.set("telegram_admin_id", owner)

    @property
    def locale(self):
        return LANGUAGES.get(self.get("language"), EN)

    def invitation(self, locale):
        return self.get(locale.invitation_key) or locale(DEFAULT_INVITE)

    def members(self):
        return sorted(self.all("SELECT m.*, c.uid IS NOT NULL AS connected FROM members m "
                               "LEFT JOIN contacts c ON c.uid=m.uid"), key=lambda m: (m["name"].casefold(), m["uid"]))

    def poll(self, pid):
        row = self.one("SELECT * FROM polls WHERE id=?", (pid,))
        if row is None:
            raise UserInput("error.missing_survey")
        item = dict(row)
        item["spec"] = json.loads(item["spec"])
        return item

    def draft(self, now):
        row = self.one("SELECT id FROM polls WHERE status='draft' ORDER BY id DESC LIMIT 1")
        if row:
            return row["id"]
        spec = {"roles": self.get("roles", []), "slots": []}
        return self.run("INSERT INTO polls(status,spec,created) VALUES ('draft',?,?)",
                        (encode(spec), now)).lastrowid

    def save_spec(self, pid, spec):
        if not self.run("UPDATE polls SET spec=? WHERE id=? AND status='draft'", (encode(spec), pid)).rowcount:
            raise UserInput("error.draft_changed")

    def answers(self, pid):
        rows = self.all("SELECT * FROM answers WHERE poll=?", (pid,))
        return sorted(rows, key=lambda x: (x["name"].casefold(), x["uid"]))

    def enqueue(self, kind, chat, pid=None, body=None, priority=1):
        self.run("INSERT INTO outbox(kind,chat,poll,body,priority) VALUES (?,?,?,?,?)",
                 (kind, chat, pid, encode(body or {}), priority))

    def api(self, method, chat, payload, *, admin_only=False):
        self.enqueue("admin_api" if admin_only else "api", chat, body={"method": method, "payload": payload},
                     priority=0 if method == "answerCallbackQuery" else 1)

    def message(self, chat, text, rows=(), edit=None, *, admin_only=False):
        payload = {"chat_id": chat, "text": text}
        if rows or edit is not None:
            payload["reply_markup"] = {"inline_keyboard": rows}
        if edit is None:
            self.api("sendMessage", chat, payload, admin_only=admin_only)
        else:
            self.api("editMessageText", chat, {**payload, "message_id": edit}, admin_only=admin_only)

    def notice(self, owner, text, rows=()):
        """A pending administrative notification follows the current owner on transfer."""
        body = {"text": text}
        if rows:
            body["reply_markup"] = {"inline_keyboard": rows}
        self.enqueue("notice", owner, body=body)

    def ack(self, chat, callback_id, message=None, *, admin_only=False):
        payload = {"callback_query_id": callback_id}
        if message:
            payload.update(text=message[:190], show_alert=True)
        self.api("answerCallbackQuery", chat, payload, admin_only=admin_only)
