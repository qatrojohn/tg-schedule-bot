"""Weekly preparation, poll lifecycle and persistent delivery jobs."""
from collections import Counter
import logging

from .clock import display, next_time
from .i18n import LANGUAGES, translated_pages
from .storage import UserInput, encode

STATUS = {"draft": "status.draft", "scheduled": "status.scheduled", "open": "status.open", "complete": "status.complete"}
LOG = logging.getLogger(__name__)


def names_by_id(rows):
    counts = Counter(r["name"].casefold() for r in rows)
    return {r["uid"]: (f'{r["name"]} ({r["uid"]})' if counts[r["name"].casefold()] > 1 else r["name"])
            for r in rows}


def delivery_lists(db, pid):
    rows = db.answers(pid)
    names = names_by_id(rows)
    groups = {"done": [], "pending": [], "waiting": [], "blocked": []}
    for r in rows:
        if r["step"] == 4:
            section = "done"
        elif r["delivery"] in ("waiting", "blocked"):
            section = r["delivery"]
        else:
            section = "pending"
        groups[section].append(names[r["uid"]])
    return groups


def status_lines(groups, pid, t, title, note=None):
    missing = list(groups["pending"])
    missing.extend(t("status.waiting", name=name) for name in groups["waiting"])
    missing.extend(t("status.blocked", name=name) for name in groups["blocked"])
    lines = [t("status.heading", title=title, pid=pid)]
    if note:
        lines.append(note)
    for heading, names in ((t("status.done"), groups["done"]), (t("status.pending"), missing)):
        lines.append(f"\n{heading} ({len(names)})")
        lines.extend(names or ["—"])
    return lines


def status_pages(db, pid, *, stamp=None, tz=None, prep=False):
    groups = delivery_lists(db, pid)

    def summary(t):
        title = t("status.team") if stamp is None else t("check.title", when=display(stamp, tz, t))
        return status_lines(groups, pid, t, title, t("check.prep_note") if prep else None)

    return translated_pages(summary)


def finish_if_ready(db, owner, pid):
    finished = db.run("""UPDATE polls SET status='complete' WHERE id=? AND status='open'
                         AND EXISTS (SELECT 1 FROM answers WHERE poll=polls.id)
                         AND NOT EXISTS (SELECT 1 FROM answers WHERE poll=polls.id AND step<4)""", (pid,))
    if finished.rowcount:
        db.run("DELETE FROM outbox WHERE kind='checkpoint' AND poll=?", (pid,))
        db.enqueue("report", owner, pid, priority=2)
        LOG.info(db.locale("log.report"), pid)


def draft_times(db, poll, now, tz, immediate=False):
    send = now if immediate else poll["send_at"]
    if send is None:
        send = next_time(db.get("rule_send"), now, tz)
    check = poll["check_at"]
    if check is None:
        rule = db.get("rule_check")
        # Keep a future one-off deadline visible even if the administrator placed
        # it before dispatch. Publishing will explain which time needs changing.
        anchor = now if rule and rule["mode"] == "once" else (send or now)
        check = next_time(rule, anchor, tz)
    return send, check


def validate_spec(spec):
    if not spec["roles"]:
        raise UserInput("error.roles_empty")
    if not spec["slots"]:
        raise UserInput("error.slots_empty")
    if any(not s["roles"] for s in spec["slots"]):
        raise UserInput("error.shift_roles")


def publish(db, owner, pid, now, tz, immediate):
    poll = db.poll(pid)
    if poll["status"] != "draft":
        raise UserInput("error.published")
    validate_spec(poll["spec"])
    if not db.one("SELECT 1 FROM members LIMIT 1"):
        raise UserInput("error.no_members")
    send, check = draft_times(db, poll, now, tz, immediate)
    if not immediate and (not send or send <= now):
        raise UserInput("error.send_time")
    if check and check <= send:
        raise UserInput("error.check_time")
    db.run("UPDATE polls SET status='scheduled', send_at=?, check_at=? WHERE id=? AND status='draft'",
           (send, check, pid))
    if immediate:
        launch(db, owner, pid, now)


