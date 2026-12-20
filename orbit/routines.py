"""Local recurring reminders. One row per schedule, no task or calendar writes."""
from datetime import datetime, time, timedelta
import re
from zoneinfo import ZoneInfo

from .dates import DAYS, clock, instant, label, resolve
from .events import TIME, DATE
from .replies import ListReply
from .store import record

WEEKDAY = r"(?:" + "|".join(DAYS) + r")s?"
WEEK = r"(?:day|weekday|weekend)s?|" + WEEKDAY + r"(?:(?:, | and |, and )" + WEEKDAY + r")*"
CADENCE = re.compile(r"\b(?:every (?:" + WEEK + r")|daily|(?:on )?(?:weekdays|weekends)|on "
                     + WEEKDAY + r"s)\b", re.I)
REPEAT = re.compile(r"\b(?:every|each|daily|weekly|monthly|weekdays|weekends|on (?:" +
                    "|".join(DAYS) + r")s)\b", re.I)
HINT = "Try “Remind me to stretch every weekday at 5 PM” or “Remind me every Monday and Friday at 8 AM to read”."


def days_for(value):
    value = value.lower()
    if "weekday" in value:
        return list(range(5))
    if "weekend" in value:
        return [5, 6]
    return [i for i, name in enumerate(DAYS) if name in value] or list(range(7))


def frequency(days):
    if len(days) == 7:
        return "Daily"
    if days == list(range(5)):
        return "Weekdays"
    if days == [5, 6]:
        return "Weekends"
    return ", ".join(DAYS[i].title() for i in days)


def next_due(row, after):
    """Anchor to the original zone. Use the first fold and roll gaps forward."""
    tz = ZoneInfo(row["zone"])
    first = after.astimezone(tz).date()
    for offset in range(8):
        date = first + timedelta(days=offset)
        if date.weekday() in row["days"]:
            slot = datetime.combine(date, time.fromisoformat(row["time"]), tz)
            actual = datetime.fromtimestamp(slot.timestamp(), tz)
            if actual.timestamp() > after.timestamp():
                return actual
    raise ValueError("Choose at least one weekday.")


def occurrences(db, start, stop):
    """Project future reminders for a view without materializing new records."""
    for row in db.rows("routine"):
        if row["paused"]:
            continue
        due = instant(row["at"], start.tzinfo)
        if due < start:
            due = next_due(row, start - timedelta(seconds=1)).astimezone(start.tzinfo)
        while due < stop:
            yield due, row
            due = next_due(row, due).astimezone(start.tzinfo)


def describe(row, now):
    status = "Paused" if row["paused"] else "Next " + label(row["at"], now.tzinfo)
    local_zone = "" if row["zone"] == str(now.tzinfo) else " " + row["zone"]
    return (f"{row['title']} · {frequency(row['days'])} at {clock(time.fromisoformat(row['time']))}"
            f"{local_zone}\n{status}")


def propose(bot, name, days, value, created):
    now = bot.now
    if not 0 <= (now - created).total_seconds() < 300:
        return "That repeating reminder draft expired. Please ask again."
    bot.routine_draft = name, days, created
    if not value:
        return f"What time should I remind you to {name}? Include AM or PM."
    # Parse the wall clock on a date without a DST transition.
    parsed = datetime.fromisoformat(resolve(value, now.replace(tzinfo=ZoneInfo("UTC")), "2000-01-01", True))
    row = record("routine", title=name, days=days, time=parsed.strftime("%H:%M"),
                 zone=str(now.tzinfo), paused=False, missed=None)
    row["at"] = next_due(row, now).isoformat()
    keys = ("days", "time", "zone")
    def duplicate():
        return any(other["title"].casefold() == name.casefold() and all(other[k] == row[k] for k in keys)
                   for other in bot.db.rows("routine"))

    if duplicate():
        return "That repeating reminder already exists. Say “list routines” to review it."

    def save(lead):
        if lead or duplicate() or bot.now.timestamp() >= datetime.fromisoformat(row["at"]).timestamp():
            return "The reminder changed or its time passed. Please ask again."
        bot.db.change(row)
        return "Repeating reminder saved locally.\n" + describe(row, bot.now)
    return bot.confirm("Set a local repeating reminder?\n" + describe(row, now), save, [])


