"""Review ended work by explicit user report. Never infer attendance from time."""
from dataclasses import dataclass, replace
from datetime import datetime, time, timedelta
import re

from .dates import DURATION, clock, duration, instant, resolve
from .dayplan import WINDOWS, round_up
from .effort import budgets, MINUTE
from .events import DATE, TIME
from .replies import ListReply, title, when
from .store import record

REVIEW = {"catch me up", "review my work", "review work", "review sessions", "missed sessions",
          "show missed sessions", "show my missed sessions", "review my sessions", "what work did i miss"}
PROGRESS = {"progress", "my progress", "show progress", "show my progress", "work progress",
            "how am i doing", "how much work have i done"}
SKIPPED = re.compile(r"(?:i (?:missed|skipped)|reschedule|replan|make up) (?:my |the )?"
                     r"(?:(?:missed )?(?:work|sessions?|block)|(.+?) (?:session|block))")
PART = re.compile(r"(?:i (?:only )?(?:did|worked(?: for)?|managed|finished)|log|only) "
                  r"(?P<amount>" + DURATION + r")(?: (?:of|on|for) (?:my |the )?(?P<name>.+?)(?: session)?)?")
FULL = re.compile(r"(?:i (?:finished|completed|did)|log) (?:my |the )?(?:(.+?) )?(?:session|block)")
WINDOW = re.compile(r"(?:(?P<date>" + DATE + r") ?)?(?:(?P<part>morning|afternoon|evening) ?)?"
                    r"(?:(?P<mode>after|at|from) (?P<clock>" + TIME + r"))?")
MOVE = (r"(?:(?:can|could) you )?(?:please )?(?:move|shift|push|reschedule|rebook|schedule|fit) "
        r"(?:it|that|the rest|the remaining time)(?: in)?(?: to| for)? ")
COMBINED = re.compile(r"(.+?)[,. ]+(?:and |so )?" + MOVE + r"(.+)")


def window_text(text):
    """Normalize an exact spoken clock without relaxing the single-window grammar."""
    if re.fullmatch(TIME, text):
        return "at " + text
    return text


def recent(planner, now):
    """Only untouched, ended local work for an active, unambiguous task."""
    tasks = {r["id"]: r for r in planner.active(now) if not r.get("_conflict") and not r.get("_uncertain")}
    rows = [(a, s, tasks[s["task"]]) for a, b, s in planner.blocks(now)
            if s["task"] in tasks and now - timedelta(days=7) < b <= now
            and "worked" not in s and not any(s.get(k) for k in
                ("fixed", "series", "calendar", "_remote", "_uncertain", "_dirty", "_conflict"))]
    return sorted(rows, key=lambda item: item[0], reverse=True)


class Review(ListReply):
    def __new__(cls, entries):
        rows = [s for _, s, _ in entries]
        details = [f"{a:%a} {clock(a)} · {s['minutes']} min" for a, s, _ in entries]
        names = [title(t) for _, _, t in entries]
        lines = [f"{i}. {n} · {d}" for i, (n, d) in enumerate(zip(names, details), 1)]
        reply = super().__new__(cls, rows, lines)
        reply.names, reply.details = names, details
        reply.spoken = ("These sessions ended. How much did you finish? " + reply.spoken +
                        ". Say a number to review a session." if len(rows) > 1 else
                        f"How did {names[0]} go? How many minutes did you finish?")
        return reply


class Progress(ListReply):
    def __new__(cls, planner, now, tasks):
        amounts = budgets(planner, now, tasks)
        lines = []
        for task in tasks:
            budget = amounts[task["id"]]
            left = f"{budget.available} min to plan" if budget.estimate else "No estimate"
            lines.append(f"{title(task)} · {budget.worked} min logged · {budget.reserved} min booked · {left}")
        reply = super().__new__(cls, tasks, lines)
        reply.amounts = amounts
        return reply


@dataclass(frozen=True)
class Draft:
    session: dict
    task: dict
    created: datetime
    worked: int | None = None
    window: str = ""

    def valid(self, bot):
        return (self.created.tzinfo == bot.now.tzinfo and
                0 <= (bot.now - self.created).total_seconds() < 300 and
                all(bot.db.get(row["id"]) == row for row in (self.session, self.task)))


