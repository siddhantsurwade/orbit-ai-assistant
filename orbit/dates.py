"""Deterministic English and Romanized Hindi dates. Date-only values stay date-only."""
import re
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

DAYS = "monday tuesday wednesday thursday friday saturday sunday".split()
WORDS = dict(zip("one two three four five six seven eight nine ten eleven twelve".split(), range(1, 13)))
DAY = (r"(?:(?:the )?day after tomorrow|today|tonight|tomorrow|kal|aaj|" + "|".join(DAYS) +
       r"|in (?:a|\d+|" + "|".join(WORDS) + r") days?|\d{4}-\d{2}-\d{2})")
# Whisper commonly inserts dots and spaces into AM/PM. Keep three capture
# groups so the same clock pattern also works in reminder and session commands.
CLOCK = (r"(?<![\w-])(\d{1,2}|" + "|".join(WORDS)
         + r")(?::(\d{2}))?\s*([ap]\.?\s*m|baje)\b\.?")
# The clock suffix "AM" must never become "a" + "m" (one minute).
LENGTHS = {**WORDS, "fifteen": 15, "twenty": 20, "twenty five": 25, "thirty": 30,
           "forty": 40, "forty five": 45, "fifty": 50, "sixty": 60, "ninety": 90}
DURATION = (r"\b(?!a\.?\s*m\b)(an?|half(?: an)?|" + "|".join(LENGTHS).replace(" ", "[ -]") +
            r"|\d+)\s*(hours?|hrs?|minutes?|mins?|h|m|ghante?)\b")
HOURS = r"(?:an?|[0-9]+|" + "|".join(WORDS) + r")"
COMPOUND = re.compile(r"\b(" + HOURS + r") (?:and a half hours?|hours? and a half)\b|"
                      r"\b(" + HOURS + r")\s*(?:hours?|hrs?|h)(?:,? (?:and )?|(?=\d))("
                      + DURATION + r")", re.I)


def normalize_duration(text):
    """Reduce a single hours-plus-minutes span without adding unrelated times."""
    text = re.sub(r"\b(\d+h)(?=\d+m(?:in(?:ute)?s?)?\b)", r"\1 ", text, flags=re.I)
    def combine(match):
        hours = duration((match[1] or match[2]) + " hours")
        if match[1]:
            return f"{hours + 30} minutes"
        if not match[5].lower().startswith("m"):
            return match[0]
        return f"{hours + duration(match[3])} minutes"
    return COMPOUND.sub(combine, text)


def duration(text, default=0):
    match = re.search(DURATION, text, re.I)
    if not match:
        return default
    n, unit = (s.lower() for s in match.groups())
    value = int(n) if n.isdigit() else LENGTHS.get(n.replace("-", " "), 0.5 if n.startswith("half") else 1)
    mins = int(value * (1 if unit.startswith("m") else 60))
    if not 1 <= mins <= 10080:
        raise ValueError("Choose a duration from 1 minute to 168 hours.")
    return mins


def zone(db):
    return ZoneInfo(db.pref("timezone", "Asia/Kolkata"))


def instant(s, tz):
    if len(s) == 10:
        return datetime.combine(date.fromisoformat(s), time.max, tz)
    return datetime.fromisoformat(s).astimezone(tz)


def clock(dt):
    return dt.strftime("%I:%M %p").lstrip("0").replace(":00 ", " ")


def label(s, tz):
    if not s:
        return "no deadline"
    dt = instant(s, tz)
    return dt.strftime("%A, %d %b %Y") + (" at " + clock(dt) if len(s) > 10 else "")


def resolve(text, now, base=None, require_time=False):
    text = text.lower().strip(" .?!")
    day = re.search(r"\b(" + DAY + r")\b", text)
    timed = re.search(CLOCK, text) or re.search(r"\b(\d{1,2}):(\d{2})\b()", text)
    if not day and not timed:
        raise ValueError("Which date or time? Try Friday at 5 PM or 2027-02-15.")
    d = now.date()
    if day:
        word = day[1]
        if word in ("tomorrow", "kal"):
            d += timedelta(days=1)
        elif word.endswith("day after tomorrow"):
            d += timedelta(days=2)
        elif word.startswith("in "):
            amount = word.split()[1]
            d += timedelta(days=int(amount) if amount.isdigit() else WORDS.get(amount, 1))
        elif word in DAYS:
            delta = (DAYS.index(word) - d.weekday()) % 7
            d += timedelta(days=delta or (7 if "next " in text else 0))
        elif "-" in word:
            d = date.fromisoformat(word)
    elif base:
        d = instant(base, now.tzinfo).date()
    if not timed:
        if require_time or re.search(r"\bat\b|\b\d{1,2}\b(?!-)", re.sub(DAY, "", text)):
            raise ValueError("What time? Include AM or PM, for example 7 PM.")
        return d.isoformat()
    h = int(timed[1]) if timed[1].isdigit() else WORDS[timed[1]]
    m, ap = int(timed[2] or 0), re.sub(r"[.\s]", "", timed[3])
    if ap == "baje":
        if re.search(r"shaam|sham|raat|dopahar", text):
            ap = "pm"
        elif re.search(r"subah", text):
            ap = "am"
        else:
            raise ValueError("Is that AM or PM?")
    if ap:
        if not 1 <= h <= 12:
            raise ValueError("Please check that time.")
        h = h % 12 + 12 * (ap == "pm")
    result = datetime.combine(d, time(h, m), now.tzinfo)
    if not day and not base and result < now:
        raise ValueError("That time has passed. Did you mean tomorrow?")
    if (datetime.fromtimestamp(result.timestamp(), now.tzinfo) != result
            or result.replace(fold=1).utcoffset() != result.utcoffset()):
        raise ValueError("Clock change at this time. Choose another hour.")
    return result.isoformat()
