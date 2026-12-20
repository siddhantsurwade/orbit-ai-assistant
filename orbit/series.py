"""Finite local appointment series with explicit dates and one grouped undo."""
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
import re
from uuid import uuid4

from .dates import clock, instant, resolve, duration, DURATION, WORDS
from .events import DATE, TIME, INTRO
from .routines import CADENCE, REPEAT, days_for, frequency
from .store import record

MIN = timedelta(minutes=1)
HINT = "Try “I have a lab every Monday from 9 AM to 11 AM for 3 weeks”. Choose one to four weeks."
WEEKS = re.compile(r"\bfor (?:the )?(?:next )?(\d+|one|two|three|four|a) weeks?\b", re.I)


@dataclass(frozen=True)
class Draft:
    created: datetime
    title: str
    days: list
    weeks: int
    start: str = ""
    minutes: int = 0


def minutes_at(text):
    dt = datetime.fromisoformat(resolve(text, datetime(2000, 1, 1, tzinfo=timezone.utc), "2000-01-01", True))
    return dt.hour * 60 + dt.minute


def parse(text, now):
    periods = list(WEEKS.finditer(text))
    cadences = list(CADENCE.finditer(text))
    if len(periods) > 1 or len(cadences) != 1:
        raise ValueError(HINT)
    count = periods[0][1].lower() if periods else "4"
    weeks = int(count) if count.isdigit() else WORDS.get(count, 1)
    if not 1 <= weeks <= 4:
        raise ValueError(HINT)
    days = days_for(cadences[0][0])
    body = WEEKS.sub(" ", CADENCE.sub(" ", text)).strip(", ")
    intro = INTRO.match(body)
    if not intro:
        raise ValueError(HINT)
    body = intro["body"]
    times = [m[0] for m in re.finditer(TIME, body, re.I)]
    lengths = list(re.finditer(DURATION, body, re.I))
    if len(times) > 2 or len(lengths) > 1 or re.search(DATE, body, re.I):
        raise ValueError(HINT)
    length = duration(body)
    if len(times) == 2:
        span = minutes_at(times[1]) - minutes_at(times[0])
        if span <= 0 or length and length != span or not re.search(r"\b(?:to|until|till|and)\b", body, re.I):
            raise ValueError("Give one matching start and end time on the same day.")
        length = span
    body = re.sub(r"\b(?:for )?" + DURATION, " ", body, flags=re.I)
    body = re.sub(r"(?:\b(?:at|from|between|to|until|till|and) )?" + TIME, " ", body, flags=re.I)
    name = re.sub(r"^(?:a|an|the|my) ", "", " ".join(body.strip(" ,").split()), flags=re.I)
    if (not 1 <= len(name) <= 200 or REPEAT.search(name) or
            re.search(r"\b(?:except|starting|until|before|after|from|at|between|through|weeks?)\b", name, re.I)):
        raise ValueError(HINT)
    return Draft(now, name[:1].upper() + name[1:], days, weeks, times[0] if times else "", length)


def describe_dates(dates):
    return ", ".join(f"{d:%d %b}" for d in dates)


