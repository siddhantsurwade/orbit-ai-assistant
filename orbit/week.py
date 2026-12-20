"""Week summaries and local, reversible multi-day work proposals."""
from datetime import datetime, timedelta, time
from dataclasses import dataclass, replace
import re

from . import agenda
from .dates import clock, instant, resolve
from .dayplan import PRIORITY, round_up
from .effort import budgets
from .events import TIME
from .replies import title
from .store import record

DAY = timedelta(days=1)
MIN = timedelta(minutes=1)
PER_DAY, MAX_BLOCKS = 3, 12
RANGE = r"(?:my week|this week|next week|the next (?:7|seven) days|week)"
VIEW = re.compile(r"(?:(?:show(?: me)?|read|what's on|what do i have|what's planned for|"
                  r"what is on|what's coming up|what does) )?(?:(?:my )?(?:agenda|schedule|calendar) (?:for )?)?"
                  r"(" + RANGE + r")(?: look like| at a glance| ahead)?")
PLAN = re.compile(r"(?:plan|organize|organise|map out|make a plan for) (" + RANGE + r")(.*)")
AFTER = re.compile(r"(?:start(?:ing)? |only )?(?:after|from) (" + TIME + r")")
WEEKDAYS = r"(?:only (?:on )?weekdays|weekdays only|(?:keep |leave )?(?:the )?weekends? (?:free|clear)|skip (?:the )?weekends?|no weekends)"


def first_day(period, today):
    monday = today - today.weekday() * DAY
    if period == "next week":
        return monday + 7 * DAY
    return monday if period == "this week" else today


class WeekView(str):
    """Seven dates, each linked to its own read-only ORBIT agenda."""
    def __new__(cls, planner, now, period):
        start = first_day(period, now.date())
        days = [start + i * DAY for i in range(7)]
        items = [agenda.items_for_day(planner, now, day) for day in days]
        heading = f"{start:%d %b} – {days[-1]:%d %b}"
        lines = [f"{d:%a %d} · " + (" / ".join(rows) if rows else "Clear") for d, rows in zip(days, items)]
        reply = super().__new__(cls, "ORBIT week · " + heading + "\n" + "\n".join(lines))
        reply.heading, reply.days, reply.items = heading, days, items
        reply.today = now.date()
        reply.period = period if period in ("this week", "next week") else "my week"
        count = sum(map(len, items))
        peak = max(range(7), key=lambda i: len(items[i]))
        reply.spoken = (f"You have {count} scheduled items, reminders and deadlines in ORBIT. "
                        f"{days[peak]:%A} has the most, with {len(items[peak])}." if count else
                        "Your week in ORBIT is clear.")
        return reply


class WeekProposal(str):
    """The complete proposal stays visible while narration summarizes its size."""

    def __new__(cls, text, slots, minutes, left, request):
        reply = super().__new__(cls, text)
        reply.slots = [(a, b, title(row)) for a, b, row, _ in slots]
        reply.weekdays, reply.minutes, reply.left = request.weekdays, minutes, left
        a, _, name = reply.slots[0]
        warning = f" {left} minutes remain unscheduled." if left else ""
        reply.spoken = (f"I found {len(slots)} blocks for {minutes} minutes of work. "
                        f"First is {name}, {a:%A} at {clock(a)}.{warning} "
                        "Review the times on screen. Should I save them locally?")
        return reply


@dataclass(frozen=True)
class Request:
    period: str
    start: time = time(8)
    weekdays: bool = False

    def revise(self, text, now):
        text = text.strip(" ,")
        m = re.search(WEEKDAYS, text)
        weekdays = self.weekdays
        if m:
            weekdays = True
            text = (text[:m.start()] + text[m.end():]).strip(" ,")
            text = re.sub(r"^and | and$", "", text)
        elif text in ("include weekends", "include the weekend"):
            return replace(self, weekdays=False)
        start = self.start
        if text:
            change = AFTER.fullmatch(text)
            if not change:
                return None
            iso = resolve(change[1], now, now.date().isoformat(), True)
            start = instant(iso, now.tzinfo).time()
            if not time(8) <= start < time(22):
                raise ValueError("Choose a weekly start from 8 AM to before 10 PM.")
        return replace(self, start=start, weekdays=weekdays)


def work_remaining(planner, now):
    """Subtract existing reservations once. Unestimated tasks get one 25-minute block."""
    tasks = planner.active(now)
    amounts = budgets(planner, now, tasks)
    work = []
    for row in tasks:
        if row.get("_conflict") or row.get("_uncertain"):
            continue
        due = instant(row["due"], now.tzinfo) if row["due"] else None
        if due and due <= now:
            continue
        left = amounts[row["id"]].available
        if left > 0:
            work.append([row, due, left])
    return work


