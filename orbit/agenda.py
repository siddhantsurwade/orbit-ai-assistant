"""Read-only day and availability questions. A deadline does not reserve time."""
from datetime import datetime, time, timedelta
import re

from .dates import clock, instant, resolve, duration, DURATION
from .events import DATE, TIME
from .replies import title
from . import focus, routines
from .dayplan import WINDOWS

DAY_VIEW = re.compile(
    r"(?:(?:list|show|show me|read|what's on|what is on|what's|what is) )?(?:my )?"
    r"(?:agenda|calendar|day|daily plan|plans|schedule)(?: (?:for |on )?(" + DATE + r"))?")
FREE = re.compile(r"^(?:when (?:am i|will i be) (?:free|available)|(?:show (?:my )?)?"
                  r"(?:free time|free slots|availability|open slots)|(?:am i|are we) (?:free|available)|"
                  r"do i have (?:time|" + DURATION + r"))(?:\b|$)")


class DayReply(str):
    """Plain transcript with additional day and narration hints for the desktop."""
    def __new__(cls, day, rows, source=""):
        heading = f"ORBIT agenda · {day:%A, %d %b}"
        if source:
            heading = f"Free time · {day:%A, %d %b}"
        lines = [heading, *rows]
        if source:
            lines.append(source)
        reply = super().__new__(cls, "\n".join(lines))
        reply.day, reply.rows, reply.source = day, rows, source
        items = [s.split(" · ")[0] if source and " · " in s else s for s in rows[:3]]
        speech = ". ".join(s.replace(" · ", ", ").replace(" – ", " to ") for s in items)
        if len(rows) > 3:
            speech += f". There are {len(rows) - 3} more on screen"
        reply.spoken = f"{'Free time' if source else 'Your agenda'} for {day:%A}. {speech}. {source}".strip()
        return reply


def items_for_day(planner, now, day):
    items = []
    start = datetime.combine(day, time.min, now.tzinfo)
    stop = start + timedelta(days=1)
    for a, b, row in planner.blocks(now):
        if b > start and a < stop:
            slot = f"{clock(a)} – {clock(b)}"
            pending = " · calendar pending" if row.get("_dirty") else ""
            if "worked" in row:
                pending = f" · {row['worked']} min logged" if row["worked"] else " · skipped"
            items.append((max(start, a), f"{slot} · {row['title']}{pending}"))
    for row in planner.active(now):
        if not row["due"]:
            continue
        due = instant(row["due"], now.tzinfo)
        if due.date() == day:
            prefix = "Any time" if len(row["due"]) == 10 else clock(due)
            items.append((due, f"{prefix} · Due · {title(row)}"))
    for alert in planner.db.rows("alert"):
        due = instant(alert["at"], now.tzinfo)
        if due.date() == day and alert["state"] in ("waiting", "held"):
            items.append((due, f"{clock(due)} · Remind · {alert['title']}"))
    for due, routine in routines.occurrences(planner.db, start, stop):
        items.append((due, f"{clock(due)} · Remind · {routine['title']} (repeats)"))
    timer = focus.active(planner.db, now)
    if timer and day == now.date():
        end = datetime.fromtimestamp(timer["end"], now.tzinfo)
        items.append((now, f"Now – {clock(end)} · {timer['name']}"))
    return [text for _, text in sorted(items)]


def events(planner, now, day):
    rows = items_for_day(planner, now, day)
    return DayReply(day, rows or ["No plans, reminders or deadlines here."])


def follow_up(bot, text):
    """Carry a recent availability question forward, never a change request."""
    asked, date, original, required = bot.last_availability
    if not 0 <= (bot.now - asked).total_seconds() < 300:
        return None
    match = re.fullmatch(r"(?:and|how about|what about|instead)[, ]+(.+)", text)
    if not match:
        return None
    change = match[1]
    if re.fullmatch(DATE, change):
        return re.sub(DATE, change, original) if re.search(DATE, original) else f"{original} {change}"
    if change in ("morning", "afternoon", "evening"):
        return f"do i have {required} minutes {date} {change}" if required else f"free time {date} {change}"
    if re.fullmatch(r"(?:(?:at|before|after) )?" + TIME, change):
        length = f" for {required} minutes" if required else ""
        return f"am i free {date} {change}{length}"
    return None