class WorkPreview(str):
    def __new__(cls, text, draft, slot, note):
        reply = super().__new__(cls, text)
        reply.draft, reply.slot = draft, slot
        reply.note = note
        report = f"{draft.worked} minutes on {title(draft.task)}" if draft.worked else f"{title(draft.task)} as missed"
        if slot:
            a, b = slot
            reply.spoken = (f"Should I log {report} and book {int((b-a) / MINUTE)} minutes "
                            f"on {a:%A} at {clock(a)}? The task will stay open.")
        else:
            reply.spoken = (f"{note} Should I log {report} and leave the task open?").strip()
        return reply


class ReviewPrompt(str):
    """The selected session is ready for a full, partial or missed report."""


def find_slot(bot, window, length, deadline, gaps):
    now = bot.now
    match = WINDOW.fullmatch(window)
    day = instant(resolve(match["date"], now), now.tzinfo).date() if match["date"] else now.date()
    part = match["part"] or ("evening" if match["date"] == "tonight" else "day")
    first, last = WINDOWS[part]
    start = datetime.combine(day, time(first), now.tzinfo)
    stop = start.replace(hour=last)
    exact = match["mode"] == "at"
    if match["clock"]:
        wanted = instant(resolve(match["clock"], now, day.isoformat(), True), now.tzinfo)
        if exact and (wanted < start or wanted < now):
            return None, "That time is outside the available hours."
        start = max(start, wanted)
    if not exact:
        start = max(start, round_up(now + 10 * MINUTE))
    if deadline:
        stop = min(stop, deadline)
    if start + length * MINUTE > stop:
        return None, "That won’t fit before the deadline or the end of the window."
    intervals, known = bot.planner.busy(start, stop, refresh=True)
    if (bot.planner.calendar or bot.db.enabled("session")) and not known:
        return None, "I couldn’t check your calendar."
    for a, b in gaps(start, stop, intervals):
        a = a if exact else round_up(a)
        end = a + length * MINUTE
        if end <= b and (not exact or a == start):
            return (a, end), ""
    return None, "No free slot fits that window."


def preview(bot, draft, gaps, log_only=False):
    if not draft.valid(bot):
        return "That review expired or changed. Say “review work” to refresh."
    session, task, now = draft.session, draft.task, bot.now
    worked, total = draft.worked, session["minutes"]
    name, old = title(task), when(session["start"], now)
    if worked is None or not 0 <= worked <= total:
        bot.work_draft = replace(draft, worked=None)
        return ReviewPrompt(f"{name} · {old}. How much of the {total} min did you finish? "
                            "Say “I did it”, “I missed it” or tell me how many minutes.")
    bot.work_draft = draft
    calendar = bot.planner.calendar
    budget = budgets(bot.planner, now, [task])[task["id"]]
    length = total - worked
    if task["estimate"]:
        length = min(length, max(0, budget.available - worked))
    elif budget.reserved:
        length = 0
    deadline = instant(task["due"], now.tzinfo) if task["due"] else None
    lines = [f"{name} · {old}", f"Log {worked} of {total} min and keep the task open?"]
    slot = None
    if log_only:
        lines.append("No new booking.")
    elif worked < total and not length:
        lines.append("Work already covered. No new booking.")
    elif length:
        slot, error = find_slot(bot, draft.window, length, deadline, gaps)
        if slot:
            a, b = slot
            lines.append(f"Also reserve {length} min locally on {a:%a %d %b}, {clock(a)} – {clock(b)}?")
        else:
            lines.append(error + " Log only, or try another window.")
    def related():
        return [s for s in bot.db.rows("session") if s["task"] == task["id"]]
    original = related()

    def commit(lead):
        if not draft.valid(bot) or original != related():
            return "That schedule changed. Please review work again."
        changes = [dict(session, worked=worked)]
        message = f"Logged {worked} min for {name}. The task is still open."
        if slot:
            if bot.planner.calendar is not calendar:
                return "Calendar changed. Nothing saved."
            current, checked = bot.planner.busy(a, b, refresh=True)
            if (calendar or bot.db.enabled("session")) and not checked:
                return "Calendar unavailable. Nothing saved."
            if a < bot.now or any(x < b and y > a for x, y in current):
                return "That slot is no longer free. Nothing saved. Say “review work”."
            new = record("session", task=task["id"], title=task["title"], start=a.isoformat(),
                         minutes=length, calendar=None)
            changes.append(new)
            message += f" Booked {length} min locally for {a:%A} at {clock(a)}."
            if lead:
                at = a - lead * MINUTE
                if at <= bot.now:
                    return "That reminder would be in the past. Nothing saved."
                changes.append(record("alert", task=task["id"], title=task["title"], session=new["id"],
                                      state="waiting", lead=lead, at=at.isoformat()))
                message += f" Reminder at {clock(at)}."
        elif lead:
            return "There’s no new session to remind you about. Nothing saved."
        bot.db.change(*changes)
        bot.focus, bot.session = task["id"], new["id"] if slot else None
        return message + " Say undo to reverse this review."

    text = bot.confirm("\n".join(lines), commit, [session, task])
    return WorkPreview(text, draft, slot, lines[2] if not slot and len(lines) > 2 else "")


