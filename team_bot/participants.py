import json

from .i18n import EN
from .storage import DEFAULT_INVITE, UserInput, encode
from .ui import button, pages, pager, slot_label
from .workflow import finish_if_ready

FIELDS = {1: "roles", 2: "available", 3: "desired"}
QUESTIONS = {
    1: "question.roles",
    2: "question.available",
    3: "question.preferred",
}
THANKS = "survey.thanks"


def choices(spec, answer, t):
    step = answer["step"]
    if step == 1:
        used = {r for slot in spec["slots"] for r in slot["roles"]}
        return [(i, name) for i, name in enumerate(spec["roles"]) if name in used]
    allowed = set(json.loads(answer["available"])) if step == 3 else None
    return [(i, slot_label(s, t)) for i, s in enumerate(spec["slots"]) if allowed is None or i in allowed]


def question(poll, answer, t=EN, page=0, welcome=False):
    pid, step = poll["id"], answer["step"]
    selected = set(json.loads(answer[FIELDS[step]]))
    page, count, items = pages(choices(poll["spec"], answer, t), page)
    prefix = f"p:{pid}:{step}:"
    rows = [[button(("☑ " if i in selected else "☐ ") + label,
                    f"{prefix}pick:{i}:{int(i not in selected)}:{page}")] for i, label in items]
    rows += pager(page, count, lambda title, dest: button(title, f"{prefix}page:{dest}"))
    row = []
    if step > 1:
        row.append(button(t("button.back"), prefix + "back"))
    row.append(button(t("button.next"), prefix + "next"))
    rows.append(row)
    text = t("survey.question", pid=pid, question=t(QUESTIONS[step]))
    if welcome:
        invitations = poll["spec"].get("invitations", {"ru": poll["invitation"]})
        text = (invitations.get(t.code) or t(DEFAULT_INVITE)) + "\n\n" + text
    return text, rows


def inbox(db, uid, page=0, edit=None):
    t = db.locale
    items = db.all("""SELECT p.id,a.step FROM polls p JOIN answers a ON p.id=a.poll
                      WHERE p.status='open' AND a.uid=? AND a.step<4 AND a.delivery IN ('sent','queued')
                      ORDER BY p.id DESC""", (uid,))
    page, count, visible = pages(items, page)
    rows = [[button(t("button.resume", pid=r["id"]), f'p:{r["id"]}:0:resume')] for r in visible]
    rows += pager(page, count, lambda title, dest: button(title, f"in:{dest}"))
    db.message(uid, t("inbox.open") if items else t("inbox.empty"), rows, edit)


def participant_click(db, owner, uid, tokens, message_id):
    t = db.locale
    pid, reported_step = int(tokens[1]), int(tokens[2])
    action = tokens[3]
    poll = db.poll(pid)
    answer = db.one("SELECT * FROM answers WHERE poll=? AND uid=?", (pid, uid))
    if answer is None:
        raise UserInput("error.other_survey")
    if answer["step"] == 4:
        raise UserInput("error.submitted")
    if poll["status"] != "open" or answer["delivery"] not in ("sent", "queued"):
        raise UserInput("error.not_open")
    step = answer["step"]
    if action == "resume":
        db.message(uid, *question(poll, answer, t), edit=message_id)
        return
    if step != reported_step:
        raise UserInput("error.step_changed")
    page = 0
    if action == "pick":
        item, desired, page = map(int, tokens[4:])
        if desired not in (0, 1) or item not in {i for i, _ in choices(poll["spec"], answer, t)}:
            raise UserInput("error.choice_gone")
        field = FIELDS[step]
        selected = set(json.loads(answer[field]))
        if desired:
            selected.add(item)
        else:
            selected.discard(item)
        # field comes only from FIELDS and is never taken from incoming callback data.
        db.run(f"UPDATE answers SET {field}=? WHERE poll=? AND uid=?", (encode(sorted(selected)), pid, uid))
        if step == 2 and not desired:
            remaining = set(json.loads(answer["desired"])) & selected
            db.run("UPDATE answers SET desired=? WHERE poll=? AND uid=?", (encode(sorted(remaining)), pid, uid))
    elif action == "page":
        page = int(tokens[4])
    elif action in ("next", "back"):
        if action == "back" and step == 1:
            raise UserInput("error.first_step")
        new_step = step + (1 if action == "next" else -1)
        if action == "next" and step == 2 and not json.loads(answer["available"]):
            new_step = 4
        db.run("UPDATE answers SET step=?, delivery='sent' WHERE poll=? AND uid=?", (new_step, pid, uid))
        db.api("editMessageReplyMarkup", uid, {"chat_id": uid, "message_id": message_id,
                                               "reply_markup": {"inline_keyboard": []}})
        if new_step == 4:
            db.message(uid, t(THANKS))
            finish_if_ready(db, owner, pid)
            return
        message_id = None  # each subsequent question is a new message
    else:
        raise UserInput("error.action")
    answer = db.one("SELECT * FROM answers WHERE poll=? AND uid=?", (pid, uid))
    db.message(uid, *question(poll, answer, t, page), edit=message_id)
