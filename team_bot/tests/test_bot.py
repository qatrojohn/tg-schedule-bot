"""Exercise actual Telegram-shaped updates, SQLite, HTTP serialization and Excel readback."""
from datetime import datetime
from email import policy
from email.parser import BytesParser
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zoneinfo import ZoneInfo

import httpx
from openpyxl import load_workbook

from team_bot.app import Bot
from team_bot.clock import next_time, parse_when
from team_bot.delivery import Delivery
from team_bot.storage import Store, UserInput
from team_bot.telegram import Telegram
from team_bot.workflow import tick

TZ = ZoneInfo("Europe/Berlin")
OWNER, ANNA, IVAN, MARIA = 1001, 1011, 1012, 1013
BASE = int(datetime(2026, 12, 2, 8, 0, tzinfo=TZ).timestamp())


class FakeTelegram:
    """Only the transport is replaced. Validate callback sizes, edits and multipart files."""
    def __init__(self):
        self.chats, self.docs, self.acks, self.failures = {}, [], [], []
        self.next_mid = 100

    def respond(self, request):
        assert request.url.host == "api.telegram.org" and request.method == "POST"
        method = request.url.path.rsplit("/", 1)[1]
        if method == "sendDocument":
            mime = f'Content-Type: {request.headers["Content-Type"]}\r\n\r\n'.encode()
            form = BytesParser(policy=policy.default).parsebytes(mime + request.read())
            fields = {p.get_param("name", header="content-disposition"): p for p in form.iter_parts()}
            uid = int(fields["chat_id"].get_content())
            doc = fields["document"]
            assert doc.get_content_type().endswith("spreadsheetml.sheet")
            args = {"chat_id": uid, "caption": fields["caption"].get_payload(decode=True).decode("utf-8")}
        else:
            args = json.loads(request.content)
            uid = args.get("chat_id")
        for pos, (m, user, code, extra) in enumerate(self.failures):
            if m == method and user == uid:
                self.failures.pop(pos)
                return httpx.Response(code, json={"ok": False, "error_code": code, **extra})

        result = True
        if method == "sendDocument":
            self.docs.append((uid, doc.get_filename(), doc.get_payload(decode=True), args["caption"]))
        elif method == "answerCallbackQuery":
            self.acks.append(args)
        elif method in ("editMessageText", "sendMessage", "editMessageReplyMarkup"):
            messages = self.chats.setdefault(uid, {})
            if method == "sendMessage":
                self.next_mid += 1
                mid = self.next_mid
                messages[mid] = {}
            else:
                mid = args["message_id"]
                assert mid in messages, (method, mid, uid)
            messages[mid].update(args)
            for row in args.get("reply_markup", {}).get("inline_keyboard", []):
                for b in row:
                    assert 0 < len(b["callback_data"].encode()) <= 64
            if "text" in args:
                assert 0 < len(args["text"].encode("utf-16-le")) // 2 <= 4096
            result = {"message_id": mid, "chat": {"id": uid, "type": "private"}}
        else:
            raise AssertionError(method)
        return httpx.Response(200, json={"ok": True, "result": result})

    def buttons(self, uid):
        for mid, msg in reversed(list(self.chats.get(uid, {}).items())):
            for row in msg.get("reply_markup", {}).get("inline_keyboard", []):
                for b in row:
                    yield mid, b

    def find(self, uid, label):
        for mid, b in self.buttons(uid):
            if b["text"] == label:
                return mid, b["callback_data"]
        raise AssertionError(f"Missing {uid}: {label!r}; available: {[b['text'] for _, b in self.buttons(uid)]}")

    def texts(self, uid):
        return "\n".join(msg.get("text", "") for msg in self.chats.get(uid, {}).values())

    def since(self, message_id):
        return [(uid, msg) for uid, messages in self.chats.items()
                for mid, msg in messages.items() if mid > message_id]