def route(planner, bot, text, gaps):
    due = re.fullmatch(r"(?:(?:what(?:'s| is)|what tasks are|which tasks are|show(?: me)?(?: my)? tasks) due|"
                       r"(?:show (?:my )?)?deadlines)(?: on| for)? (" + DATE + r")", text)
    if due:
        date = resolve(due[1], bot.now)
        rows = [row for row in planner.active(bot.now) if row["due"] and
                instant(row["due"], bot.now.tzinfo).date().isoformat() == date]
        return bot.listing(rows) if rows else "No open tasks due that day."
    match = DAY_VIEW.fullmatch(text)
    now = bot.now
    if match:
        date = resolve(match[1] or "today", now)
        return events(planner, now, instant(date, now.tzinfo).date())
    question = FREE.match(text)
    if not question:
        return None
    dates = {resolve(m[0], now) for m in re.finditer(DATE, text)}
    clocks = [m[0] for m in re.finditer(TIME, text)]
    lengths = list(re.finditer(DURATION, text))
    if len(dates) > 1 or len(clocks) > 2 or len(lengths) > 1:
        return "Ask about one day and one time range at a time."
    if len(clocks) < 2 and re.search(r"\b(?:between|to|and)\b", text):
        return "Give both times with AM or PM, for example 1 PM to 4 PM."
    qualifiers = re.sub(DATE, "", text)
    periods = re.findall(r"\b(morning|afternoon|evening)\b", qualifiers)
    if len(periods) > 1 or periods and clocks:
        return "Choose one time of day or give an exact time range."
    if re.search(r"\b(?:at|after|before|from|until|between)\b", qualifiers) and not clocks:
        return "Include AM or PM for the time you want to check."
    # Never silently interpret an unrecognized day or a partial time as today.
    rest = re.sub(DATE + "|" + TIME + "|" + DURATION, " ", text[question.end():])
    rest = re.sub(r"\b(?:(?:in the|this) )?(?:morning|afternoon|evening)\b", " ", rest)
    if re.sub(r"\b(?:free|on|for|at|after|before|from|until|between|and|to)\b", "", rest).strip(" ,.-"):
        return "Which day and time? Try “When am I free tomorrow after 3 PM?”"
    date = next(iter(dates), now.date().isoformat())
    day = instant(date, now.tzinfo).date()
    part = periods[0] if periods else ("evening" if "tonight" in text else "day")
    opening, closing = WINDOWS[part]
    start = datetime.combine(day, time(opening), now.tzinfo)
    stop = start.replace(hour=closing)
    required = duration(text)
    exact = False
    if clocks:
        times = [instant(resolve(v, now, date, True), now.tzinfo) for v in clocks]
        if len(times) == 2:
            start, stop = times
            exact = True
            if required and (stop - start) != timedelta(minutes=required):
                return "The duration and range disagree. Which times should I check?"
        elif re.search(r"\b(?:before|until)\b", text):
            stop = times[0]
        elif re.search(r"\b(?:after|from)\b", qualifiers):
            start = times[0]
        else:
            start = times[0]
            stop = start + timedelta(minutes=required or 1)
            exact = True
    if start >= stop or stop.date() != day:
        return "Choose a start and a later end on the same day."
    if not exact:
        # Never promise a partial minute as a whole available minute.
        rounded = now.replace(second=0, microsecond=0)
        start = max(start, rounded + timedelta(minutes=int(rounded < now)))
    if start < now or stop <= now or start >= stop:
        return "That window has passed. Try another day or specify a later time."
    intervals, known = planner.busy(start, stop, refresh=True)
    bot.last_availability = (now, date, text, required)
    intervals = sorted((a, b) for a, b in intervals if a < stop and b > start)
    source = "ORBIT and selected calendars" if known else "Only local plans checked"
    if exact:
        span = clock(start) if len(clocks) == 1 and not required else f"{clock(start)} – {clock(stop)}"
        if intervals:
            a, b = intervals[0]
            name = next((s["title"] for x, y, s in planner.blocks(now) if (x, y) == (a, b)), "Busy")
            return f"{day:%A} · {name} from {clock(a)} to {clock(b)}. {source}."
        return f"{day:%A} · Free at {span}. {source}."
    available = [(a, b) for a, b in gaps(start, stop, intervals)
                 if (b - a).total_seconds() >= 60 * max(required, 1)]
    lines = [f"{clock(a)} – {clock(b)} · {int((b-a).total_seconds()//60)} min" for a, b in available]
    return DayReply(day, lines or [f"No matching free time. Checked {clock(start)} to {clock(stop)}."], source + ".")
