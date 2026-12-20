"""Short-lived choices for a collision. A choice only opens a fresh preview."""
from dataclasses import dataclass, replace
from datetime import datetime, time, timedelta
import re

from .dates import clock, instant, resolve
from .dayplan import round_up, WINDOWS
from .events import DATE, TIME, Draft as Event

MIN = timedelta(minutes=1)
SEARCH = re.compile(r"(?:find|suggest|show|give)(?: me)? (?:another time|another slot|other times|"
                    r"other options|an alternative|alternatives|a different time)|what else is free|"
                    r"when else(?: am i free| can i go| can we do it)?|other times|other options|"
                    r"anything (?:else|later|earlier)|(?:try )?(?:later|earlier)")
WINDOW = re.compile(r"(?:(?P<date>" + DATE + r") ?)?(?:(?P<part>morning|afternoon|evening) ?)?"
                    r"(?:(?P<mode>after|before) (?P<clock>" + TIME + r"))?")
PICK = re.compile(r"(?:(?:take|pick|choose|use|book|go with|let's do) )?(?:the |option |number )?"
                  r"(first|second|third|one|two|three|[1-3])(?: one| option)?")
NUMBERS = ("first", "second", "third", "one", "two", "three", "1", "2", "3")


@dataclass(frozen=True)
class Request:
    title: str
    start: datetime
    length: int
    created: datetime
    calendar: object
    existing: dict | None
    task: dict | None
    options: tuple = ()


class Conflict(str):
    pass


class Options(str):
    def __new__(cls, req, checked):
        slots = [(a, a + req.length * MIN) for a in req.options]
        lines = [f"{req.title} · {slots[0][0]:%A, %d %b}"]
        lines += [f"{i}. {clock(a)} – {clock(b)}" for i, (a, b) in enumerate(slots, 1)]
        source = "Calendar checked" if checked else "Local plans only"
        lines.append(source + ". Pick a number to preview.")
        reply = super().__new__(cls, "\n".join(lines))
        reply.slots, reply.title, reply.source = slots, req.title, source
        times = ", ".join(f"{i}, {clock(a)}" for i, (a, _) in enumerate(slots, 1))
        reply.spoken = f"For {req.title} on {slots[0][0]:%A}, I found these start times. {times}. Which one?"
        return reply


def conflict(bot, reason, title, start, length, existing=None, task=None):
    bot.alternatives = Request(title, start, length, bot.now, bot.planner.calendar, existing, task)
    reply = Conflict(reason + " Say “find another time” for options.")
    reply.spoken = reason + " I can look for other openings."
    return reply


def openings(bot, req, day, change, gaps):
    now = bot.now
    part = change["part"] or ("evening" if change["date"] == "tonight" else "day")
    first, last = WINDOWS[part]
    left = datetime.combine(day, time(first), now.tzinfo)
    right = left.replace(hour=last)
    left = max(left, round_up(now + 10 * MIN))
    if change["clock"]:
        bound = instant(resolve(change["clock"], now, day.isoformat(), True), now.tzinfo)
        if change["mode"] == "after":
            left = max(left, bound)
        else:
            right = min(right, bound)
    if req.task and req.task["due"]:
        right = min(right, instant(req.task["due"], now.tzinfo))
    length = req.length * MIN
    if left + length > right:
        return (), False
    exclude = req.existing and req.existing["id"]
    busy, known = bot.planner.busy(left, right, exclude, refresh=True)
    if (bot.planner.calendar or bot.db.enabled("session")) and not known:
        raise ValueError("I couldn’t check your calendar. Please try again when it’s available.")
    # Consider five-minute starts, ordered around the requested time.
    # Limit the result to distinct, nonoverlapping options.
    candidates = []
    for a, b in gaps(left, right, busy):
        a = round_up(a)
        while a + length <= b:
            if not req.existing or a != instant(req.existing["start"], now.tzinfo):
                candidates.append(a)
            a += 5 * MIN
    pivot = datetime.combine(day, req.start.time(), now.tzinfo)
    choices = []
    for a in sorted(candidates, key=lambda dt: (abs(dt - pivot), dt < pivot)):
        if all(abs(a - other) >= max(length, 30 * MIN) for other in choices):
            choices.append(a)
            if len(choices) == 3:
                break
    return tuple(choices), known


def route(bot, text, req, gaps):
    if not req:
        return None
    pick = PICK.fullmatch(text)
    adjust = re.sub(r"^(?:what about|how about|make it|try|find another time|suggest another time) | instead$", "", text)
    adjust = re.sub(r"^(?:move|shift|change|reschedule) (?:it|that) (?:to|for) ", "", adjust)
    search = SEARCH.fullmatch(text)
    if search:
        adjust = ("after " + clock(req.start).lower() if text.endswith("later") else
                  "before " + clock(req.start).lower() if text.endswith("earlier") else "")
    change = WINDOW.fullmatch(adjust)
    exact = re.fullmatch(r"(?:(?P<date>" + DATE + r") )?(?:at )?(?P<time>" + TIME + r")", adjust)
    if not (pick or change or exact):
        return None
    if (not 0 <= (bot.now - req.created).total_seconds() < 300 or
            req.created.tzinfo != bot.now.tzinfo or req.calendar is not bot.planner.calendar or
            any(r and bot.db.get(r["id"]) != r for r in (req.existing, req.task))):
        return "Those times expired or changed. Please repeat the request."
    if pick or exact:
        if exact:
            a = instant(resolve(adjust, bot.now, req.start.isoformat(), True), bot.now.tzinfo)
        else:
            index = NUMBERS.index(pick[1]) % 3
            if index >= len(req.options):
                bot.alternatives = req
                return "Please choose a listed number." if req.options else "Say “find another time” to get options."
            a = req.options[index]
        if req.task:
            return bot.planner.propose(bot, req.task, "", req.length, req.existing,
                                       window=(a, a + req.length * MIN), verified=True)
        if not req.existing:
            bot.event_draft = Event(req.title, bot.now, a.date().isoformat(), clock(a), length=req.length)
        return bot.planner.fixed(bot, req.title, a, req.length, req.existing, verified=True)
    day = instant(resolve(change["date"], bot.now), bot.now.tzinfo).date() if change["date"] else req.start.date()
    req = replace(req, start=datetime.combine(day, req.start.time(), bot.now.tzinfo), options=())
    bot.alternatives = req
    choices, known = openings(bot, req, day, change, gaps)
    if not choices:
        return f"No {req.length}-minute opening for {req.title} in that window. Try another day."
    bot.alternatives = replace(req, options=choices)
    return Options(bot.alternatives, known)