class BotHarness(unittest.TestCase):
    start_in_russian = False

    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.path = Path(self.tmp.name) / "team.db"
        self.fake = FakeTelegram()
        self.api = Telegram("101:fake-token", transport=httpx.MockTransport(self.fake.respond))
        self.now, self.seq = BASE, 42000
        self.connect()
        self.msg(OWNER, "/start")
        if self.start_in_russian:
            self.click("🌐 Language")
            self.click("Русский")

    def connect(self):
        self.db = Store(self.path)
        self.db.bind_telegram(101, OWNER)
        self.bot = Bot(self.db, OWNER, TZ)
        self.delivery = Delivery(self.db, self.api, OWNER)

    def restart(self):
        self.db.conn.close()
        self.connect()

    def tearDown(self):
        self.db.conn.close()
        self.tmp.cleanup()
        self.api.close()

    def flush(self):
        for _ in range(1000):
            if not self.delivery.one(self.now):
                return
        self.fail("Outbox did not drain")

    def advance(self, seconds):
        self.now += seconds
        with self.db.conn:
            tick(self.db, self.bot.owner, self.now, TZ)
        self.flush()

    def update(self, item, flush=True):
        self.seq += 1
        packet = {"update_id": self.seq, **item}
        self.bot.handle(packet, self.now)
        if flush:
            self.flush()
        return packet

    def msg(self, uid, body):
        return self.update({"message": {"from": {"id": uid}, "chat": {"type": "private", "id": uid},
                                       "message_id": self.seq, "text": body}})

    def press(self, uid, mid, data, flush=True):
        return self.update({"callback_query": {"id": str(self.seq + 1), "from": {"id": uid}, "data": data,
                                               "message": {"message_id": mid, "chat": {"type": "private", "id": uid}}}},
                           flush=flush)

    def click(self, label, uid=OWNER, flush=True):
        mid, data = self.fake.find(uid, label)
        packet = self.press(uid, mid, data, flush)
        if flush:
            self.assertNotIn("show_alert", self.fake.acks[-1], (label, self.fake.acks[-1]))
        return packet

    def team(self, members, roles):
        self.msg(OWNER, "/admin")
        self.click("Участники команды")
        self.click("Добавить участников")
        self.msg(OWNER, "\n".join(f"{uid} {name}" for uid, name in members))
        self.click("‹ В меню")
        self.click("Должности команды")
        self.click("Добавить должность")
        self.msg(OWNER, "\n".join(roles))
        self.click("‹ В меню")

    def weekly(self, label, day, wall):
        self.click(label)
        self.click("Каждую неделю")
        self.click(day)
        self.msg(OWNER, wall)
        self.click("‹ В меню")

    def make_poll(self, slot_text="05.12.2026 | Утро"):
        self.click("Подготовить опрос")
        self.click("Подтвердить → К датам")
        self.click("Добавить даты или смены")
        self.msg(OWNER, slot_text)
        self.click("Далее → Рассылка")


