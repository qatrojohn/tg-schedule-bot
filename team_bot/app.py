from .admin import Admin
from .participants import inbox, participant_click
from .storage import UserInput
from .workflow import on_start


class Bot:
    def __init__(self, db, owner, tz):
        self.db, self.owner, self.tz = db, owner, tz

    def offset(self, now):
        last = self.db.get("last_update_time", 0)
        # Telegram can choose a new random update_id after a week of inactivity.
        return self.db.get("offset", 0) if now - last < 7 * 86400 else 0

    def handle(self, update, now):
        db = self.db
        update_id = update["update_id"]
        cb = update.get("callback_query")
        msg = (cb.get("message") if cb else update.get("message")) or {}
        sender = (cb or msg).get("from", {}).get("id")
        chat = msg.get("chat", {})
        with db.conn:
            db.run("BEGIN IMMEDIATE")
            if update_id < self.offset(now):
                return
            if sender and chat.get("type") == "private" and chat.get("id") == sender:
                if sender == self.owner:
                    db.run("INSERT OR IGNORE INTO contacts VALUES (?)", (sender,))
                admin_callback = bool(sender == self.owner and cb and not cb.get("data", "").startswith(("p:", "in:")))
                db.run("SAVEPOINT incoming")
                try:
                    if cb:
                        self.callback(sender, cb.get("data", ""), msg["message_id"], now)
                    elif isinstance(msg.get("text"), str):
                        self.message(sender, msg["text"], now)
                except UserInput as err:
                    db.run("ROLLBACK TO incoming")
                    if cb:
                        db.ack(sender, cb["id"], err.render(db.locale), admin_only=admin_callback)
                    else:
                        db.message(sender, err.render(db.locale), admin_only=(sender == self.owner))
                else:
                    if cb:
                        db.ack(sender, cb["id"], admin_only=admin_callback)
                finally:
                    db.run("RELEASE incoming")
            db.set("offset", update_id + 1)
            db.set("last_update_time", now)

    def message(self, uid, raw, now):
        db = self.db
        t = db.locale
        first = raw.split(maxsplit=1)
        cmd = first[0].split("@", 1)[0].lower() if first else ""
        admin = uid == self.owner
        if cmd == "/id":
            db.message(uid, t("account.id", uid=uid))
        elif cmd == "/start":
            resumed = on_start(db, uid)
            if admin:
                Admin(db, uid, now, self.tz).show("home")
            elif not db.one("SELECT 1 FROM members WHERE uid=?", (uid,)) and not resumed:
                db.message(uid, t("account.join", uid=uid))
            elif not resumed:
                db.message(uid, t("account.connected"))
                inbox(db, uid)
        elif cmd == "/polls":
            inbox(db, uid)
        elif cmd in ("/admin", "/menu", "/cancel") and admin:
            Admin(db, uid, now, self.tz).show("home")
        elif cmd == "/admin":
            db.message(uid, t("account.admin_denied", uid=uid))
        elif cmd == "/help":
            text = t("help.commands")
            if admin:
                text += t("help.admin")
            db.message(uid, text, admin_only=admin)
        elif admin and not raw.startswith("/"):
            Admin(db, uid, now, self.tz).text(raw)
        else:
            db.message(uid, t("help.fallback"))

    def callback(self, uid, value, mid, now):
        tokens = value.split(":")
        try:
            if tokens[0] == "p":
                participant_click(self.db, self.owner, uid, tokens, mid)
            elif tokens[0] == "in" and len(tokens) == 2:
                inbox(self.db, uid, int(tokens[1]), edit=mid)
            elif uid != self.owner:
                raise UserInput("error.admin_only")
            elif value in ("go:polls", "go:draft"):
                # Old preparation reminders also open the list. Creating a new
                # poll requires an explicit action in the administrator's menu.
                Admin(self.db, uid, now, self.tz).show("history")
            elif tokens[0] == "a":
                menu = Admin(self.db, uid, now, self.tz, mid)
                if int(tokens[1]) != menu.version:
                    raise UserInput("error.stale_menu")
                _, keyboard = menu.screen()
                if value not in {b["callback_data"] for row in keyboard for b in row}:
                    raise UserInput("error.stale_survey")
                menu.click(tokens)
            else:
                raise UserInput("error.start")
        except (ValueError, KeyError, IndexError, OverflowError) as exc:
            raise UserInput("error.button") from exc