def allocate(work, windows, busy, gaps):
    slots = []
    for index, (start, end) in enumerate(windows):
        today = {}
        intervals = list(busy)
        capacity = {}

        def future_minutes(deadline):
            # Optimistic upper bound after today, capped by the daily block
            # budget. Share it between tasks with the same deadline.
            if deadline not in capacity:
                free = 0
                for a, b in windows[index + 1:]:
                    if a >= deadline:
                        break
                    daily = sum(max(0, int((y - round_up(x)) / MIN))
                                for x, y in gaps(a, min(deadline, b), busy))
                    free += min(daily, PER_DAY * 50)
                capacity[deadline] = free
            return capacity[deadline]

        while sum(today.values()) < PER_DAY and len(slots) < MAX_BLOCKS:
            # Cover imminent deadlines first. Otherwise distribute work across
            # tasks before proposing a second block for the same task.
            def rank(item):
                row, due, left = item
                urgent = due and (due <= end or future_minutes(due) < left)
                if urgent:
                    return (0, due, PRIORITY[row["priority"]])
                return (1, today.get(row["id"], 0), due is None, due or end, PRIORITY[row["priority"]])
            for item in sorted(work, key=rank):
                row, due, left = item
                if not left or (due and due <= start):
                    continue
                stop = min(due, end) if due else end
                for a, b in gaps(start, stop, intervals):
                    a = round_up(a)
                    length = min(left, int((b - a) / MIN), 50)
                    if length < min(10, left):
                        continue
                    b = a + length * MIN
                    slots.append((a, b, row, length))
                    item[2] -= length
                    today[row["id"]] = today.get(row["id"], 0) + 1
                    intervals.append((a - 5 * MIN, b + 5 * MIN))
                    break
                else:
                    continue
                break
            else:
                break
    return sorted(slots, key=lambda s: s[0])


def propose(planner, bot, request, gaps):
    now = bot.now
    start = first_day(request.period, now.date())
    windows = []
    for i in range(7):
        day = start + i * DAY
        if request.weekdays and day.weekday() > 4:
            continue
        a = datetime.combine(day, request.start, now.tzinfo)
        b = a.replace(hour=22, minute=0)
        a = max(a, round_up(now + 10 * MIN))
        if a < b:
            windows.append((a, b))
    if not windows:
        return "No planning hours left in that week. Try “plan next week”."
    work = work_remaining(planner, now)
    if not work:
        return "No unscheduled work found. Add a task with an estimate or check “missed”."
    first, last = windows[0][0], windows[-1][1]
    calendar = planner.calendar
    busy, known = planner.busy(first, last, refresh=True)
    if (calendar or planner.db.enabled("session")) and not known:
        return "I couldn’t check your calendar. No weekly blocks saved."
    slots = allocate(work, windows, busy, gaps)
    if not slots:
        return "No work fits those hours before your deadlines. Try planning an earlier window."
    rows = {r["id"]: r for _, _, r, _ in slots}
    def reservations():
        return [s for s in planner.db.rows("session") if s["task"] in rows]
    existing = reservations()

    def commit(lead):
        if lead:
            return "No blocks saved. Add reminders to individual sessions after planning."
        if planner.calendar is not calendar or bot.now.tzinfo != now.tzinfo or existing != reservations():
            return "Your schedule changed. Please ask me to plan again."
        current, checked = planner.busy(first, last, refresh=True)
        if (calendar or planner.db.enabled("session")) and not checked:
            return "Calendar unavailable. No weekly blocks saved."
        if any(a < bot.now or any(x < b and y > a for x, y in current) for a, b, _, _ in slots):
            return "A time is no longer available. Nothing saved. Ask me to plan again."
        sessions = [record("session", task=r["id"], title=r["title"], start=a.isoformat(),
                           minutes=n, calendar=None) for a, _, r, n in slots]
        planner.db.change(*sessions)
        bot.session, bot.focus = sessions[0]["id"], sessions[0]["task"]
        return f"Saved {len(slots)} work blocks locally. Say undo to remove this plan."

    bot.week_draft = request, now
    minutes = sum(n for _, _, _, n in slots)
    header = "Weekdays" if request.weekdays else "Week plan"
    lines = [f"{header} · {minutes} min · {len(slots)} blocks"]
    lines.extend(f"{a:%a %d} · {clock(a)} – {clock(b)} · {title(r)}" for a, b, r, _ in slots)
    left = sum(n for _, _, n in work)
    if left:
        lines.append(f"{left} min of work still unscheduled.")
    lines.append("Save these blocks in ORBIT only?")
    preview = bot.confirm("\n".join(lines), commit, list(rows.values()))
    return WeekProposal(preview, slots, minutes, left, request)


def route(planner, bot, text, draft, gaps):
    match = VIEW.fullmatch(text)
    if match:
        return WeekView(planner, bot.now, match[1])
    match = PLAN.fullmatch(text)
    if match:
        request = Request(match[1]).revise(match[2], bot.now)
        if not request:
            return "Try “plan my week after 4 PM” or “plan next week, weekdays only”."
        return propose(planner, bot, request, gaps)
    if draft:
        correction = re.sub(r"^(?:actually|no|instead)[, ]+| instead$", "", text)
        revised = draft[0].revise(correction, bot.now)
        if revised:
            if not 0 <= (bot.now - draft[1]).total_seconds() < 300:
                return "The weekly proposal expired. Please ask again."
            return propose(planner, bot, revised, gaps)
    return None
