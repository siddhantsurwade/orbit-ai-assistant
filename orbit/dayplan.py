"""Preview a small, reversible local day plan. Never publish a batch of events."""
import re
from datetime import datetime, timedelta, time

from .dates import clock, instant, resolve
from .events import DATE, TIME
from .effort import budgets
from .replies import title
from .store import record

MINUTE = timedelta(minutes=1)
REQUEST = re.compile(
    r"(?:plan|organize|organise|map out|make a plan for)"
    r"(?: (?:the rest of )?(?:my |the )?(?P<part>day|morning|afternoon|evening))?"
    r"(?: (?:for |on )?(?P<date>" + DATE + r"))?(?: after (?P<after>" + TIME + r"))?")
WINDOWS = {"day": (8, 22), "morning": (8, 12), "afternoon": (12, 17), "evening": (17, 22)}
PRIORITY = {"Urgent": 0, "High": 1, "Normal": 2, "Low": 3}


def round_up(dt):
    base = dt.replace(minute=dt.minute // 5 * 5, second=0, microsecond=0)
    return base if base == dt else base + 5 * MINUTE


def candidates(planner, now, first, stop):
    # A task gets at most one suggested block on this date. An existing session
    # already counts, even if the task had no estimate.
    assigned = {s["task"] for a, _, s in planner.blocks(now)
                if a.date() == first.date() and "worked" not in s}
    work = []
    tasks = planner.active(now)
    amounts = budgets(planner, now, tasks)
    for row in tasks:
        if row["id"] in assigned or row.get("_conflict") or row.get("_uncertain"):
            continue
        due = instant(row["due"], now.tzinfo) if row["due"] else None
        if due and due <= first:
            continue
        length = min(25, amounts[row["id"]].available)
        if length:
            # Protect close deadlines first. Beyond this window prefer priority.
            key = (0, due, PRIORITY[row["priority"]]) if due and due <= stop else (
                1, PRIORITY[row["priority"]], due or stop.replace(year=9999, month=12, day=31))
            work.append((key, row, length, min(due, stop) if due else stop))
    return sorted(work, key=lambda item: item[0])


def route(planner, bot, text, gaps):
    match = REQUEST.fullmatch(text)
    if not match or not (match["part"] or match["date"]):
        return None
    now = bot.now
    date = resolve(match["date"] or "today", now)
    day = instant(date, now.tzinfo).date()
    first, last = WINDOWS[match["part"] or "day"]
    start = datetime.combine(day, time(first), now.tzinfo)
    stop = start.replace(hour=last)
    if match["after"]:
        start = max(start, instant(resolve(match["after"], now, date, True), now.tzinfo))
    start = max(start, round_up(now + 10 * MINUTE))
    if start >= stop:
        return "That planning window has passed. Try “plan tomorrow”."
    work = candidates(planner, now, start, stop)
    if not work:
        return ("No open tasks need a new block in that window. Check overdue tasks with “missed”, "
                "or add a task first.")
    calendar = planner.calendar
    busy, known = planner.busy(start, stop, refresh=True)
    if (calendar or planner.db.enabled("session")) and not known:
        return "I couldn’t verify your selected calendars. Try planning again when they’re available."
    slots = []
    intervals = list(busy)
    for _, row, length, deadline in work:
        for a, b in gaps(start, deadline, intervals):
            a = round_up(a)
            end = a + length * MINUTE
            if end <= b:
                slots.append((a, end, row, length))
                intervals.append((a - 5 * MINUTE, end + 5 * MINUTE))
                break
        if len(slots) == 3:
            break
    if not slots:
        return "No matching blocks fit before the deadlines. Try shorter estimates or an earlier window."
    slots.sort(key=lambda item: item[0])
    selected = {row["id"] for _, _, row, _ in slots}

    def reservations():
        return [s for s in planner.db.rows("session") if s["task"] in selected]

    existing = reservations()

    def commit(lead):
        if lead:
            return "No blocks saved. Plan the day first, then add a reminder to an individual session."
        if planner.calendar is not calendar or bot.now.tzinfo != now.tzinfo:
            return "Your calendar or time zone changed. Please ask me to plan again."
        if reservations() != existing:
            return "Your work schedule changed. Please ask me to plan again."
        current, checked = planner.busy(start, stop, refresh=True)
        if (calendar or planner.db.enabled("session")) and not checked:
            return "Calendar unavailable. I haven’t saved any blocks."
        if any(a < bot.now or any(x < b and y > a for x, y in current) for a, b, _, _ in slots):
            return "That time is no longer free. Nothing saved. Ask me to plan again."
        sessions = [record("session", title=row["title"], task=row["id"], calendar=None,
                           start=a.isoformat(), minutes=length) for a, _, row, length in slots]
        # A single SQLite transaction also records one undo group.
        planner.db.change(*sessions)
        bot.session, bot.focus = sessions[0]["id"], sessions[0]["task"]
        count = "one block" if len(slots) == 1 else f"{len(slots)} blocks"
        return (f"Saved {count} locally for {day:%A}. First up is {title(slots[0][2])} "
                f"at {clock(slots[0][0])}. Say undo to remove this plan.")

    total = sum(n for _, _, _, n in slots)
    lines = [f"{day:%A, %d %b} · {total} min of work"]
    lines.extend(f"{clock(a)} – {clock(b)} · {title(row)}" for a, b, row, _ in slots)
    lines.append("Save this plan in ORBIT only?")
    return bot.confirm("\n".join(lines), commit, [row for _, _, row, _ in slots])
