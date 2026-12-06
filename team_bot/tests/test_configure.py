"""Configuration changes are local, validated and preserve a working .env on failure."""
from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from team_bot import configure as setup
from team_bot.config import config


class ConfigureTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / ".env"

    def dialog(self, token, replies, verify="example_bot"):
        output = StringIO()
        with patch.object(setup, "getpass", return_value=token), patch("builtins.input", side_effect=replies), \
                patch.object(setup, "verify_bot", return_value=verify) as lookup, redirect_stdout(output):
            setup.configure(self.path)
        return output.getvalue(), lookup.call_args_list

    def test_clean_install_and_independent_changes(self):
        token = "234:local-test"
        output, lookup = self.dialog(token, ["17", ""])
        self.assertIn("@example_bot", output)
        self.assertNotIn(token, output)
        self.assertEqual(len(lookup), 1)
        self.assertEqual(setup.fields(self.path.read_text()), {"BOT_TOKEN": token, "ADMIN_ID": "17", "BOT_TZ": "UTC"})
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        with patch.dict(os.environ, {"BOT_TOKEN": token, "ADMIN_ID": "17"}, clear=True):
            self.assertEqual(config()[1:3], (17, setup.time_zone("UTC")))
        _, lookup = self.dialog("", ["540", "Europe/Berlin"])
        self.assertFalse(lookup)
        self.assertEqual(setup.fields(self.path.read_text())["BOT_TOKEN"], token)
        output, lookup = self.dialog("345:different-bot", ["", ""])
        self.assertEqual(len(lookup), 1)
        self.assertNotIn("different-bot", output)
        self.assertEqual(setup.fields(self.path.read_text()), {"BOT_TOKEN": "345:different-bot", "ADMIN_ID": "540",
                                                               "BOT_TZ": "Europe/Berlin", "LEGACY_BOT_ID": "234"})
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_required_credentials_fail_before_startup(self):
        for env, field in (
            ({"ADMIN_ID": "17"}, "BOT_TOKEN"),
            ({"BOT_TOKEN": "44:test"}, "ADMIN_ID"),
            ({"BOT_TOKEN": "44:test", "ADMIN_ID": ""}, "ADMIN_ID"),
            ({"BOT_TOKEN": "44:test", "ADMIN_ID": "0"}, "ADMIN_ID"),
            ({"BOT_TOKEN": "44:test", "ADMIN_ID": str(2**52)}, "ADMIN_ID"),
        ):
            with self.subTest(field=field), patch.dict(os.environ, env, clear=True):
                with self.assertRaisesRegex(ValueError, field):
                    config()

    def test_legacy_dotenv_simultaneous_changes_keep_other_settings(self):
        self.path.write_text("# Team settings\nexport BOT_TOKEN = '234:previous'\nADMIN_ID=17\n"
                             'BOT_TZ="Asia/Tokyo" # Local time\nCUSTOM_PATH="/data/custom value"\n')
        output, _ = self.dialog("345:next", ["18", ""])
        current = self.path.read_text()
        self.assertIn('CUSTOM_PATH="/data/custom value"', current)
        self.assertIn("# Team settings", current)
        self.assertNotIn("previous", current)
        self.assertNotIn("345:next", output)
        self.assertEqual(setup.fields(current), {"BOT_TOKEN": "345:next", "ADMIN_ID": "18",
                                                 "BOT_TZ": "Asia/Tokyo", "LEGACY_BOT_ID": "234"})

    def test_invalid_values_cancel_before_replacing_dotenv(self):
        original = "BOT_TOKEN=234:valid\nADMIN_ID=50\nBOT_TZ=UTC\n"
        self.path.write_text(original)
        for token, replies in [("", ["wrong"]), ("", ["-1"]), ("", ["234"]), ("", ["1", "Missing/Zone"]),
                               ("invalid-token", [])]:
            with self.subTest(token=token, replies=replies), self.assertRaises(ValueError):
                self.dialog(token, replies)
            self.assertEqual(self.path.read_text(), original)
        with patch.object(setup, "getpass", return_value="345:failed"), patch.object(setup, "verify_bot",
                side_effect=ValueError("Telegram отклонил токен")), self.assertRaises(ValueError):
            setup.configure(self.path)
        self.assertEqual(self.path.read_text(), original)
        with self.assertRaisesRegex(ValueError, "changed"):
            setup.save(self.path, original + "change", "stale settings")
        self.assertEqual(self.path.read_text(), original)

    def test_botfather_token_is_checked_only_with_telegram_and_errors_hide_secret(self):
        token = "234:local-verification"
        with patch.object(setup, "HTTPSConnection") as connect:
            server = connect.return_value
            reply = server.getresponse.return_value
            reply.status = 200
            reply.read.return_value = json.dumps({"ok": True, "result": {"is_bot": True, "id": 234, "username": "ready_bot"}}).encode()
            self.assertEqual(setup.verify_bot(token), "ready_bot")
            connect.assert_called_once_with("api.telegram.org", timeout=12)
            server.request.assert_called_once_with("POST", f"/bot{token}/getMe", body=b"")
            for status in (302, 401, 404, 503):
                reply.status = status
                with self.subTest(status=status), self.assertRaises(ValueError) as rejected:
                    setup.verify_bot(token)
                self.assertNotIn(token, str(rejected.exception))
            server.request.side_effect = OSError("unreachable " + token)
            with self.assertRaises(ValueError) as offline:
                setup.verify_bot(token)
            self.assertNotIn(token, str(offline.exception))
