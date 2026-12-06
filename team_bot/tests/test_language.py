"""Exercises both languages through the same Telegram buttons, scheduling jobs and XLSX export."""
from io import BytesIO, StringIO
import json
from contextlib import redirect_stdout
from pathlib import Path
import re
from string import Formatter
from unittest.mock import patch

from openpyxl import load_workbook

from team_bot import configure
from team_bot.i18n import EN, RU
from team_bot.strings import MESSAGES
from team_bot.workflow import status_pages, tick

from test_bot import ANNA, IVAN, OWNER, TZ, BotHarness


class LanguageTest(BotHarness):
    def members_and_roles(self, role="Operator"):
        self.click("Team members")
        self.click("Add members")
        self.msg(OWNER, f"{ANNA} Alex\n{IVAN} Sam")
        self.click("‹ Main menu")
        self.click("Team roles")
        self.click("Add a role")
        self.msg(OWNER, role)
        self.click("‹ Main menu")

    def draft(self):
        self.click("Prepare a survey")
        self.click("Confirm → Dates")
        self.click("Add dates or shifts")
        self.msg(OWNER, "2026-12-05 | Morning\n2026-12-05 | Evening")
        self.click("Next → Send options")

    def test_default_permissions_round_trip_and_restart(self):
        self.assertEqual(self.db.locale, EN)
        self.assertIn("Admin menu", self.fake.texts(OWNER))
        self.update({"message": {"message_id": 11, "text": "/help", "from": {"id": ANNA, "language_code": "ru"},
                                 "chat": {"id": ANNA, "type": "private"}}})
        self.assertIn("resume a survey", self.fake.texts(ANNA))
        self.msg(ANNA, "/id")
        self.assertIn(f"Your Telegram ID: {ANNA}", self.fake.texts(ANNA))
        self.click("🌐 Language")
        mid, data = self.fake.find(OWNER, "Русский")
        self.press(ANNA, mid, data)
        self.assertIn("team administrator", self.fake.acks[-1]["text"])
        self.assertEqual(self.db.locale, EN)
        self.click("Русский")
        self.assertIn("Меню администратора", self.fake.texts(OWNER))
        self.restart()
        self.msg(ANNA, "/help")
        self.assertIn("продолжить опрос", self.fake.texts(ANNA))
        self.msg(OWNER, "/admin")
        self.click("🌐 Язык")
        self.fake.find(OWNER, "✓ Русский")
        self.click("English")
        self.press(OWNER, mid, data)  # an obsolete settings keyboard cannot undo the change
        self.assertIn("updated", self.fake.acks[-1]["text"])
        self.restart()
        self.assertEqual(self.db.locale, EN)

    def test_english_scheduled_poll_checkpoint_excel(self):
        self.members_and_roles()
        for uid in (ANNA, IVAN):
            self.msg(uid, "/start")
        self.click("Preparation reminder")
        self.click("Every week")
        self.click("Wed")
        self.msg(OWNER, "08:01")
        self.click("‹ Main menu")
        self.draft()
        self.click("Send time for this survey")
        self.msg(OWNER, "2026-12-02 08:02")
        self.click("Check time for this survey")
        self.msg(OWNER, "2026-12-02 08:03")
        self.click("Schedule survey")
        self.advance(60)
        self.assertIn("prepare the team schedule", self.fake.texts(OWNER))
        self.advance(60)
        self.assertIn("Hello! Please help", self.fake.texts(ANNA))
        self.click("☐ Operator", ANNA)
        self.click("Next ›", ANNA)
        self.click("☐ 2026-12-05 · Sat · Morning", ANNA)
        self.click("☐ 2026-12-05 · Sat · Evening", ANNA)
        self.click("Next ›", ANNA)
        self.click("☐ 2026-12-05 · Sat · Morning", ANNA)
        self.click("Next ›", ANNA)
        self.advance(60)
        self.assertIn("Responded (1)\nAlex", self.fake.texts(OWNER))
        self.assertIn("No response yet (1)\nSam", self.fake.texts(OWNER))
        self.assertFalse(self.fake.docs)
        self.click("Next ›", IVAN)
        self.click("Next ›", IVAN)
        self.assertIn("Thank you!", self.fake.texts(IVAN))
        owner, name, content, caption = self.fake.docs[0]
        self.assertEqual((owner, name), (OWNER, "schedule_2026-12-05_1.xlsx"))
        self.assertIn("Survey #1 is complete", caption)
        book = load_workbook(BytesIO(content))
        self.assertEqual(book.sheetnames, ["Schedule"])
        self.assertEqual(book.properties.title, "Team schedule · survey 1")
        rows = list(book.active.values)
        self.assertEqual(rows[1], ("Role", "Available to attend", "Prefer this shift", "Final assignment"))
        self.assertIn(("Operator", "Alex", "Alex", None), rows)
        self.assertIn(("Operator", "Alex", None, None), rows)
        self.assertEqual([r[0] for r in rows[-2:]], ["Unable to attend", "Sam"])
        book.close()
        for uid in (ANNA, IVAN, OWNER):
            self.assertNotRegex(self.fake.texts(uid), r"[А-Яа-яЁё]")
            self.assertNotRegex(" ".join(b["text"] for _, b in self.fake.buttons(uid)), r"[А-Яа-яЁё]")
        self.assertEqual(self.db.one("SELECT count(*) FROM polls")[0], 1)

    def test_switch_mid_poll_old_buttons_custom_invitations_and_pending_status(self):
        self.members_and_roles("button.next")
        self.msg(ANNA, "/start")
        self.click("Invitation text")
        self.click("Edit text")
        self.msg(OWNER, "Join us, {team}!")
        self.click("‹ Main menu")
        self.click("🌐 Language")
        self.click("Русский")
        self.click("Текст приглашения")
        self.click("Изменить текст")
        self.msg(OWNER, "Наша команда {team}!")
        self.click("‹ В меню")
        self.click("🌐 Язык")
        self.click("English")
        self.draft()
        self.click("Check time for this survey")
        self.msg(OWNER, "2026-12-02 08:01")
        self.click("Send now")
        self.assertIn("Join us, {team}!", self.fake.texts(ANNA))
        self.click("☐ button.next", ANNA)
        self.click("Next ›", ANNA)
        next_mid, next_data = self.fake.find(ANNA, "Next ›")
        self.msg(OWNER, "/admin")
        self.click("🌐 Language")
        self.now += 60
        with self.db.conn:
            tick(self.db, OWNER, self.now, TZ)
        self.assertIsNotNone(self.db.one("SELECT id FROM outbox WHERE kind='checkpoint'"))
        self.click("Русский")  # checkpoint was queued in English, delivered after this callback
        self.assertIn("Не прошли опрос (2)", self.fake.texts(OWNER))
        self.assertNotIn("Response check at", self.fake.texts(OWNER))
        self.click("Текст приглашения")
        self.click("Изменить текст")
        self.msg(OWNER, "Приглашение для следующей недели")
        self.msg(IVAN, "/start")
        self.assertIn("Наша команда {team}!", self.fake.texts(IVAN))
        self.assertNotIn("следующей недели", self.fake.texts(IVAN))
        self.press(ANNA, next_mid, next_data)
        self.assertIn("Спасибо! Ответы приняты", self.fake.texts(ANNA))
        self.click("Далее ›", IVAN)
        self.click("Далее ›", IVAN)
        self.assertTrue(self.fake.docs[0][1].startswith("raspisanie_"))
        self.msg(OWNER, "/admin")
        self.click("🌐 Язык")
        self.click("English")
        self.click("My surveys")
        self.click("#1 · complete")
        self.click("Get Excel again")
        book = load_workbook(BytesIO(self.fake.docs[-1][2]))
        self.assertEqual(book.sheetnames, ["Schedule"])
        self.assertIn("button.next", [r[0] for r in book.active.values])
        book.close()

    def test_validation_setup_and_large_status_pages_in_both_languages(self):
        self.click("Team members")
        self.click("Add members")
        self.msg(OWNER, "incorrect")
        self.assertIn("numeric Telegram ID", self.fake.texts(OWNER))
        self.msg(OWNER, "/admin")
        self.click("🌐 Language")
        self.click("Русский")
        self.click("Должности команды")
        self.click("Добавить должность")
        self.msg(OWNER, "X" * 75)
        self.assertIn("Название должности", self.fake.texts(OWNER))
        for locale, expected in ((EN, "Settings saved"), (RU, "Настройки сохранены")):
            output = StringIO()
            with patch.object(configure, "getpass", return_value="55:fake"), patch.object(configure, "verify_bot",
                    return_value="test_bot"), patch("builtins.input", side_effect=["100", ""]), redirect_stdout(output):
                configure.configure(Path(self.tmp.name) / ("env-" + locale.code), locale)
            self.assertIn(expected, output.getvalue())
        names = [f"Member-{i:04d}-" + "🐝" * 25 for i in range(180)]
        with self.db.conn:
            self.db.run("INSERT INTO polls(status,spec,created) VALUES ('open','{}',0)")
            self.db.conn.executemany("INSERT INTO answers(poll,uid,name,delivery) VALUES (1,?,?,'waiting')",
                                     enumerate(names, 10000))
        pages = list(status_pages(self.db, 1))
        self.assertGreater(len(pages), 2)
        seen = []
        for page in pages:
            for text in page.values():
                self.assertLessEqual(len(text.encode("utf-16-le")) // 2, 3600)
            row_ids = re.findall(r"Member-\d+", page["en"])
            self.assertEqual(row_ids, re.findall(r"Member-\d+", page["ru"]))
            seen.extend(row_ids)
        self.assertEqual(len(set(seen)), len(names))
        for key, (english, russian) in MESSAGES.items():
            with self.subTest(key=key):
                self.assertTrue(english.strip() and russian.strip())
                self.assertNotRegex(english, r"[А-Яа-яЁё]")
                fields = lambda value: sorted(k for _, k, _, _ in Formatter().parse(value) if k)
                self.assertEqual(fields(english), fields(russian))