def preview(bot, draft):
    now, planner = bot.now, bot.planner
    if not 0 <= (now - draft.created).total_seconds() < 300 or now.tzinfo != draft.created.tzinfo:
        return "The series preview expired. Please repeat the schedule."
    bot.series_draft = draft
    if not draft.start:
        return f"What time does {draft.title} start? Include AM or PM."
    if not draft.minutes:
        return f"How long does each {draft.title} last?"
    if minutes_at(draft.start) + draft.minutes >= 1440:
        return "Choose a start and end on the same day."
    # First eligible occurrence at or after now, followed by whole local weeks.
    day = now.date() + timedelta(days=int(minutes_at(draft.start) <= now.hour * 60 + now.minute))
    dates = []
    for i in range(draft.weeks * 7):
        current = day + timedelta(days=i)
        if current.weekday() not in draft.days:
            continue
        start = instant(resolve(draft.start, now, current.isoformat(), True), now.tzinfo)
        end = start + draft.minutes * MIN
        if (start.utcoffset() != end.utcoffset() or end.replace(fold=1).utcoffset() != end.utcoffset()):
            return "A clock change affects this series. Choose another hour."
        dates.append((start, end))
    first, last = dates[0][0], dates[-1][1]
    calendar = planner.calendar

    def availability():
        busy, checked = planner.busy(first, last, refresh=True)
        if (calendar or planner.db.enabled("session")) and not checked:
            raise ValueError("Calendar unavailable. No series saved.")
        return [a for a, b in dates if any(x < b and y > a for x, y in busy)]

    conflicts = availability()
    accepted = [a for a, _ in dates if a not in conflicts]
    if not accepted:
        return "All those dates are busy. Try another time."
    message = [f"{draft.title} · {frequency(draft.days)}",
               f"{clock(first)} – {clock(dates[0][1])} · {draft.weeks} " + ("week" if draft.weeks == 1 else "weeks"),
               "Reserve " + describe_dates(accepted) + "."]
    if conflicts:
        message.append("Skip busy dates · " + describe_dates(conflicts) + ".")
    message.append(f"Save {len(accepted)} appointments locally?")

    def commit(lead):
        if (planner.calendar is not calendar or bot.now.tzinfo != now.tzinfo or
                availability() != conflicts or accepted[0] <= bot.now):
            return "Availability changed. Please request the series again."
        if lead and accepted[0].timestamp() - lead * 60 <= bot.now.timestamp():
            return "The first reminder would be in the past. Nothing saved."
        group = uuid4().hex
        sessions = [record("session", task=None, fixed=True, title=draft.title, calendar=None,
                           series=group, start=a.isoformat(), minutes=draft.minutes) for a in accepted]
        alerts = []
        if lead:
            for a, session in zip(accepted, sessions):
                at = datetime.fromtimestamp(a.timestamp() - lead * 60, now.tzinfo)
                alerts.append(record("alert", task=None, session=session["id"], title=draft.title,
                                     at=at.isoformat(), lead=lead, state="waiting"))
        planner.db.change(*sessions, *alerts)
        bot.focus, bot.session = None, sessions[0]["id"]
        reminder = f" I’ll remind you {lead} minutes before each." if lead else ""
        return f"Reserved {len(sessions)} appointments for {draft.title} locally.{reminder} Say undo to remove this plan."
    return bot.confirm("\n".join(message), commit, [])


def series_groups(bot):
    groups = {}
    for a, _, row in sorted(bot.planner.blocks(bot.now), key=lambda entry: entry[0]):
        if row.get("series") and a > bot.now and not row.get("calendar"):
            groups.setdefault(row["series"], []).append(row)
    return groups


def summary(rows, now):
    dates = [instant(row["start"], now.tzinfo) for row in rows]
    return f"{rows[0]['title']} · {len(rows)} upcoming · next {dates[0]:%a, %d %b} at {clock(dates[0])}"


def cancel(bot, name):
    matches = [rows for rows in series_groups(bot).values() if name in rows[0]["title"].lower()]
    if not matches:
        return "No matching future appointments. Say “list series”."

    def confirm(first):
        rows = series_groups(bot).get(first["series"], [])
        if not rows or first != rows[0]:
            return "This series changed. Please ask again."
        def commit(_):
            if rows != series_groups(bot).get(first["series"]):
                return "This series changed. Nothing removed."
            bot.db.change(*(dict(row, deleted=True) for row in rows))
            return f"Removed {len(rows)} future appointments and their alerts. Say undo to restore."
        return bot.confirm("Remove all future appointments and alerts for " + summary(rows, bot.now) + "?", commit, rows)

    if len(matches) == 1:
        return confirm(matches[0][0])
    bot.choice = [rows[0] for rows in matches], confirm
    return "Which series? Reply with a number.\n" + "\n".join(
        f"{i}. {summary(rows, bot.now)}" for i, rows in enumerate(matches, 1))


def route(bot, text, draft):
    low = text.lower()
    if low in ("list series", "show series", "show my series", "list repeating events"):
        return "\n".join(summary(rows, bot.now) for rows in series_groups(bot).values()) or "No upcoming series."
    if match := re.fullmatch(r"(?:cancel|remove|delete) (?:the )?series(?: (.+))?", low):
        return cancel(bot, match[1] or "")
    if draft:
        if match := re.fullmatch(r"(?:(?:make it|at|move it to|what about) )?(" + TIME + ")", low):
            return preview(bot, replace(draft, start=match[1]))
        if re.fullmatch(r"(?:for )?" + DURATION, low):
            return preview(bot, replace(draft, minutes=duration(low)))
        if match := WEEKS.fullmatch(low):
            count = int(match[1]) if match[1].isdigit() else WORDS.get(match[1], 1)
            if 1 <= count <= 4:
                return preview(bot, replace(draft, weeks=count))
            return HINT
    if REPEAT.search(text) and (INTRO.match(text) or INTRO.match(CADENCE.sub("", text).strip(" ,"))):
        return preview(bot, parse(text, bot.now))
    return None