class BotTest(BotHarness):
    start_in_russian = True

    def test_full_week_persists_restart_and_exports_correct_cells(self):
        for uid in (ANNA, IVAN, MARIA):
            self.msg(uid, "/start")
        self.team([(ANNA, "Анна"), (IVAN, "Иван"), (MARIA, "Мария")],
                  ["Оператор", "Звук", "Координатор", "Архивная"])
        self.click("Текст приглашения")
        self.click("Изменить текст")
        self.msg(OWNER, "Доброе утро, команда!")
        self.click("‹ В меню")
        self.weekly("Напомнить о подготовке", "Ср", "08:01")
        self.weekly("Время рассылки", "Ср", "08:02")
        self.click("Время проверки")
        self.click("Один раз, по дате")
        self.msg(OWNER, "02.12.2026 08:03")
        self.click("‹ В меню")
        self.restart()
        self.advance(60)
        self.assertIn("Пора подготовить", self.fake.texts(OWNER))
        self.click("Мои опросы")
        self.click("Подготовить опрос")
        self.click("Убрать должности")
        self.click("☐ Архивная")
        self.click("Убрать выбранные (1)")
        self.assertIn("Архивная", self.db.get("roles"))
        self.click("Подтвердить → К датам")
        self.click("Добавить даты или смены")
        self.msg(OWNER, "05.12.2026 | Утро\n05.12.2026 | Вечер\n06.12.2026")
        self.click("05.12.2026 · Сб · Вечер")
        self.click("☑ Звук")
        self.click("Готово")
        self.click("Далее → Рассылка")
        self.click("Запланировать рассылку")
        self.assertEqual(self.db.poll(1)["status"], "scheduled")
        self.restart()
        self.advance(59)
        self.assertNotIn("Доброе утро, команда!", self.fake.texts(ANNA))
        self.advance(1)
        self.assertIn("Доброе утро, команда!", self.fake.texts(ANNA))
        self.assertEqual(self.db.poll(1)["status"], "open")
        self.click("☐ Оператор", ANNA)
        self.click("☐ Звук", ANNA)
        self.click("Далее ›", ANNA)
        self.click("☐ 05.12.2026 · Сб · Утро", ANNA)
        self.restart()
        self.click("☐ 05.12.2026 · Сб · Вечер", ANNA)
        self.click("Далее ›", ANNA)
        self.click("☐ 05.12.2026 · Сб · Утро", ANNA)
        self.click("Далее ›", ANNA)
        self.advance(60)
        self.assertIn("Прошли опрос (1)\nАнна", self.fake.texts(OWNER))
        self.assertIn("Не прошли опрос (2)\nИван\nМария", self.fake.texts(OWNER))
        self.assertEqual(self.fake.docs, [])
        self.click("☐ Оператор", IVAN)
        self.click("Далее ›", IVAN)
        self.click("☐ 05.12.2026 · Сб · Утро", IVAN)
        self.click("☐ 05.12.2026 · Сб · Вечер", IVAN)
        self.click("Далее ›", IVAN)
        self.click("Далее ›", IVAN)  # blank preferences are allowed
        self.click("Далее ›", MARIA)
        packet = self.click("Далее ›", MARIA, flush=False)  # no available dates
        self.assertEqual(self.db.poll(1)["status"], "complete")
        self.restart()  # committed final answer, queued attachment still unsent
        self.bot.handle(packet, self.now)  # same update after reconnect
        self.flush()
        self.assertIn("Спасибо", self.fake.texts(MARIA))
        self.assertEqual(len(self.fake.docs), 1)
        uid, filename, data, _ = self.fake.docs[0]
        self.assertEqual(uid, OWNER)
        self.assertTrue(filename.endswith(".xlsx"))
        book = load_workbook(BytesIO(data))
        self.assertEqual(book.sheetnames, ["Расписание"])
        sheet = book.active
        self.assertEqual(sheet.max_column, 4)
        matrix = list(sheet.values)
        self.assertEqual(matrix[0][0], "05.12.2026 · Сб · Утро")
        self.assertEqual(matrix[1], ("Должность", "Физически могут присутствовать", "Желательно быть", "Кто будет по факту"))
        self.assertEqual(matrix[2], ("Оператор", "Анна, Иван", "Анна", None))
        self.assertEqual(matrix[3], ("Звук", "Анна", "Анна", None))
        self.assertEqual(matrix[4], ("Координатор", None, None, None))
        evening = next(i for i, r in enumerate(matrix) if r[0] == "05.12.2026 · Сб · Вечер")
        self.assertEqual(matrix[evening+2], ("Оператор", "Анна, Иван", None, None))
        self.assertEqual(matrix[evening+3], ("Координатор", None, None, None))
        self.assertEqual(matrix[-2][0], "Не могут участвовать")
        self.assertEqual(matrix[-1][0], "Мария")
        book.close()

    def test_2110_dispatch_2155_admin_only_checkpoint_then_late_reply(self):
        self.now = BASE + 13 * 3600  # 21:00 local time
        for uid in (ANNA, IVAN):
            self.msg(uid, "/start")
        self.team([(ANNA, "Анна"), (IVAN, "Иван")], ["Оператор"])
        self.click("Напомнить о подготовке")
        self.click("Один раз, по дате")
        self.msg(OWNER, "02.12.2026 21:55")
        self.click("‹ В меню")
        self.make_poll()
        self.click("Дата и время этой рассылки")
        self.msg(OWNER, "02.12.2026 21:10")
        self.click("Запланировать рассылку")
        mark = self.fake.next_mid
        self.advance(599)
        self.assertFalse(self.fake.since(mark))
        self.advance(1)
        invited = [uid for uid, msg in self.fake.since(mark) if "1 из 3" in msg["text"]]
        self.assertCountEqual(invited, [ANNA, IVAN])
        self.click("☐ Оператор", ANNA)
        self.click("Далее ›", ANNA)
        self.click("☐ 05.12.2026 · Сб · Утро", ANNA)
        self.click("Далее ›", ANNA)
        self.click("☐ 05.12.2026 · Сб · Утро", ANNA)
        self.click("Далее ›", ANNA)
        self.click("☐ Оператор", IVAN)
        self.click("Далее ›", IVAN)  # started but has not submitted

        self.msg(OWNER, "/admin")
        self.click("Время проверки")
        self.click("Опрос №1 · идёт сбор")
        self.msg(OWNER, "02.12.2026 21:55")
        self.assertEqual(self.db.poll(1)["send_at"], self.now)
        self.assertEqual(self.db.poll(1)["check_at"], self.now + 45 * 60)
        self.assertIsNone(self.db.get("rule_check"))
        mark = self.fake.next_mid
        self.advance(45 * 60 - 1)
        self.assertFalse(self.fake.since(mark))
        self.now += 1
        with self.db.conn:
            tick(self.db, OWNER, self.now, TZ)
            tick(self.db, OWNER, self.now, TZ)
        self.restart()  # status queued but not sent
        self.advance(0)
        self.advance(0)
        notices = self.fake.since(mark)
        self.assertEqual(len(notices), 1)
        uid, msg = notices[0]
        self.assertEqual(uid, OWNER)
        self.assertNotIn("reply_markup", msg)
        self.assertIn("02.12.2026 21:55 · опрос №1", msg["text"])
        self.assertIn("Прошли опрос (1)\nАнна", msg["text"])
        self.assertIn("Не прошли опрос (1)\nИван", msg["text"])
        self.assertFalse(self.fake.docs)
        self.assertEqual(self.db.one("SELECT COUNT(*) FROM polls")[0], 1)
        self.assertEqual(self.db.poll(1)["status"], "open")
        self.assertEqual([r["step"] for r in self.db.answers(1)], [4, 2])

        self.msg(IVAN, "/polls")
        self.click("Опрос №1 · продолжить", IVAN)
        self.click("Далее ›", IVAN)  # empty availability is a completed response
        self.assertEqual(self.db.poll(1)["status"], "complete")
        self.assertEqual(len(self.fake.docs), 1)
        uid, _, file, caption = self.fake.docs[0]
        self.assertEqual(uid, OWNER)
        self.assertIn("Опрос №1", caption)
        book = load_workbook(BytesIO(file))
        self.assertEqual(book.sheetnames, ["Расписание"])
        rows = list(book.active.values)
        self.assertIn(("Оператор", "Анна", "Анна", None), rows)
        self.assertEqual(rows[-1][0], "Иван")
        book.close()
        self.advance(7 * 86400)
        self.assertEqual(len(self.fake.docs), 1)
        self.assertEqual(self.db.one("SELECT COUNT(*) FROM polls")[0], 1)

    def test_monday_plan_wednesday_dispatch_early_completion_skips_thursday_check(self):
        self.now = BASE - 2 * 86400
        for uid in (ANNA, IVAN):
            self.msg(uid, "/start")
        self.team([(ANNA, "А"), (IVAN, "Б")], ["Камера"])
        self.weekly("Время рассылки", "Ср", "18:00")
        self.weekly("Время проверки", "Чт", "19:00")
        self.make_poll("05.12.2026\n06.12.2026")
        self.click("Запланировать рассылку")
        p = self.db.poll(1)
        self.assertEqual(p["send_at"], BASE + 10 * 3600)
        self.assertEqual(p["check_at"], BASE + 35 * 3600)
        before = self.fake.next_mid
        self.advance(p["send_at"] - self.now - 1)
        self.assertFalse(self.fake.since(before))
        self.restart()
        self.advance(1)
        for uid in (ANNA, IVAN):
            self.click("Далее ›", uid)
            self.click("Далее ›", uid)
        self.assertEqual(len(self.fake.docs), 1)  # same clock time as last answer
        self.assertEqual(self.db.poll(1)["status"], "complete")
        mark = self.fake.next_mid
        self.advance(p["check_at"] - self.now)
        self.advance(7 * 86400)
        self.assertFalse(self.fake.since(mark))
        self.assertEqual(len(self.fake.docs), 1)
        self.assertEqual(self.db.one("SELECT COUNT(*) FROM polls")[0], 1)

    def test_check_picker_targets_one_poll_and_keeps_defaults_separate(self):
        self.msg(ANNA, "/start")
        self.team([(ANNA, "А")], ["Звук"])
        self.make_poll()
        self.click("Разослать сейчас")
        self.msg(OWNER, "/admin")
        self.make_poll("12.12.2026")
        self.click("Дата и время этой рассылки")
        self.msg(OWNER, "02.12.2026 09:00")
        self.click("Запланировать рассылку")
        self.click("В меню")
        self.click("Время проверки")
        self.click("Правило для новых опросов")
        self.click("Каждую неделю")
        self.click("Чт")
        self.msg(OWNER, "19:00")
        self.click("‹ В меню")
        for target, stamp in (("Опрос №2 · запланирован", "02.12.2026 09:05"),
                              ("Опрос №1 · идёт сбор", "02.12.2026 08:05")):
            self.click("Время проверки")
            self.click(target)
            self.msg(OWNER, stamp)
            self.click("В меню")
        mark = self.fake.next_mid
        self.advance(300)
        self.assertEqual([m["text"].splitlines()[0] for _, m in self.fake.since(mark)],
                         ["Проверка ответов на 02.12.2026 08:05 · опрос №1"])
        self.assertEqual(self.db.poll(2)["status"], "scheduled")
        self.assertEqual(self.db.poll(2)["check_at"], BASE + 65 * 60)
        self.assertEqual(self.db.get("rule_check"), {"mode": "week", "day": 3, "time": "19:00"})

    def test_final_answer_retires_checkpoint_waiting_for_network_retry(self):
        self.msg(ANNA, "/start")
        self.team([(ANNA, "А")], ["Звук"])
        self.make_poll()
        self.click("Срок проверки этого опроса")
        self.msg(OWNER, "02.12.2026 08:01")
        self.click("Разослать сейчас")
        self.click("Далее ›", ANNA)
        self.fake.failures.append(("sendMessage", OWNER, 502, {}))
        self.advance(60)
        self.assertEqual(self.db.one("SELECT COUNT(*) FROM outbox WHERE kind='checkpoint'")[0], 1)
        self.click("Далее ›", ANNA)
        self.assertEqual(len(self.fake.docs), 1)
        self.assertFalse(self.db.one("SELECT 1 FROM outbox WHERE kind='checkpoint'"))
        self.restart()
        self.advance(30)
        self.assertNotIn("Проверка ответов на ", self.fake.texts(OWNER))
        self.assertEqual(len(self.fake.docs), 1)

    def test_old_preparation_button_opens_list_without_creating_a_draft(self):
        self.msg(ANNA, "/start")
        self.team([(ANNA, "А")], ["Звук"])
        self.make_poll()
        self.click("Разослать сейчас")
        mid = max(self.fake.chats[OWNER])
        self.press(OWNER, mid, "go:draft")  # keyboard sent by version 1
        self.assertEqual(self.db.one("SELECT COUNT(*) FROM polls")[0], 1)
        self.click("№1 · идёт сбор")
        self.assertEqual(self.db.poll(1)["status"], "open")


    def test_early_completion_skips_checkpoint_and_retries_report(self):
        self.msg(ANNA, "/start")
        self.team([(ANNA, "=1+2")], ["=Название"])
        self.make_poll()
        self.click("Срок проверки этого опроса")
        self.msg(OWNER, "02.12.2026 08:02")
        self.click("Разослать сейчас")
        self.click("☐ =Название", ANNA)
        self.click("Далее ›", ANNA)
        self.click("☐ 05.12.2026 · Сб · Утро", ANNA)
        self.click("Далее ›", ANNA)
        self.fake.failures.append(("sendDocument", OWNER, 429, {"parameters": {"retry_after": 10}}))
        self.click("Далее ›", ANNA)
        self.assertFalse(self.fake.docs)
        self.restart()
        self.advance(9)
        self.assertFalse(self.fake.docs)
        self.advance(1)
        self.assertEqual(len(self.fake.docs), 1)
        book = load_workbook(BytesIO(self.fake.docs[0][2]))
        self.assertEqual(book.active["A3"].data_type, "s")
        self.assertEqual(book.active["B3"].value, "=1+2")
        self.assertEqual(book.active["B3"].data_type, "s")
        book.close()
        self.advance(3600)
        self.assertNotIn("Проверка ответов на ", self.fake.texts(OWNER))

    def test_unstarted_and_blocked_members_can_join_an_open_poll(self):
        self.msg(ANNA, "/start")
        self.msg(IVAN, "/start")
        self.team([(ANNA, "А"), (IVAN, "Б"), (MARIA, "В")], ["Звук"])
        self.fake.failures.append(("sendMessage", IVAN, 403, {"description": "Forbidden: bot was blocked"}))
        self.make_poll()
        self.click("Разослать сейчас")
        self.assertIn("не доставил приглашение: Б", self.fake.texts(OWNER))
        self.assertIn("Ещё не открыли", self.fake.texts(OWNER))
        self.msg(IVAN, "/start")
        self.msg(MARIA, "/start")
        for uid in (ANNA, IVAN, MARIA):
            self.click("Далее ›", uid)
            self.click("Далее ›", uid)
        self.assertEqual(len(self.fake.docs), 1)
        self.assertIn("Получено ответов: 3", self.fake.docs[0][3])

    def test_default_lists_and_overlapping_polls_are_independent(self):
        self.msg(ANNA, "/start")
        self.msg(IVAN, "/start")
        self.team([(ANNA, "А"), (IVAN, "Б")], ["Звук", "Камера"])
        self.make_poll()
        self.click("Разослать сейчас")
        self.msg(OWNER, "/admin")
        self.click("Должности команды")
        self.click("Убрать должности")
        self.click("☐ Камера")
        self.click("Убрать выбранные (1)")
        self.click("‹ В меню")
        self.click("Участники команды")
        self.click("Убрать участников")
        self.click("☐ Б")
        self.click("Убрать выбранные (1)")
        self.click("‹ В меню")
        self.make_poll("10.12.2026")
        self.click("Разослать сейчас")
        self.assertEqual(self.db.poll(1)["spec"]["roles"], ["Звук", "Камера"])
        self.assertEqual(self.db.poll(2)["spec"]["roles"], ["Звук"])
        self.assertEqual(len(self.db.answers(1)), 2)
        self.assertEqual(len(self.db.answers(2)), 1)
        self.msg(ANNA, "/polls")
        self.click("Опрос №2 · продолжить", ANNA)
        self.click("Далее ›", ANNA)
        self.click("Далее ›", ANNA)
        self.assertEqual(self.db.poll(2)["status"], "complete")
        self.assertEqual(self.db.poll(1)["status"], "open")

    def test_access_validation_and_old_buttons(self):
        self.msg(777, "/id")
        self.assertIn("777", self.fake.texts(777))
        self.msg(777, "/admin")
        self.assertNotIn("Подготовить опрос", self.fake.texts(777))
        mid, data = self.fake.find(OWNER, "Участники команды")
        self.press(777, 100, data)
        self.assertIn("администратору", self.fake.acks[-1]["text"])
        self.press(OWNER, mid, data)
        self.press(OWNER, mid, data)
        self.assertIn("обновилось", self.fake.acks[-1]["text"])
        self.click("Добавить участников")
        self.msg(OWNER, "123 Первое имя\nошибка")
        self.assertFalse(self.db.members())
        self.msg(OWNER, "123 Первое имя")
        self.assertEqual(self.db.members()[0]["uid"], 123)
        self.update({"message": {"from": {"id": OWNER}, "chat": {"type": "group", "id": -100},
                                 "message_id": 15, "text": "/admin"}})
        self.assertNotIn(-100, self.fake.chats)

    def test_selection_pagination_and_back(self):
        self.msg(ANNA, "/start")
        self.team([(ANNA, "Участник")], [f"Позиция {i:02}" for i in range(1, 12)])
        self.make_poll("05.12.2026 | Утро\n05.12.2026 | Вечер")
        self.click("Разослать сейчас")
        self.click("2/2 ›", ANNA)
        self.click("☐ Позиция 11", ANNA)
        self.click("Далее ›", ANNA)
        self.click("☐ 05.12.2026 · Сб · Утро", ANNA)
        self.click("☐ 05.12.2026 · Сб · Вечер", ANNA)
        self.click("Далее ›", ANNA)
        self.click("☐ 05.12.2026 · Сб · Утро", ANNA)
        self.click("‹ Назад", ANNA)
        self.click("☑ 05.12.2026 · Сб · Утро", ANNA)
        self.click("Далее ›", ANNA)
        self.click("Далее ›", ANNA)
        ans = self.db.answers(1)[0]
        self.assertEqual(json.loads(ans["roles"]), [10])
        self.assertEqual(json.loads(ans["available"]), [1])
        self.assertEqual(json.loads(ans["desired"]), [])

    def test_never_started_distinguished_from_unavailable(self):
        self.msg(ANNA, "/start")
        self.team([(ANNA, "Ответила"), (IVAN, "Не подключён")], ["Звук"])
        self.make_poll()
        self.click("Срок проверки этого опроса")
        self.msg(OWNER, "02.12.2026 08:01")
        self.click("Разослать сейчас")
        self.click("Далее ›", ANNA)
        self.click("Далее ›", ANNA)
        self.assertEqual(self.db.poll(1)["status"], "open")
        self.advance(60)
        self.assertIn("Не прошли опрос (1)\nНе подключён — ожидает /start", self.fake.texts(OWNER))
        self.assertFalse(self.fake.docs)
        self.msg(IVAN, "/start")
        self.click("☐ Звук", IVAN)
        self.click("Далее ›", IVAN)
        self.click("☐ 05.12.2026 · Сб · Утро", IVAN)
        self.click("Далее ›", IVAN)
        self.click("Далее ›", IVAN)
        self.assertEqual(len(self.fake.docs), 1)
        book = load_workbook(BytesIO(self.fake.docs[0][2]))
        names = [r[0] for r in book.active.values]
        self.assertIn("Ответила", names)
        self.assertNotIn("Не подключён", names)
        book.close()

    def test_delayed_delivery_survives_restart(self):
        self.msg(ANNA, "/start")
        self.team([(ANNA, "А")], ["Звук"])
        self.make_poll()
        self.fake.failures.append(("sendMessage", ANNA, 502, {}))
        self.click("Разослать сейчас")
        self.assertEqual(self.db.answers(1)[0]["delivery"], "queued")
        self.restart()
        self.advance(3)
        self.assertEqual(self.db.answers(1)[0]["delivery"], "sent")
        self.assertEqual(self.fake.texts(ANNA).count("1 из 3"), 1)

    def test_reschedule_per_poll(self):
        self.msg(ANNA, "/start")
        self.team([(ANNA, "А")], ["Камера"])
        self.make_poll()
        self.click("Дата и время этой рассылки")
        self.msg(OWNER, "02.12.2026 08:04")
        self.click("Срок проверки этого опроса")
        self.msg(OWNER, "02.12.2026 08:06")
        self.click("Запланировать рассылку")
        self.click("Дата и время этой рассылки")
        self.msg(OWNER, "02.12.2026 08:05")
        self.advance(240)
        self.assertEqual(self.db.poll(1)["status"], "scheduled")
        self.advance(60)
        self.assertEqual(self.db.poll(1)["status"], "open")
        self.msg(OWNER, "/admin")
        self.click("Мои опросы")
        self.click("№1 · идёт сбор")
        self.click("Срок проверки этого опроса")
        self.msg(OWNER, "02.12.2026 08:08")
        self.advance(120)
        self.assertNotIn("Проверка ответов на ", self.fake.texts(OWNER))
        self.advance(60)
        self.assertIn("Проверка ответов на ", self.fake.texts(OWNER))


    def test_draft_only_changes_and_invalid_checkpoint_are_recoverable(self):
        self.msg(ANNA, "/start")
        self.team([(ANNA, "А")], ["Камера"])
        self.click("Время проверки")
        self.click("Один раз, по дате")
        self.msg(OWNER, "02.12.2026 08:04")
        self.click("‹ В меню")
        self.click("Подготовить опрос")
        self.click("Добавить должность")
        self.msg(OWNER, "Свет")
        self.click("Подтвердить → К датам")
        self.click("Добавить даты или смены")
        self.msg(OWNER, "05.12.2026 | Утро\n05.12.2026 | Вечер")
        self.click("05.12.2026 · Сб · Вечер")
        self.click("Убрать эту дату / смену")
        self.click("Далее → Рассылка")
        self.click("Дата и время этой рассылки")
        self.msg(OWNER, "02.12.2026 08:05")
        self.press(OWNER, *self.fake.find(OWNER, "Запланировать рассылку"))
        self.assertIn("позже рассылки", self.fake.acks[-1]["text"])
        self.assertEqual(self.db.poll(1)["status"], "draft")
        self.click("Срок проверки этого опроса")
        self.msg(OWNER, "02.12.2026 08:06")
        self.click("Запланировать рассылку")
        self.assertEqual(self.db.poll(1)["status"], "scheduled")
        self.assertEqual(self.db.get("roles"), ["Камера"])
        self.assertEqual(self.db.poll(1)["spec"]["slots"], [{"date": "2026-12-05", "label": "Утро",
                                                           "roles": ["Камера", "Свет"]}])


    def test_administrator_can_answer_as_a_member_and_download_again(self):
        self.team([(OWNER, "Руководитель")], ["Оператор"])
        self.make_poll()
        self.click("Разослать сейчас")
        self.click("☐ Оператор")
        self.click("Далее ›")
        self.click("Далее ›")
        self.assertEqual(len(self.fake.docs), 1)
        self.restart()
        self.msg(OWNER, "/admin")
        self.click("Мои опросы")
        self.click("№1 · завершён")
        self.click("Получить Excel ещё раз")
        self.assertEqual(len(self.fake.docs), 2)
        sheet = load_workbook(BytesIO(self.fake.docs[-1][2])).active
        self.assertEqual(list(sheet.values)[-1][0], "Руководитель")


    def test_switch_bot_and_owner_mid_poll_preserves_answers_and_waits_for_new_owner(self):
        for uid in (ANNA, IVAN):
            self.msg(uid, "/start")
        self.team([(ANNA, "Анна"), (IVAN, "Иван")], ["Оператор"])
        self.make_poll()
        self.click("Разослать сейчас")
        self.click("☐ Оператор", ANNA)
        self.click("Далее ›", ANNA)
        self.click("☐ 05.12.2026 · Сб · Утро", ANNA)
        self.click("Далее ›", ANNA)
        self.click("☐ 05.12.2026 · Сб · Утро", ANNA)
        self.click("Далее ›", ANNA)
        self.click("☐ Оператор", IVAN)
        self.click("Далее ›", IVAN)
        snapshot = self.db.poll(1)
        with self.db.conn:
            self.db.message(OWNER, "Прежнее меню", edit=123456)
            self.db.ack(IVAN, "callback-old")
            self.db.set("pause_api", self.now + 9999)
        self.assertGreater(self.bot.offset(self.now), 40000)
        self.api.close()
        self.fake = FakeTelegram()
        self.api = Telegram("202:different-bot", transport=httpx.MockTransport(self.fake.respond))
        self.db.bind_telegram(202, MARIA)
        self.bot, self.delivery = Bot(self.db, MARIA, TZ), Delivery(self.db, self.api, MARIA)
        self.seq = 0  # The new bot's first update can have a much lower number.
        self.assertEqual(self.bot.offset(self.now), 0)
        self.assertEqual(self.db.poll(1), snapshot)
        self.assertEqual([r["connected"] for r in self.db.members()], [0, 0])
        self.assertEqual(self.db.get("roles"), ["Оператор"])
        self.assertEqual([r["roles"] for r in self.db.answers(1)], ["[0]", "[0]"])
        self.assertEqual([r["step"] for r in self.db.answers(1)], [4, 2])
        self.flush()
        self.assertFalse(self.fake.chats or self.fake.acks)
        self.msg(IVAN, "/start")
        self.assertIn("физически", self.fake.texts(IVAN))
        self.click("Далее ›", IVAN)
        self.assertEqual(self.db.poll(1)["status"], "complete")
        self.assertFalse(self.fake.docs)
        self.msg(OWNER, "/admin")
        self.assertNotIn("Меню администратора", self.fake.texts(OWNER))
        self.msg(MARIA, "/start")
        self.assertIn("Меню администратора", self.fake.texts(MARIA))
        self.assertEqual([d[0] for d in self.fake.docs], [MARIA])
        book = load_workbook(BytesIO(self.fake.docs[0][2]))
        self.assertIn(("Оператор", "Анна", "Анна", None), list(book.active.values))
        self.assertEqual(list(book.active.values)[-1][0], "Иван")
        book.close()

    def test_transfer_admin_only_preserves_participants_and_routes_pending_checkpoint(self):
        self.msg(ANNA, "/start")
        self.team([(ANNA, "Анна"), (OWNER, "Участник")], ["Оператор"])
        self.make_poll()
        self.click("Срок проверки этого опроса")
        self.msg(OWNER, "02.12.2026 08:02")
        self.click("Разослать сейчас")
        self.click("Далее ›", ANNA)
        self.click("Далее ›", ANNA)
        mid, button = self.fake.find(OWNER, "Кто ответил")
        self.now += 120
        with self.db.conn:
            # Simulate an existing 1.1 database and its untyped private menu.
            self.db.run("DELETE FROM settings WHERE key IN ('telegram_bot_id','telegram_admin_id')")
            self.db.message(OWNER, "Конфиденциальное старое меню")
            self.db.notice(OWNER, "Ожидающее уведомление")
            tick(self.db, OWNER, self.now, TZ)
        offset = self.bot.offset(self.now)
        self.db.bind_telegram(101, MARIA, legacy_bot=101)
        self.bot, self.delivery = Bot(self.db, MARIA, TZ), Delivery(self.db, self.api, MARIA)
        self.assertEqual(self.bot.offset(self.now), offset)
        self.assertTrue(all(r["connected"] for r in self.db.members()))
        self.assertFalse(self.delivery.one(self.now))
        before = self.fake.next_mid
        self.press(OWNER, mid, button)
        self.assertIn("доступно администратору", self.fake.acks[-1]["text"])
        self.msg(MARIA, "/admin")
        self.assertIn("Не прошли опрос (1)\nУчастник", self.fake.texts(MARIA))
        self.assertIn("Прошли опрос (1)\nАнна", self.fake.texts(MARIA))
        self.assertIn("Ожидающее уведомление", self.fake.texts(MARIA))
        self.assertFalse(any(uid == OWNER for uid, _ in self.fake.since(before)))
        self.assertNotIn("Конфиденциальное", self.fake.texts(MARIA))
        self.click("Далее ›", OWNER)
        self.click("Далее ›", OWNER)
        self.assertEqual(self.db.one("SELECT count(*) FROM polls")[0], 1)
        self.assertEqual([d[0] for d in self.fake.docs], [MARIA])

    def test_handoff_keeps_member_messages_and_discards_unseen_legacy_admin_menu(self):
        self.team([(OWNER, "Участник")], ["Оператор"])
        self.make_poll()
        self.click("Разослать сейчас")
        with self.db.conn:
            self.db.run("DELETE FROM settings WHERE key IN ('telegram_bot_id','telegram_admin_id')")
            self.db.message(OWNER, "Старый список команды")
        self.db.bind_telegram(101, OWNER, legacy_bot=101)
        with self.db.conn:
            self.bot.message(OWNER, "/admin", self.now)
            self.bot.message(OWNER, "/polls", self.now)
        self.db.bind_telegram(101, MARIA)
        self.bot, self.delivery = Bot(self.db, MARIA, TZ), Delivery(self.db, self.api, MARIA)
        mark = self.fake.next_mid
        self.flush()
        self.assertEqual([(uid, msg["text"]) for uid, msg in self.fake.since(mark)],
                         [(OWNER, "Ваши открытые опросы")])

    def test_pending_excel_is_kept_when_admin_is_temporarily_zero_or_blocks_bot(self):
        self.msg(ANNA, "/start")
        self.team([(ANNA, "Анна")], ["Координатор"])
        self.make_poll()
        self.click("Разослать сейчас")
        self.click("Далее ›", ANNA)
        self.db.bind_telegram(101, 0)
        self.bot, self.delivery = Bot(self.db, 0, TZ), Delivery(self.db, self.api, 0)
        self.click("Далее ›", ANNA)
        self.assertFalse(self.fake.docs)
        self.db.bind_telegram(101, MARIA)
        self.bot, self.delivery = Bot(self.db, MARIA, TZ), Delivery(self.db, self.api, MARIA)
        self.fake.failures.append(("sendDocument", MARIA, 403, {"description": "Forbidden: bot was blocked"}))
        self.msg(MARIA, "/start")
        self.assertFalse(self.fake.docs)
        self.assertIsNotNone(self.db.one("SELECT 1 FROM outbox WHERE kind='report'"))
        self.msg(MARIA, "/start")
        self.assertEqual([d[0] for d in self.fake.docs], [MARIA])