def select(bot, gaps, entries, worked=None, review=False, window=""):
    if not entries:
        return "No local work sessions to review from the last seven days. Only open tasks are included."
    created = bot.now
    choices = {s["id"]: Draft(s, t, created, s["minutes"] if worked == "full" else worked, window)
               for _, s, t in entries}
    card = Review(entries)
    if len(entries) == 1:
        draft = next(iter(choices.values()))
        if not review:
            return preview(bot, draft, gaps)
        bot.work_draft = draft
    else:
        bot.choice = card.rows, lambda row: preview(bot, choices[row["id"]], gaps)
        if not review:
            return "Which work session? Say a number.\n" + str(card)
    return card


def route(bot, text, draft, gaps):
    if text in REVIEW:
        return select(bot, gaps, recent(bot.planner, bot.now), review=True)
    if text in PROGRESS:
        tasks = bot.planner.active(bot.now)
        return Progress(bot.planner, bot.now, tasks) if tasks else "No open tasks to track."
    window = ""
    combined = COMBINED.fullmatch(text)
    if combined and (SKIPPED.fullmatch(combined[1]) or PART.fullmatch(combined[1])):
        text, window = combined[1], window_text(combined[2])
        if not WINDOW.fullmatch(window):
            return "What time should I try? Include a day and AM or PM, like “tomorrow after 5 PM”."
    if draft:
        change = re.sub(r"^(?:how about|what about|make it|try|instead|actually) | instead$", "", text)
        change = window_text(re.sub("^" + MOVE, "", change))
        if text in ("i did it", "all of it", "the whole thing", "finished it", "i finished it"):
            return preview(bot, replace(draft, worked=draft.session["minutes"]), gaps)
        if text in ("i missed it", "missed it", "i skipped it", "none", "none of it", "reschedule it"):
            return preview(bot, replace(draft, worked=0), gaps)
        if re.fullmatch(DURATION, change):
            return preview(bot, replace(draft, worked=duration(change)), gaps)
        if draft.worked is not None:
            if text in ("log only", "just log it", "don't reschedule"):
                return preview(bot, draft, gaps, log_only=True)
            if change and WINDOW.fullmatch(change):
                if re.match(r"(after|at|from) ", change) and (day := re.match(DATE, draft.window)):
                    change = day[0] + " " + change
                return preview(bot, replace(draft, window=change), gaps)
    if m := SKIPPED.fullmatch(text):
        name, worked = m[1], 0
    elif m := PART.fullmatch(text):
        name, worked = m["name"], duration(m["amount"])
    elif m := FULL.fullmatch(text):
        name, worked = m[1], "full"
    elif m := re.fullmatch(r"i (?:missed|skipped) (?:my |the )?(.+)", text):
        name, worked = m[1], 0
        if not any(name in title(t).lower() for _, _, t in recent(bot.planner, bot.now)):
            return None
    else:
        return None
    if draft and not name:
        minutes = draft.session["minutes"] if worked == "full" else worked
        return preview(bot, replace(draft, worked=minutes, window=window or draft.window), gaps)
    entries = recent(bot.planner, bot.now)
    if name:
        entries = [item for item in entries if name in title(item[2]).lower()]
        if not entries:
            return "No recent local work session matches that name. Say “review work” to see the list."
    return select(bot, gaps, entries, worked, window=window)
