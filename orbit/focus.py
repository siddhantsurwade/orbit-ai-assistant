"""A persistent personal countdown. Never writes an event or marks a task done."""
from datetime import datetime, timedelta
import math
import re

from .dates import DURATION, clock, duration
from .replies import title


def seconds(timer, now):
    if timer["end"] is None:
        return timer["left"]
    return max(0, math.ceil(timer["end"] - now))


def display(n):
    return f"{n // 60:02}:{n % 60:02}"


def active(db, now):
    timer = db.pref("focus_timer")
    return timer if timer and timer["end"] and timer["end"] > now.timestamp() else None


def finish(db, now):
    """Finalize once, even if the clock crossed the target while ORBIT was closed."""
    timer = db.pref("focus_timer")
    if not timer or seconds(timer, now.timestamp()):
        return
    summary = db.pref("focus_total", {})
    date = datetime.fromtimestamp(timer["end"], now.tzinfo).date().isoformat()
    if timer["kind"] == "Focus":
        summary = {"date": date, "minutes": timer["total"] // 60 +
                   (summary.get("minutes", 0) if summary.get("date") == date else 0)}
    db.settings(focus_timer=None, focus_total=summary)
    if timer["kind"] == "Break":
        return "Break finished. Ready for your next focus session?"
    return f"Focus finished · {timer['name']}. Say “take a break” for five minutes."


def route(planner, bot, text):
    if not re.match(r"^(?:focus\b|(?:start|pause|resume|stop|end|cancel|take) (?:a |my |the )?"
                    r"(?:\d+[ -]minutes? )?(?:focus|break|timer)\b|time left$|how much time is left$)", text):
        return None
    db, now = bot.db, bot.now
    timer = db.pref("focus_timer")
    if timer and not seconds(timer, now.timestamp()):
        finish(db, now)
        timer = None
    if text in ("focus stats", "focus today", "focus summary"):
        summary = db.pref("focus_total", {})
        n = summary.get("minutes", 0) if summary.get("date") == now.date().isoformat() else 0
        return f"You’ve finished {n} minutes of focus timers today."
    control = re.fullmatch(r"(pause|resume|stop|end|cancel) (?:the |my )?(focus|break|timer)(?: timer| session)?", text)
    if control or text in ("time left", "how much time is left", "focus status"):
        if not timer:
            return "No timer is running. Say “focus for 25 minutes” to start."
        if control and control[2] not in ("timer", timer["kind"].lower()):
            return f"Your current timer is a {timer['kind'].lower()} timer."
        left = seconds(timer, now.timestamp())
        if not control:
            state = "paused" if timer["end"] is None else "running"
            return f"{timer['name']} · {display(left)} left, {state}."
        if control[1] in ("stop", "end", "cancel"):
            db.settings(focus_timer=None)
            return "Timer stopped. No tasks were changed."
        if control[1] == "pause":
            db.settings(focus_timer=dict(timer, end=None, left=left))
            return f"Paused with {display(left)} left."
        if timer["end"] is not None:
            return "Your timer is already running."
        return begin(planner, now, timer, left)
    normalized = re.sub(r"(\d+)-minute\b", r"\1 minute", text)
    m = re.fullmatch(r"(?:(?:start|take) (?:a |my |the )?)?(?:(?P<front>" + DURATION +
                     r") )?(?P<kind>focus|break)(?: session| timer)?(?: on (?P<name>.+?))?"
                     r"(?: for (?P<back>" + DURATION + r"))?", normalized)
    if not m or m["front"] and m["back"] or m["kind"] == "break" and m["name"]:
        return "Try “focus on report for 25 minutes”, “take a break” or “pause timer”."
    if timer:
        return f"{timer['name']} has {display(seconds(timer, now.timestamp()))} left. Stop the timer first."
    kind = m["kind"].title()
    n = duration(m["front"] or m["back"] or "", 25 if kind == "Focus" else 5)
    if not 1 <= n <= 180:
        return "Choose a timer between 1 and 180 minutes."

    def start(row=None):
        at = bot.now
        length = n
        if kind == "Focus":
            for a, b, block in planner.blocks(at):
                if not a <= at < b or not block["task"] or block.get("_conflict"):
                    continue
                if row and row["id"] != block["task"]:
                    continue
                current = db.get(block["task"])
                if current and not current["deleted"]:
                    row = current
                    if not (m["front"] or m["back"]):
                        length = min(n, int((b - at).total_seconds() // 60))
                    if length < 1:
                        return "Less than a minute is left in this session. Try again when it ends."
                    break
        if row and row["status"] == "Done":
            return "That task is already complete."
        details = dict(kind=kind, name=title(row) if row else kind + " timer",
                       task=row and row["id"], total=length * 60)
        return begin(planner, at, details, length * 60)
    return bot.select(m["name"], start) if m["name"] else start()


def begin(planner, now, timer, left):
    end = datetime.fromtimestamp(now.timestamp() + left, now.tzinfo)
    own = None
    if timer["task"]:
        for a, b, block in planner.blocks(now):
            if a <= now < b and block["task"] == timer["task"] and not block.get("_conflict"):
                if end > b:
                    return f"That runs past your session ending at {clock(b)}. Choose a shorter timer."
                own = block["id"]
                break
    busy, known = planner.busy(now, end, exclude=own, refresh=True)
    for a, b in sorted(busy):
        if a >= end or b <= now:
            continue
        if a <= now:
            return f"You’re busy until {clock(b)}. I haven’t started the timer."
        gap = int((a - now).total_seconds() // 60)
        tip = f" Try {gap} minutes." if gap else ""
        return f"That overlaps a plan at {clock(a)}.{tip} I haven’t started the timer."
    planner.db.settings(focus_timer=dict(timer, end=end.timestamp(), left=left))
    note = " Only local plans checked." if planner.calendar and not known else ""
    return f"{timer['name']} · {display(left)}. I’ll finish at {clock(end)}.{note}"