class TimeTest(unittest.TestCase):
    def test_local_week_and_one_off(self):
        rule = {"mode": "week", "day": 2, "time": "08:00"}
        self.assertEqual(next_time(rule, BASE - 1, TZ), BASE)
        self.assertEqual(next_time(rule, BASE, TZ), BASE + 7 * 86400)
        self.assertEqual(next_time({"mode": "once", "at": BASE}, BASE, TZ), None)
        with self.assertRaises(UserInput):
            parse_when("31.02.2027 12:00", BASE, TZ)

    def test_skipped_and_repeated_hour(self):
        tz = ZoneInfo("Europe/Berlin")
        before = int(datetime(2026, 3, 28, 12, tzinfo=tz).timestamp())
        with self.assertRaises(UserInput):
            parse_when("29.03.2026 02:20", before, tz)
        rule = {"mode": "week", "day": 6, "time": "02:20"}
        stamp = next_time(rule, before, tz)
        self.assertEqual(datetime.fromtimestamp(stamp, tz).strftime("%d %H:%M"), "29 03:00")
        before = int(datetime(2026, 10, 24, 12, tzinfo=tz).timestamp())
        first = next_time(rule, before, tz)
        later = next_time(rule, first, tz)
        self.assertGreater(later - first, 6 * 86400)
