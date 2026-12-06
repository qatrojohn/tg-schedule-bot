"""Private administrator screens. A revision keeps old keyboards from changing a newer draft."""
from datetime import datetime, timedelta

from .clock import WEEK, SHORT, describe_rule, display, next_time, parse_wall, parse_when
from .i18n import LANGUAGES
from .storage import UserInput
from .ui import (add_unique, button, pages, pager, parse_member, parse_slots, role_names, slot_label)
from .workflow import STATUS, draft_times, publish, status_pages, validate_spec

TITLES = {"prep": "timing.prep", "send": "timing.send", "check": "timing.check"}
SOURCES = {"members": "remove.members", "catalog": "remove.roles", "roles": "remove.survey_roles"}


class Admin:
    def __init__(self, db, owner, now, tz, edit=None):
        self.db, self.owner, self.now, self.tz, self.edit = db, owner, now, tz, edit
        self.t = db.locale
        saved = db.get("admin_ui", {})
        self.version = saved.get("version", 0)
        self.state = saved.get("state", {"view": "home"}) if saved.get("owner") == owner else {"view": "home"}

    def b(self, label, action):
        return button(label, f"a:{self.version}:{action}")

    def row(self, label, action):
        return [self.b(label, action)]

    def show(self, view, **state):
        self.state = {"view": view, **state}
        self.version += 1
        self.db.set("admin_ui", {"owner": self.owner, "version": self.version, "state": self.state})
        text, rows = self.screen()
        self.db.message(self.owner, text, rows, self.edit, admin_only=True)

    def refresh(self, **changes):
        self.show(**{**self.state, **changes})

    def unprompt(self):
        self.show(**{k: v for k, v in self.state.items() if k not in ("field", "weekday")})

    def poll(self):
        return self.db.poll(self.state["pid"])

    def draft_poll(self):
        poll = self.poll()
        if poll["status"] != "draft":
            raise UserInput("error.draft_published")
        return poll

    def source_items(self, view):
        if view == "members":
            return [(r["uid"], r["name"]) for r in self.db.members()]
        roles = self.db.get("roles", []) if view == "catalog" else self.poll()["spec"]["roles"]
        return list(enumerate(roles))

    def default_draft(self):
        self.show("roles", pid=self.db.draft(self.now))

    def navigate_back(self):
        s, view = self.state, self.state["view"]
        if s.get("field"):
            self.unprompt()
        elif view == "remove":
            kw = {"pid": s["pid"]} if "pid" in s else {}
            self.show(s["source"], **kw)
        elif view == "slot":
            self.show("slots", pid=s["pid"])
        elif view == "slots":
            self.show("roles", pid=s["pid"])
        elif view == "weekday":
            self.show("timing", kind=s["kind"])
        elif view == "review":
            self.show("history")
        else:
            self.show("home")

    def list_rows(self, items, make, page=None):
        current, count, visible = pages(items, self.state.get("page", 0) if page is None else page)
        rows = [[make(item)] for item in visible]
        rows += pager(current, count, lambda label, dest: self.b(label, f"page:{dest}"))
        return rows

    def preview(self, labels):
        page, count, visible = pages(labels, self.state.get("page", 0))
        rows = pager(page, count, lambda label, dest: self.b(label, f"page:{dest}"))
        text = "\n".join(visible) if labels else self.t("list.empty")
        return text, rows

    def screen(self):
        t = self.t
        s = self.state
        view = s["view"]
        if s.get("field"):
            return self.input_screen(s["field"]), [self.row(t("button.cancel_input"), "back")]
        if view == "home":
            rows = [
                self.row(t("button.prepare"), "draft"), self.row(t("button.surveys"), "history"),
                [self.b(t("button.members"), "members"), self.b(t("button.roles"), "catalog")],
                self.row(t("button.invitation"), "invitation"),
                *[self.row(t(label), "timing:" + key) for key, label in TITLES.items()],
                self.row(t("button.language"), "language")
            ]
            return t("admin.home"), rows
        if view == "language":
            rows = [self.row(("✓ " if locale == t else "") + locale.name, f"setlang:{code}")
                    for code, locale in LANGUAGES.items()]
            return t("language.choose"), rows + [self.row(t("button.back_menu"), "home")]
        if view == "history":
            items = self.db.all("SELECT id,status FROM polls ORDER BY id DESC")
            rows = self.list_rows(items, lambda r: self.b(
                t("survey.short_status", pid=r["id"], status=t(STATUS[r["status"]])), f'pickpoll:{r["id"]}'))
            return (t("button.surveys") if items else t("history.empty")), rows + [
                self.row(t("button.prepare"), "draft"), self.row(t("button.back_menu"), "home")]
        if view == "members":
            members = self.db.members()
            lines = [f'{"●" if m["connected"] else "○"} {m["name"]} · {m["uid"]}' for m in members]
            body, rows = self.preview(lines)
            rows += [self.row(t("button.add_members"), "addmember"), self.row(t("button.remove_members"), "remove"),
                     self.row(t("button.back_menu"), "home")]
            return t("members.list", count=len(lines), body=body), rows
        if view in ("catalog", "roles"):
            roles = self.source_items(view)
            body, rows = self.preview(["✓ " + name for _, name in roles])
            if view == "roles":
                heading = t("roles.confirm", pid=s["pid"])
                rows.append(self.row(t("button.confirm_roles"), "slots"))
            else:
                heading = t("roles.default")
            rows += [self.row(t("button.add_role"), "addrole"), self.row(t("button.remove_roles"), "remove"),
                     self.row(t("button.back_menu"), "home")]
            return f"{heading}\n\n{body}", rows
        if view == "remove":
            selected = set(s.get("selected", []))
            items = self.source_items(s["source"])
            rows = self.list_rows(items, lambda item: self.b(("☑ " if item[0] in selected else "☐ ") + item[1],
                                                             f"mark:{item[0]}"))
            rows += [self.row(t("button.remove_selected", count=len(selected)), "applyremove"), self.row(t("button.cancel"), "back")]
            return t("remove.prompt", source=t(SOURCES[s["source"]])), rows
        if view == "invitation":
            return t("invitation.heading") + self.db.invitation(t), [
                self.row(t("button.edit_invitation"), "editinvite"), self.row(t("button.back_menu"), "home")]
        if view == "check_targets":
            items = self.db.all("SELECT id,status FROM polls WHERE status<>'complete' ORDER BY id DESC")
            rows = self.list_rows(items, lambda p: self.b(t("survey.status", pid=p["id"], status=t(STATUS[p["status"]])),
                                                         f'checkpoll:{p["id"]}'))
            rows += [self.row(t("button.check_default"), "checkdefault"), self.row(t("button.back_menu"), "home")]
            return t("check.targets"), rows
        if view == "timing":
            kind = s["kind"]
            rule = self.db.get("rule_" + kind)
            text = t("timing.details", title=t(TITLES[kind]), rule=describe_rule(rule, self.tz, t), zone=self.tz.key)
            if kind == "check":
                text += t("timing.check_hint")
            elif kind == "send":
                text += t("timing.send_hint")
            rows = [self.row(t("button.weekly"), "weekly"), self.row(t("button.once"), "once"),
                    self.row(t("button.disable"), "disable"), self.row(t("button.back_menu"), "home")]
            return text, rows
        if view == "weekday":
            rows = [[self.b(t(SHORT[i]), f"day:{i}") for i in range(start, end)] for start, end in [(0, 4), (4, 7)]]
            return t("weekday.choose", title=t(TITLES[s["kind"]])), rows + [self.row(t("button.back"), "back")]
        if view == "slots":
            p = self.draft_poll()
            slots = p["spec"]["slots"]
            rows = self.list_rows(list(enumerate(slots)), lambda x: self.b(slot_label(x[1], t), f"slot:{x[0]}"))
            rows += [self.row(t("button.add_slots"), "addslot"), self.row(t("button.review"), "review"),
                     self.row(t("button.survey_roles"), "back"), self.row(t("button.menu"), "home")]
            return t("slots.intro", pid=p["id"]), rows
        if view == "slot":
            p = self.draft_poll()
            spec = p["spec"]
            slot = spec["slots"][s["sid"]]
            rows = self.list_rows(list(enumerate(spec["roles"])), lambda x: self.b(
                ("☑ " if x[1] in slot["roles"] else "☐ ") + x[1], f"slotrole:{x[0]}"))
            rows += [self.row(t("button.done"), "back"), self.row(t("button.remove_slot"), "dropslot")]
            return slot_label(slot, t) + t("slot.pick_roles"), rows
        if view == "review":
            return self.review_screen()
        raise UserInput("error.main_menu")

    def input_screen(self, field):
        t = self.t
        example = (datetime.fromtimestamp(self.now, self.tz).date() + timedelta(days=3)).strftime(t.date_format)
        texts = {
            "member": t("input.members"),
            "role": t("input.roles"),
            "invitation": t("input.invitation"),
            "slots": t("input.slots", example=example),
            "weekly_time": t("input.weekly", zone=self.tz.key),
        }
        if field in ("once", "send_at", "check_at"):
            key = {"once": TITLES.get(self.state.get("kind")),
                   "send_at": "timing.send_this", "check_at": "timing.check_this"}[field]
            return t("input.local_datetime", title=t(key, pid=self.state.get("pid")),
                     example=example, zone=self.tz.key)
        return texts[field]

    def review_screen(self):
        t = self.t
        p = self.poll()
        pid, status = p["id"], p["status"]
        send, check = p["send_at"], p["check_at"]
        if status == "draft":
            send, check = draft_times(self.db, p, self.now, self.tz)
        counts = self.db.one("SELECT COUNT(*) total, COUNT(CASE WHEN step=4 THEN 1 END) done FROM answers WHERE poll=?",
                             (pid,))
        slots = p["spec"]["slots"]
        lines = [t("survey.status", pid=pid, status=t(STATUS[status])), "", t("review.slot_count", count=len(slots))]
        for slot in slots[:6]:
            lines.append(t("review.slot_roles", slot=slot_label(slot, t), count=len(slot["roles"])))
        if len(slots) > 6:
            lines.append(t("review.more_slots", count=len(slots) - 6))
        if status in ("draft", "scheduled"):
            team = self.db.members()
            lines.append(t("review.team", total=len(team), connected=sum(m["connected"] for m in team)))
        else:
            lines.append(t("review.responses", done=counts["done"], total=counts["total"]))
        lines += [t("review.send", when=display(send, self.tz, t)), t("review.check", when=display(check, self.tz, t)),
                  t("review.zone", zone=self.tz.key)]
        if status == "open" and p["checked"]:
            lines.append(t("review.checked"))
        if status == "draft" and send:
            _, check_now = draft_times(self.db, p, self.now, self.tz, immediate=True)
            if check_now != check:
                lines.append(t("review.check_now", when=display(check_now, self.tz, t)))
        rows = []
        if status == "draft":
            rows += [self.row(t("button.schedule"), "schedule"), self.row(t("button.send_now"), "now"),
                     self.row(t("button.edit_slots"), "slots")]
        if status in ("draft", "scheduled"):
            rows.append(self.row(t("button.send_this"), "setsend"))
        if status in ("draft", "scheduled", "open"):
            rows.append(self.row(t("button.check_this"), "setcheck"))
        if status == "scheduled":
            rows.append(self.row(t("button.to_draft"), "unschedule"))
        if status in ("open", "complete"):
            rows.append(self.row(t("button.responses"), "progress"))
        if status == "complete":
            rows.append(self.row(t("button.report"), "report"))
        return "\n".join(lines), rows + [self.row(t("button.back_surveys"), "history"), self.row(t("button.menu"), "home")]

    def save_rule(self, kind, rule):
        self.db.set("rule_" + kind, rule)
        if kind == "prep":
            self.db.set("next_prep", next_time(rule, self.now, self.tz))
        self.show("timing", kind=kind)

    def set_poll_time(self, field, stamp):
        p = self.poll()
        allowed = ("draft", "scheduled", "open") if field == "check_at" else ("draft", "scheduled")
        if p["status"] not in allowed:
            raise UserInput("error.stage_changed")
        if p["status"] == "scheduled":
            send = stamp if field == "send_at" else p["send_at"]
            check = stamp if field == "check_at" else p["check_at"]
            if check and check <= send:
                raise UserInput("error.check_order")
        if field == "check_at":
            self.db.run("UPDATE polls SET check_at=?,checked=0 WHERE id=?", (stamp, p["id"]))
            self.db.run("DELETE FROM outbox WHERE kind='checkpoint' AND poll=?", (p["id"],))
        else:
            self.db.run("UPDATE polls SET send_at=? WHERE id=?", (stamp, p["id"]))
        self.show("review", pid=p["id"])

    def text(self, raw):
        s = self.state
        field = s.get("field")
        if not field:
            self.show("home")
            return
        if field == "member":
            members = [parse_member(line) for line in raw.splitlines() if line.strip()]
            if not members:
                raise UserInput("error.member_empty")
            self.db.conn.executemany("INSERT INTO members VALUES (?,?) ON CONFLICT(uid) DO UPDATE SET name=excluded.name",
                                     members)
        elif field == "role":
            incoming = role_names(raw)
            if s["view"] == "catalog":
                roles = self.db.get("roles", [])
                self.db.set("roles", roles + add_unique(roles, incoming))
            else:
                p = self.draft_poll()
                spec = p["spec"]
                additions = add_unique(spec["roles"], incoming)
                spec["roles"].extend(additions)
                for slot in spec["slots"]:
                    slot["roles"].extend(additions)
                self.db.save_spec(p["id"], spec)
        elif field == "slots":
            p = self.draft_poll()
            spec = p["spec"]
            existing = {(slot["date"], slot["label"].casefold()) for slot in spec["slots"]}
            for slot in parse_slots(raw, spec["roles"]):
                key = (slot["date"], slot["label"].casefold())
                if key not in existing:
                    spec["slots"].append(slot)
                    existing.add(key)
            spec["slots"].sort(key=lambda slot: slot["date"])
            self.db.save_spec(p["id"], spec)
        elif field == "invitation":
            invitation = raw.strip()
            if not 0 < len(invitation) <= 1500:
                raise UserInput("error.invitation_length")
            self.db.set(self.t.invitation_key, invitation)
        elif field == "weekly_time":
            wall = parse_wall(raw)
            self.save_rule(s["kind"], {"mode": "week", "day": s["weekday"], "time": wall.strftime("%H:%M")})
            return
        elif field == "once":
            self.save_rule(s["kind"], {"mode": "once", "at": parse_when(raw, self.now, self.tz)})
            return
        elif field in ("check_at", "send_at"):
            self.set_poll_time(field, parse_when(raw, self.now, self.tz))
            return
        self.unprompt()

    def remove_selected(self):
        s = self.state
        source, selected = s["source"], set(s["selected"])
        if not selected:
            raise UserInput("error.select_one")
        if source == "members":
            self.db.conn.executemany("DELETE FROM members WHERE uid=?", [(uid,) for uid in selected])
        elif source == "catalog":
            roles = self.db.get("roles", [])
            self.db.set("roles", [r for i, r in enumerate(roles) if i not in selected])
        else:
            p = self.draft_poll()
            spec = p["spec"]
            spec["roles"] = [r for i, r in enumerate(spec["roles"]) if i not in selected]
            keep = set(spec["roles"])
            for slot in spec["slots"]:
                slot["roles"] = [r for r in slot["roles"] if r in keep]
            self.db.save_spec(p["id"], spec)
        self.navigate_back()

    def click(self, tokens):
        op = tokens[2]
        arg = tokens[3] if len(tokens) > 3 else None
        s = self.state
        if op in ("home", "history", "members", "catalog", "invitation", "language"):
            self.show(op)
        elif op == "setlang" and arg in LANGUAGES:
            self.db.set("language", arg)
            self.t = LANGUAGES[arg]
            self.show("home")
        elif op == "back":
            self.navigate_back()
        elif op == "page":
            self.refresh(page=max(0, int(arg)))
        elif op == "draft":
            self.default_draft()
        elif op == "pickpoll":
            p = self.db.poll(int(arg))
            self.show("roles" if p["status"] == "draft" else "review", pid=p["id"])
        elif op == "timing" and arg in TITLES:
            if arg == "check" and self.db.one("SELECT 1 FROM polls WHERE status<>'complete' LIMIT 1"):
                self.show("check_targets")
            else:
                self.show("timing", kind=arg)
        elif op == "checkdefault":
            self.show("timing", kind="check")
        elif op == "checkpoll":
            self.show("review", pid=int(arg), field="check_at")
        elif op == "weekly":
            self.show("weekday", kind=s["kind"])
        elif op == "day" and int(arg) in range(len(WEEK)):
            self.show("timing", kind=s["kind"], field="weekly_time", weekday=int(arg))
        elif op == "disable":
            self.save_rule(s["kind"], None)
        elif op in ("once", "addmember", "addrole", "editinvite", "addslot", "setsend", "setcheck"):
            fields = {"once": "once", "addmember": "member", "addrole": "role", "editinvite": "invitation",
                      "addslot": "slots", "setsend": "send_at", "setcheck": "check_at"}
            self.refresh(field=fields[op])
        elif op == "remove":
            kw = {"pid": s["pid"]} if "pid" in s else {}
            self.show("remove", source=s["view"], selected=[], **kw)
        elif op == "mark":
            chosen = set(s["selected"])
            chosen.symmetric_difference_update({int(arg)})
            self.refresh(selected=sorted(chosen))
        elif op == "applyremove":
            self.remove_selected()
        elif op == "slots":
            p = self.draft_poll()
            if not p["spec"]["roles"] and s["view"] == "roles":
                raise UserInput("error.confirm_role")
            self.show("slots", pid=p["id"])
        elif op == "slot":
            self.show("slot", pid=s["pid"], sid=int(arg))
        elif op in ("slotrole", "dropslot"):
            p = self.draft_poll()
            spec = p["spec"]
            if op == "dropslot":
                spec["slots"].pop(s["sid"])
                self.db.save_spec(p["id"], spec)
                self.show("slots", pid=p["id"])
            else:
                roles = spec["slots"][s["sid"]]["roles"]
                name = spec["roles"][int(arg)]
                chosen = set(roles) ^ {name}
                roles[:] = [r for r in spec["roles"] if r in chosen]
                self.db.save_spec(p["id"], spec)
                self.refresh()
        elif op == "review":
            validate_spec(self.draft_poll()["spec"])
            self.show("review", pid=s["pid"])
        elif op in ("schedule", "now"):
            publish(self.db, self.owner, s["pid"], self.now, self.tz, immediate=op == "now")
            self.show("review", pid=s["pid"])
        elif op == "unschedule":
            if not self.db.run("UPDATE polls SET status='draft' WHERE id=? AND status='scheduled'", (s["pid"],)).rowcount:
                raise UserInput("error.send_started")
            self.show("roles", pid=s["pid"])
        elif op == "progress":
            for page in status_pages(self.db, s["pid"]):
                self.db.message(self.owner, page[self.t.code], admin_only=True)
        elif op == "report" and self.poll()["status"] == "complete":
            self.db.enqueue("report", self.owner, s["pid"], priority=2)
        else:
            raise UserInput("error.current_menu")
