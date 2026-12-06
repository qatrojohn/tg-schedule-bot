"""Durable outbox for messages, invitations and the final workbook."""
import json
import logging

from .excel import build_report
from .participants import question
from .telegram import TelegramError
from .ui import button
from .workflow import delivery_lists

LOG = logging.getLogger(__name__)


class Delivery:
    def __init__(self, db, telegram, owner):
        self.db, self.telegram, self.owner = db, telegram, owner

    def send(self, job):
        db = self.db
        kind, chat, pid = job["kind"], job["chat"], job["poll"]
        if kind in ("api", "admin_api"):
            if kind == "admin_api" and chat != self.owner:
                return
            body = json.loads(job["body"])
            method, payload = body["method"], body["payload"]
            try:
                self.telegram.call(method, payload)
            except TelegramError as e:
                if method == "editMessageText" and e.code == 400 and (
                        "message to edit not found" in e.description or "message can't be edited" in e.description):
                    fallback = dict(payload)
                    del fallback["message_id"]
                    self.telegram.call("sendMessage", fallback)
                elif e.code == 400 and ("message is not modified" in e.description or
                                        method in ("editMessageReplyMarkup", "answerCallbackQuery")):
                    pass
                else:
                    raise
        elif kind == "notice":
            body = json.loads(job["body"])
            t = db.locale
            if "key" in body:
                payload = {"text": t(body["key"], **body.get("values", {}))}
                if body.get("open_surveys"):
                    payload["reply_markup"] = {"inline_keyboard": [[button(t("button.surveys"), "go:polls")]]}
            elif "texts" in body:
                payload = {"text": body["texts"].get(t.code)}
            else:
                payload = body  # Pre-rendered notification from an earlier version.
            if payload.get("text"):
                self.telegram.call("sendMessage", {**payload, "chat_id": chat})
        elif kind == "invite":
            poll = db.poll(pid)
            a = db.one("SELECT * FROM answers WHERE poll=? AND uid=?", (pid, chat))
            if poll["status"] == "open" and a["delivery"] == "queued" and a["step"] < 4:
                text, rows = question(poll, a, db.locale, welcome=True)
                self.telegram.call("sendMessage", {"chat_id": chat, "text": text, "reply_markup": {"inline_keyboard": rows}})
                db.run("UPDATE answers SET delivery='sent' WHERE poll=? AND uid=?", (pid, chat))
        elif kind == "checkpoint":
            body = json.loads(job["body"])
            current = db.one("""SELECT 1 FROM polls WHERE id=? AND status='open' AND checked=1 AND check_at=?
                                AND EXISTS (SELECT 1 FROM answers WHERE poll=polls.id AND step<4)""",
                             (pid, body["at"]))
            if chat == self.owner and current:
                text = body["texts"].get(db.locale.code) if "texts" in body else body["text"]
                if text:
                    self.telegram.call("sendMessage", {"chat_id": chat, "text": text})
        elif kind == "report":
            if chat != self.owner or db.poll(pid)["status"] != "complete":
                return
            groups = delivery_lists(db, pid)
            t = db.locale
            caption = t("report.caption", pid=pid, count=len(groups["done"]))
            missed = len(groups["blocked"]) + len(groups["waiting"])
            if missed:
                caption += t("report.missed", count=missed)
            self.telegram.call("sendDocument", {"chat_id": chat, "caption": caption}, build_report(db, pid))
        else:
            raise RuntimeError("Unknown delivery job")

    def next_job(self, now):
        if self.db.get("pause_api", 0) > now:
            return None
        # Keep each chat's edits in creation order even if one edit needs a retry.
        # Callback acknowledgments bypass that queue so Telegram can clear the spinner.
        return self.db.one("""SELECT j.* FROM outbox j WHERE j.due<=?
            AND (j.kind NOT IN ('report','checkpoint','notice') OR
                 (j.chat=? AND j.chat>0 AND EXISTS (SELECT 1 FROM contacts c WHERE c.uid=j.chat))) AND
            (j.priority=0 OR NOT EXISTS (SELECT 1 FROM outbox old
             WHERE old.chat=j.chat AND old.id<j.id AND old.priority>0))
            ORDER BY j.priority,j.id LIMIT 1""", (now, self.owner))

    def one(self, now):
        job = self.next_job(now)
        if job is None:
            return False
        with self.db.conn:
            try:
                self.send(job)
            except TelegramError as err:
                if err.code == 401:
                    raise
                if err.code in (408, 409, 429) or err.code == 0 or err.code >= 500:
                    delay = max(1, err.retry_after, min(300, 2**min(job["tries"]+1, 9)))
                    self.db.run("UPDATE outbox SET due=?,tries=tries+1 WHERE id=?", (now + delay, job["id"]))
                    if err.code == 429:
                        self.db.set("pause_api", now + delay)
                    LOG.warning(self.db.locale("log.telegram_retry"), err.code, delay)
                    return True
                if job["kind"] in ("report", "checkpoint", "notice") and (
                        err.code == 403 or "chat not found" in err.description):
                    self.db.run("DELETE FROM contacts WHERE uid=?", (job["chat"],))
                    return True  # Keep the notification until the current administrator opens the bot.
                if job["kind"] == "invite":
                    pid, uid = job["poll"], job["chat"]
                    a = self.db.one("SELECT name FROM answers WHERE poll=? AND uid=?", (pid, uid))
                    self.db.run("UPDATE answers SET delivery='blocked' WHERE poll=? AND uid=?", (pid, uid))
                    if err.code == 403 or "chat not found" in err.description:
                        self.db.run("DELETE FROM contacts WHERE uid=?", (uid,))
                    self.db.enqueue("notice", self.owner, body={"key": "notice.undelivered",
                                                               "values": {"pid": pid, "name": a["name"]}})
                LOG.warning(self.db.locale("log.telegram_rejection"), job["kind"], err.code)
            self.db.run("DELETE FROM outbox WHERE id=?", (job["id"],))
        return True
