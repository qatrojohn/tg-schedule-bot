"""Smoke-test production startup and the real polling loop with a simulated Telegram endpoint."""
import json
import os
from pathlib import Path
import signal
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import httpx

from team_bot import __main__ as runtime
from team_bot.storage import Store, encode
from team_bot.telegram import Telegram


class RuntimeTest(unittest.TestCase):
    def test_reissued_token_keeps_offset_and_different_bot_resumes_from_its_own_updates(self):
        with TemporaryDirectory() as folder:
            offsets, replies, incoming = [], [], []
            env = {"BOT_DATA": folder, "BOT_TOKEN": "55:first-test", "ADMIN_ID": "71"}

            def respond(request):
                identity, method = request.url.path.strip("/").split("/")
                uid = int(identity[3:].split(":", 1)[0])
                payload = json.loads(request.content)
                if method == "getMe":
                    result = {"id": uid, "is_bot": True}
                elif method == "getWebhookInfo":
                    result = {"url": ""}
                elif method == "getUpdates":
                    offsets.append((uid, payload["offset"]))
                    result = incoming[:]
                    incoming.clear()
                    if not result:
                        signal.raise_signal(signal.SIGTERM)
                elif method == "sendMessage":
                    replies.append((uid, payload["chat_id"], payload["text"]))
                    result = {"message_id": len(replies)}
                else:
                    self.fail(method)
                return httpx.Response(200, json={"ok": True, "result": result})

            def message(update_id, uid, content):
                return {"update_id": update_id, "message": {"from": {"id": uid}, "chat": {"type": "private", "id": uid},
                                                            "message_id": 1, "text": content}}

            original = {s: signal.getsignal(s) for s in (signal.SIGINT, signal.SIGTERM)}
            try:
                with patch.dict(os.environ, env, clear=True), patch.object(runtime, "Telegram", side_effect=lambda token:
                        Telegram(token, transport=httpx.MockTransport(respond))), patch.object(runtime.time, "sleep"):
                    incoming.extend([message(8100, 71, "/start"), message(8101, 72, "/start")])
                    runtime.run()
                    os.environ["BOT_TOKEN"] = "55:replacement-test"
                    incoming.append(message(8102, 72, "/id"))
                    runtime.run()
                    db = Store(Path(folder) / "team.sqlite3")
                    try:
                        self.assertEqual(db.all("SELECT uid FROM contacts ORDER BY uid")[1]["uid"], 72)
                        with db.conn:
                            db.run("INSERT INTO members VALUES (72,'Участник')")
                            db.message(71, "Старое меню")
                    finally:
                        db.conn.close()
                    os.environ.update(BOT_TOKEN="66:other-bot", ADMIN_ID="73")
                    incoming.append(message(2, 73, "/start"))
                    runtime.run()
            finally:
                for s, handler in original.items():
                    signal.signal(s, handler)
            self.assertEqual(offsets, [(55, 0), (55, 8102), (55, 8102), (55, 8103), (66, 0), (66, 3)])
            self.assertIn((66, 73, "Team schedule\nAdmin menu"), replies)
            self.assertFalse(any(uid == 66 and chat == 71 for uid, chat, _ in replies))
            db = Store(Path(folder) / "team.sqlite3")
            try:
                self.assertEqual([r["uid"] for r in db.all("SELECT uid FROM contacts")], [73])
                self.assertEqual(db.members()[0]["name"], "Участник")
                self.assertEqual((db.get("telegram_bot_id"), db.get("telegram_admin_id")), (66, 73))
            finally:
                db.conn.close()

    def test_restart_applies_waiting_last_reply_before_overdue_checkpoint(self):
        with TemporaryDirectory() as folder:
            db = Store(Path(folder) / "team.sqlite3")
            spec = {"roles": ["Оператор"], "slots": [{"date": "2026-12-06", "label": "Утро", "roles": ["Оператор"]}]}
            with db.conn:
                db.run("INSERT INTO contacts VALUES (73)")
                db.set("admin_ui", {"owner": 73, "version": 5, "state": {"view": "home"}})
                db.run("INSERT INTO polls(status,spec,created,send_at,check_at) VALUES ('open',?,1,2,3)",
                       (encode(spec),))
                db.run("INSERT INTO answers(poll,uid,name,delivery,step) VALUES (1,71,'Анна','sent',4)")
                db.run("INSERT INTO answers(poll,uid,name,delivery,step) VALUES (1,72,'Иван','sent',2)")
            db.conn.close()
            pending = [{"update_id": 10, "callback_query": {
                "id": "late", "data": "p:1:2:next", "from": {"id": 72},
                "message": {"message_id": 7, "chat": {"id": 72, "type": "private"}}}}]
            messages, docs = [], []

            def respond(request):
                method = request.url.path.rsplit("/", 1)[1]
                result = True
                if method == "getMe":
                    result = {"id": 55, "is_bot": True}
                elif method == "getWebhookInfo":
                    result = {"url": ""}
                elif method == "getUpdates":
                    if pending:
                        result = [pending.pop(0)]
                    else:
                        result = []
                        signal.raise_signal(signal.SIGTERM)
                elif method == "sendDocument":
                    docs.append(method)
                elif method == "sendMessage":
                    messages.append(json.loads(request.content))
                return httpx.Response(200, json={"ok": True, "result": result})

            env = {"BOT_DATA": folder, "BOT_TOKEN": "55:local-test", "ADMIN_ID": "73", "LEGACY_BOT_ID": "55"}
            original = {s: signal.getsignal(s) for s in (signal.SIGINT, signal.SIGTERM)}
            try:
                with patch.dict(os.environ, env, clear=True), patch.object(runtime, "Telegram", side_effect=lambda token:
                        Telegram(token, transport=httpx.MockTransport(respond))):
                    runtime.run()
            finally:
                for s, handler in original.items():
                    signal.signal(s, handler)
            self.assertEqual([m["chat_id"] for m in messages], [72])  # participant's confirmation only
            self.assertEqual(len(docs), 1)
            db = Store(Path(folder) / "team.sqlite3")
            self.assertEqual(db.poll(1)["status"], "complete")
            self.assertEqual(db.poll(1)["checked"], 0)
            db.conn.close()

    def test_startup_polling_non_admin_and_restart(self):
        with TemporaryDirectory() as folder:
            result_texts, offsets, setup = [], [], []
            pending = []

            def respond(request):
                method = request.url.path.rsplit("/", 1)[1]
                payload = json.loads(request.content)
                if method == "getMe":
                    setup.append(method)
                    result = {"id": 55, "is_bot": True, "first_name": "Тест"}
                elif method == "getWebhookInfo":
                    setup.append(method)
                    result = {"url": ""}
                elif method == "getUpdates":
                    offsets.append(payload["offset"])
                    self.assertEqual(payload["allowed_updates"], ["message", "callback_query"])
                    if pending:
                        result = [pending.pop(0)]
                    else:
                        result = []
                        signal.raise_signal(signal.SIGTERM)
                elif method == "sendMessage":
                    self.assertEqual(payload["chat_id"], 71)
                    result_texts.append(payload["text"])
                    result = {"message_id": len(result_texts)}
                else:
                    self.fail(method)
                return httpx.Response(200, json={"ok": True, "result": result})

            def packet(n, text):
                return {"update_id": n, "message": {"from": {"id": 71}, "chat": {"type": "private", "id": 71},
                                                    "message_id": n, "text": text}}

            env = {"BOT_DATA": folder, "BOT_TOKEN": "55:local-test", "ADMIN_ID": "72", "BOT_TZ": "UTC"}
            original = {s: signal.getsignal(s) for s in (signal.SIGINT, signal.SIGTERM)}
            try:
                with patch.dict(os.environ, env, clear=True), patch.object(runtime, "Telegram", side_effect=lambda token:
                        Telegram(token, transport=httpx.MockTransport(respond))):
                    pending.extend([packet(10, "/start"), packet(11, "/id")])
                    runtime.run()
                    self.assertIn("71", result_texts[-1])
                    self.assertFalse(any("Admin menu" in t for t in result_texts))
                    os.environ["ADMIN_ID"] = "71"
                    pending.append(packet(12, "/admin"))
                    runtime.run()
            finally:
                for s, handler in original.items():
                    signal.signal(s, handler)
            self.assertEqual(offsets, [0, 11, 12, 12, 13])
            self.assertEqual(setup, ["getMe", "getWebhookInfo"] * 2)
            self.assertIn("Admin menu", result_texts[-1])
            db = Store(Path(folder) / "team.sqlite3")
            self.assertEqual(db.one("PRAGMA integrity_check")[0], "ok")
            self.assertEqual(db.get("offset"), 13)
            db.conn.close()
