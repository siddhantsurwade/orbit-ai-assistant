"""Extract fixed plans from reviewed speech or text. Never write during parsing."""
import re
from dataclasses import dataclass
from datetime import datetime, timedelta

from .dates import DAY, CLOCK, DURATION, duration, resolve, instant, clock

DATE = r"\b(?:next )?" + DAY + r"\b"
TIME = r"(?:" + CLOCK + r"|\b\d{1,2}:\d{2}\b)"
TIMING = re.compile(
    r"\b(?:scheduled|booked|planned|starts?|lasts?|will last|is going to last|"
    r"at|from|until|till|starting|between)\b|" + DATE + "|" + TIME +
    r"|\bfor (?=" + DURATION + ")", re.I)
INTRO = re.compile(
    r"^(?:(?:on )?" + DATE + r"[, ]+)?(?:please )?"
    r"(?P<verb>i have got|i have|i've got|i've|there's|there is|i'm busy|i am busy|"
    r"schedule|book|reserve|block(?: off)?|keep (?:me )?busy|add (?:an? )?event)\b"
    r"[, ]*(?P<body>.*)", re.I)
LASTS = re.compile(r"^(?:the |my |our |an? )?(.{1,100}?) (?:will last|lasts|is going to last|"
                   r"is scheduled|is booked|starts|runs from)\b", re.I)


@dataclass
class Draft:
    title: str
    created: datetime
    day: str = ""
    start: str = ""
    end: str = ""
    length: int = 0


def new_title(text):
    match = INTRO.match(text)
    if match:
        verb, body = match["verb"].lower(), match["body"]
        if verb in ("schedule", "book") and re.match(r"time for\b", body, re.I):
            return None
        # Leave time budgets and flexible task sessions to the work planner.
        if (re.match(DURATION, body, re.I) and verb not in ("block", "block off", "reserve")) or re.match(r"to\b", body, re.I):
            return None
        if not re.search(DATE + "|" + TIME + r"|\b(?:scheduled|booked|at|from|for)\b", text, re.I):
            return None
        if verb.startswith("block") or "busy" in verb or verb == "reserve":
            body = re.sub(r"^(?:my |the )?(?:time|slot|calendar)\b", "", body, flags=re.I)
            purpose = re.search(r"\bfor (?!" + DURATION + r")(?P<title>.+)", body, re.I)
            if purpose:
                body = purpose["title"]
        name = TIMING.split(body, 1)[0]
        name = re.sub(r"\b(?:on|for|is|starting)\s*$", "", name.strip(" ,."), flags=re.I)
        name = re.sub(r"^(?:a|an|my|the) ", "", name, flags=re.I)
    elif re.match(r"^(?:add|create|new|move|cancel|remove|delete|rename|remind|find|edit|show|list|set|what|when|reschedule)\b", text, re.I):
        return None
    elif match := LASTS.match(text):
        name = match[1]
        if name.lower() in ("it", "that", "this"):
            return None
    else:
        return None
    name = name.strip(" ,.") or "Busy"
    if len(name) > 200:
        raise ValueError("Please use a shorter event name.")
    return name[:1].upper() + name[1:]


def continue_plan(bot, text, previous):
    """Return a clarification, an exact interval for review, or None for other commands."""
    now = bot.now
    name = new_title(text)
    low = re.sub(r"\bhalf an hour\b", "30 minutes", text.lower())
    if name:
        plan = Draft(name, now)
        if previous and previous.title.casefold() == name.casefold() and LASTS.match(text):
            plan = previous
    elif previous and re.match(
            r"^(?:(?:it|that|this|it'll|it's|make it|for|from|at|on|until|till|to|ends?|"
            r"about|around|just|use that slot|actually|instead|then make it)\b|" + DATE + "|" + TIME + "|" + DURATION + ")", low):
        plan = previous
    else:
        return None
    if now - plan.created > timedelta(minutes=5):
        return "That plan expired. Please repeat the event and time."
    bot.focus = bot.session = None
    bot.event_draft = plan
    dates = {resolve(m[0], now) for m in re.finditer(DATE, low)}
    if len(dates) > 1:
        return "Which single day should I reserve?"
    if dates:
        plan.day = dates.pop()
    times = list(re.finditer(TIME, low))
    lengths = list(re.finditer(DURATION, low))

    def read_time(value):
        return instant(resolve(value, now, plan.day or now.date().isoformat(), True), now.tzinfo)

    # A speaker may give the start, then repeat it as part of a full range.
    if len(times) == 3 and read_time(times[0][0]) == read_time(times[1][0]):
        times.pop(0)
    if len(times) > 2 or len(lengths) > 1:
        return "Please give one start and end time, like 1 PM to 4 PM."
    if lengths:
        plan.length = duration(lengths[0][0])
        plan.end = ""
    if len(times) == 2:
        plan.start, plan.end = (m[0] for m in times)
        if not lengths:
            plan.length = 0
    elif times:
        prefix = low[:times[0].start()].rstrip()
        if re.search(r"\b(?:until|till|to|ends?(?: at)?)$", prefix) and not prefix.endswith("it to"):
            plan.end = times[0][0]
            if not lengths:
                plan.length = 0
        else:
            plan.start = times[0][0]
            if plan.length:
                plan.end = ""
    if not plan.day:
        return f"Which day should I keep free for {plan.title}?"
    if not plan.start:
        return f"What time does {plan.title} start? Include AM or PM."

    start = read_time(plan.start)
    if start < now:
        return "That start time has passed. What future day and time should I use?"
    if not plan.end and not plan.length:
        return f"{plan.title} starts {start:%A} at {clock(start)}. How long will it last?"
    if plan.end:
        length = int((read_time(plan.end) - start).total_seconds() // 60)
        if length <= 0:
            return "Please give an end time later on the same day."
        if plan.length and length != plan.length:
            return "The duration and end time disagree. What start and end times should I use?"
    else:
        length = plan.length
    # Retain the proposed duration for corrections until yes, no or another command.
    plan.length = length
    plan.end = ""
    return bot.planner.fixed(bot, plan.title, start, length)