def create(bot, text):
    rest = re.sub(r"^remind me\b", "", text, flags=re.I).strip()
    cadence = list(CADENCE.finditer(rest))
    times = list(re.finditer(TIME, rest, re.I))
    if len(cadence) != 1 or len(times) > 1:
        return HINT
    days = days_for(cadence[0][0])
    # Remove only syntax. Do not interpret a second date or unsupported
    # recurrence rule as part of the title of a one-off task.
    name = CADENCE.sub(" ", rest)
    name = re.sub(r"\b(?:at |around )?" + TIME, " ", name, flags=re.I)
    name = re.sub(r"\bat \d{1,2}\b", " ", name, flags=re.I)
    name = re.sub(r"^to ", "", " ".join(name.strip(" ,").split()), flags=re.I).strip(" ,")
    if (not 1 <= len(name) <= 200 or REPEAT.search(name) or
            re.search(DATE + r"|\b(?:until|except|starting|from|through|every|at \d)\b", name, re.I)):
        return HINT
    return propose(bot, name, days, times[0][0] if times else None, bot.now)


def manage(bot, action, name, selected=None):
    rows = [selected] if selected else [r for r in bot.db.rows("routine") if name in r["title"].casefold()]
    if not rows:
        return "No matching routine. Say “list routines” to see your repeating reminders."

    def apply(row):
        if action in ("cancel", "delete", "remove", "stop"):
            return bot.confirm(f"Remove the repeating reminder for {row['title']}?\n" + describe(row, bot.now),
                               lambda _: remove(row), [row])
        pause = action == "pause"
        if pause == row["paused"]:
            return "That routine is already " + ("paused." if pause else "running.")
        changed = dict(row, paused=pause, missed=None)
        if not pause:
            changed["at"] = next_due(row, bot.now).isoformat()
        bot.db.change(changed)
        return ListReply([changed], [describe(changed, bot.now)], routines=True)

    def remove(row):
        bot.db.change(dict(row, deleted=True))
        return "Removed the repeating reminder for " + row["title"] + "."

    if len(rows) == 1:
        return apply(rows[0])
    bot.choice = rows, apply
    return "Which routine? Reply with a number.\n" + "\n".join(
        f"{i}. {describe(row, bot.now)}" for i, row in enumerate(rows, 1))


def route(bot, text, draft):
    low = text.lower()
    if draft:
        correction = re.fullmatch(r"(?:(?:make it|move it to|change it to|at) )?(" + TIME + r")", low)
        if correction:
            return propose(bot, draft[0], draft[1], correction[1], draft[2])
    if re.match(r"remind me\b", low) and REPEAT.search(text):
        return create(bot, text)
    if re.match(r"(?:remember to|don't let me forget to) ", low) and REPEAT.search(text):
        return create(bot, re.sub(r"^(?:remember to|don't let me forget to) ", "Remind me to ", text, flags=re.I))
    if re.fullmatch(r"(?:(?:list|show|show me) )?(?:my )?(?:routines|repeating reminders|recurring reminders)", low):
        rows = sorted(bot.db.rows("routine"), key=lambda r: (r["paused"], r["at"]))
        return ListReply(rows, [describe(r, bot.now) for r in rows], routines=True) if rows else "No routines yet. " + HINT
    m = re.fullmatch(r"(pause|resume|stop|delete|remove|cancel) (?:the |my )?(?:routine|repeating reminder|recurring reminder)(?: (?:for )?(.+))?", low)
    if m:
        return manage(bot, m[1], m[2] or "")
    return None


def tick(bot, now, quiet, notices, missed):
    """Coalesce missed days, advance once, and leave the task selection alone."""
    if quiet:
        return
    changed = []
    for row in bot.db.rows("routine"):
        at = instant(row["at"], now.tzinfo)
        if row["paused"] or at > now:
            continue
        late = now.timestamp() - at.timestamp() > 60
        if late:
            missed.append(row["title"])
        else:
            notices.append("Reminder · " + row["title"])
        changed.append(dict(row, at=next_due(row, now).isoformat(), missed=row["at"] if late else None))
    if changed:
        bot.db.save(*changed)
        bot.last_notice = changed[-1]["id"], now


def snooze(bot, row, delay):
    at = datetime.fromtimestamp(bot.now.timestamp() + 60 * delay, bot.now.tzinfo)
    if at >= instant(row["at"], bot.now.tzinfo):
        return "That reaches the next occurrence. Try a shorter snooze."
    bot.db.change(dict(row, at=at.isoformat(), missed=None))
    return "Snoozed until " + label(at.isoformat(), at.tzinfo) + ". Your usual time stays the same."