def launch_lines(t, pid, total, waiting):
    lines = [t("launch.started", pid=pid, connected=total-len(waiting), total=total)]
    if waiting:
        lines.extend([t("launch.waiting"), *waiting])
    return lines


def launch(db, owner, pid, now):
    spec = db.poll(pid)["spec"]
    invitations = {code: db.invitation(locale) for code, locale in LANGUAGES.items()}
    spec["invitations"] = invitations
    t = db.locale
    claimed = db.run("""UPDATE polls SET status='open', invitation=?, spec=?
                        WHERE id=? AND status='scheduled' AND send_at<=?""",
                     (invitations[t.code], encode(spec), pid, now))
    if not claimed.rowcount:
        return
    members = db.members()
    if not members:
        db.run("UPDATE polls SET status='draft', send_at=NULL, check_at=NULL WHERE id=?", (pid,))
        db.enqueue("notice", owner, body={"key": "launch.empty", "values": {"pid": pid}})
        return
    waiting = []
    for member in members:
        uid = member["uid"]
        delivery = "queued" if member["connected"] else "waiting"
        db.run("INSERT INTO answers(poll,uid,name,delivery) VALUES (?,?,?,?)", (pid, uid, member["name"], delivery))
        if delivery == "queued":
            db.enqueue("invite", uid, pid, priority=2)
        else:
            waiting.append(member["name"])
    for texts in translated_pages(lambda locale: launch_lines(locale, pid, len(members), waiting)):
        db.enqueue("notice", owner, body={"texts": texts})
    LOG.info(t("log.launch"), pid, len(members))


def on_start(db, uid):
    """Starting later picks up undelivered invitations while the poll is open."""
    db.run("INSERT OR IGNORE INTO contacts VALUES (?)", (uid,))
    rows = db.all("""SELECT a.poll FROM answers a JOIN polls p ON p.id=a.poll
                     WHERE a.uid=? AND p.status='open' AND a.step<4 AND a.delivery IN ('blocked','waiting')""", (uid,))
    for row in rows:
        pid = row["poll"]
        db.run("UPDATE answers SET delivery='queued' WHERE poll=? AND uid=?", (pid, uid))
        db.enqueue("invite", uid, pid, priority=2)
    return len(rows)


def tick(db, owner, now, tz):
    if not owner:
        return
    for row in db.all("SELECT id FROM polls WHERE status='scheduled' AND send_at<=? ORDER BY id", (now,)):
        launch(db, owner, row["id"], now)

    prep = db.get("next_prep")
    prep_due = prep is not None and prep <= now
    prep_mentioned = False
    due = db.all("""SELECT id,check_at FROM polls WHERE status='open' AND checked=0 AND check_at>0 AND check_at<=?
                    AND EXISTS (SELECT 1 FROM answers WHERE poll=polls.id AND step<4)
                    ORDER BY check_at,id""", (now,))
    for row in due:
        pid, deadline = row["id"], row["check_at"]
        claimed = db.run("""UPDATE polls SET checked=1 WHERE id=? AND status='open'
                            AND check_at=? AND checked=0""", (pid, deadline))
        if not claimed.rowcount:
            continue
        mention_prep = prep_due and prep == deadline and not prep_mentioned
        prep_mentioned = prep_mentioned or mention_prep
        for texts in status_pages(db, pid, stamp=now, tz=tz, prep=mention_prep):
            db.enqueue("checkpoint", owner, pid, {"at": deadline, "texts": texts})
        LOG.info(db.locale("log.check"), pid)

    if prep_due:
        if not prep_mentioned:
            db.enqueue("notice", owner, body={"key": "prep.message", "open_surveys": True})
        db.set("next_prep", next_time(db.get("rule_prep"), now, tz))
