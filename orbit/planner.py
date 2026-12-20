"""Time budgets, confirmed work blocks and persistent local alerts."""
import re
from datetime import datetime, timedelta, time
from .dates import DAY, CLOCK, DURATION, duration, resolve, clock, label, instant
from .store import record, task
from .commands import clean
from .events import continue_plan, DATE, TIME
from .effort import budgets
from . import agenda, dayplan, focus, routines, week, recovery, alternatives
from .replies import title as task_title, when as friendly_time

MIN = timedelta(minutes=1)


def minutes(delta):
    return max(0, int(delta.total_seconds() // 60))


def span(start, end):
    return f"{start:%A, %d %b} from {clock(start)} to {clock(end)}"


def gaps(start, end, busy):
    cursor = start
    for a, b in sorted(busy):
        if cursor >= end:
            break
        if a > cursor:
            yield cursor, min(a, end)
        cursor = max(cursor, b)
    if cursor < end:
        yield cursor, end


def alarm(row, when, **kwargs):
    return record("alert", task=row["id"] if row["kind"] == "task" else None,
                  title=row["title"], at=when.isoformat(),
                  state="waiting", **kwargs)


class Planner:
    def __init__(self, db, calendar=None):
        self.db, self.calendar = db, calendar
        self.cache = None

    def blocks(self, now, exclude=None):
        for s in self.db.rows("session"):
            if s["id"] != exclude:
                t = instant(s["start"], now.tzinfo)
                yield t, t + MIN * s["minutes"], s

    def busy(self, start, end, exclude=None, refresh=False):
        result = [(a, b) for a, b, _ in self.blocks(start, exclude) if b > start and a < end]
        timer = focus.active(self.db, start)
        if timer:
            result.append((start, datetime.fromtimestamp(timer["end"], start.tzinfo)))
        if not self.calendar:
            return result, False
        if not exclude and not refresh and self.cache:
            left, right, remote, stamp = self.cache
            if (left.tzinfo == start.tzinfo and left <= start and right >= end
                    and 0 <= datetime.now().timestamp() - stamp < 180):
                return result + remote, True
        try:
            skip = self.db.get(exclude) if exclude else None
            skip_start = instant(skip["start"], start.tzinfo) if skip else None
            overlap = skip and skip_start < end and skip_start + skip["minutes"] * MIN > start
            remote = (self.calendar.busy(start, end, exclude) if overlap and skip.get("_remote")
                      else self.calendar.busy(start, end))
            # Google may return Z even when queried with another offset. Convert
            # before a busy endpoint becomes the start of a proposed work block.
            remote = [(a.astimezone(start.tzinfo), b.astimezone(start.tzinfo)) for a, b in remote]
        except (OSError, ValueError):
            self.cache = None
            return result, False
        if not exclude:
            self.cache = start, end, remote, datetime.now().timestamp()
        return result + remote, True

    def remaining(self, row, now):
        return budgets(self, now, [row])[row["id"]].available

    def active(self, now):
        return sorted([r for r in self.db.rows("task") if r["status"] != "Done"],
                      key=lambda r: instant(r["due"], now.tzinfo) if r["due"] else now.replace(year=9999, month=12, day=31))

    def report(self, bot, mode="now", limit=60):
        now = bot.now
        rows = self.active(now)
        due = [(instant(r["due"], now.tzinfo), r) for r in rows if r["due"]]
        overdue = [task_title(r) for d, r in due if d < now]
        if mode == "week":
            return bot.listing([r for d, r in due if 0 <= (d.date() - now.date()).days <= 6 - now.weekday()])
        if mode == "missed":
            alerts = [a for a in self.db.rows("alert") if a["state"] in ("missed", "held")]
            if alerts:
                bot.focus, bot.session = alerts[-1]["task"], alerts[-1].get("session")
            alerts.extend(dict(r, at=r["missed"]) for r in self.db.rows("routine") if r["missed"])
            count = len(recovery.recent(self, now))
            review = f"\nWork sessions to review · {count}. Say “review work”." if count else ""
            return ("Overdue · " + (", ".join(overdue) or "none") + "\nMissed reminders · " +
                    ("\n".join(f"{a['title']} — {label(a['at'], now.tzinfo)}" for a in alerts) or "none") + review)
        horizon = (now + timedelta(days=7)).replace(hour=0, minute=0, second=0, microsecond=0)
        busy, known = self.busy(now, horizon)
        intervals = [(a, b) for a, b in busy if b > now]
        next_event = min(intervals, key=lambda i: i[0], default=None)
        window = min([limit] + [minutes(a - now) for a, b in intervals])
        lines = []
        if mode == "brief":
            today = [task_title(r) for d, r in due if d.date() == now.date()]
            lines += ["Overdue · " + (", ".join(overdue) or "none"),
                      "Due today · " + (", ".join(today) or "none")]
            if next_event:
                start, end = next_event
                title = next((s["title"] for a, b, s in self.blocks(now) if (a, b) == next_event), "Busy")
                lines.append(f"Next · {title} · {span(start, end)}")
            else:
                lines.append("Next · No known events in the next week.")
        if not known:
            lines.append("Calendar unverified. Using local plans only.")
        if not window:
            until = now
            for a, b in sorted(intervals):
                if a > until:
                    break
                until = max(until, b)
            lines.append("Busy until " + clock(until) + "." if until > now else "Your next plan starts in under a minute.")
        ranking = []
        work = budgets(self, now, rows)
        for r in rows:
            if r.get("_conflict") or r.get("_uncertain"):
                continue
            deadline = instant(r["due"], now.tzinfo) if r["due"] else horizon + timedelta(days=1)
            effort = work[r["id"]].available
            if effort == 0:
                continue
            # Count working time only, and don't count a shared free minute twice.
            capacity = 0
            for offset in range(7):
                day = now + timedelta(days=offset)
                a = max(now, day.replace(hour=8, minute=0, second=0, microsecond=0))
                b = min(deadline, day.replace(hour=22, minute=0, second=0, microsecond=0))
                capacity += sum(minutes(y - x) for x, y in gaps(a, b, intervals))
            weight = {"Urgent": 4, "High": 3, "Normal": 2, "Low": 1}[r["priority"]]
            score = weight * 50 + (500 if deadline < now else 300 if capacity < effort else
                                    180 if deadline < now + timedelta(days=1) else 0)
            ranking.append((score, deadline, r, effort, capacity))
        ranking.sort(key=lambda p: (-p[0], p[1]))
        used, count, budget = 0, 0, window
        for _, due_at, r, effort, capacity in ranking:
            if count >= (3 if mode == "brief" else 1):
                break
            available = max(0, capacity - used)
            block = min(budget, effort, 30)
            reason = r["priority"].lower() + " priority"
            if r["due"]:
                reason += ", due " + friendly_time(r["due"], now)
            flag = ""
            if due_at <= horizon and effort > available:
                flag = f" {effort} min won’t fit before the deadline. Try a {min(15, effort)} min first step."
                block = min(block, 15)
            if block:
                lines.append(f"{'Start' if not count else 'Then'} {task_title(r)} for {block} min — {reason}.{flag}")
                budget -= block
                if not count:
                    bot.focus, bot.session = r["id"], None
            elif mode == "brief" or not window:
                lines.append(f"Later · {task_title(r)} — {reason}.{flag}")
            used += effort
            count += 1
        if not ranking:
            lines.append("No unplanned tasks. Check your next session." if rows else "All caught up.")
        return "\n".join(lines)

    def check_interval(self, start, end, existing):
        """Return a conflict, an empty string for clear, or None for unavailable calendars."""
        if focus.active(self.db, start):
            return "That overlaps your running timer."
        exclude = existing and existing["id"]
        for a, b, other in self.blocks(start, exclude):
            if a < end and b > start:
                return f"That overlaps {other['title']} on {span(a, b)}. I haven’t changed anything."
        if self.calendar or self.db.enabled("session"):
            busy, known = self.busy(start, end, exclude, refresh=True)
            if not known:
                return None
            if any(a < end and b > start for a, b in busy):
                return "Your calendar is busy during that time. I haven’t changed anything."
        return ""

    def propose(self, bot, row, when, length, existing=None, window=None, verified=False):
        now = bot.now
        if row["status"] == "Done" or row["deleted"]:
            return "Please reopen the task first."
        if not 1 <= length <= 720:
            return "Pick a session of 1 to 720 minutes."
        start = window[0] if window else instant(resolve(when, now, existing and existing["start"], True), now.tzinfo)
        if start < now:
            return "Choose a future time."
        due = instant(row["due"], now.tzinfo) if row["due"] else None
        end = start + length * MIN
        prefix = ""
        if not existing:
            stop = window[1] if window else start.replace(hour=23, minute=59)
            if due:
                stop = min(stop, due)
            if end > stop:
                return "That won’t fit in the available time before the deadline. Try a shorter session."
            busy, known = self.busy(start, stop, refresh=True)
            if verified and not known and (self.calendar or self.db.enabled("session")):
                return "I couldn’t check your calendar. Please try again."
            slot = next((a for a, b in gaps(start, stop, busy) if minutes(b - a) >= length), None)
            if not slot:
                return "No gap long enough. Try a shorter session or an earlier day."
            if slot > start:
                prefix = "You're busy until " + clock(slot) + ". "
            if not known:
                prefix += "Calendar unverified. "
            start, end = slot, slot + length * MIN
        else:
            status = self.check_interval(start, end, existing)
            if status:
                return alternatives.conflict(bot, status, task_title(row), start, length, existing, row)
            known = status is not None
            if verified and not known:
                return "I couldn’t check your calendar. Please try again."
            if not known:
                prefix += "Calendar unverified. "
            if due and end > due:
                prefix += "This ends after the deadline. "
        provider = self.calendar
        calendar = existing["calendar"] if existing else getattr(self.calendar, "target", None)
        s = dict(existing) if existing else record("session", task=row["id"], title=row["title"], calendar=calendar)
        s.update(start=start.isoformat(), minutes=length)
        action = "Move" if existing else ("Book" if calendar else "Plan locally")
        prompt = prefix + f"{action} {task_title(row)} · {span(start, end)}?"
        left = self.remaining(row, now) - length if row["estimate"] else 0
        if left > 0 and not existing:
            prompt += " You’ll still need " + ("one more hour" if left == 60 else f"{left} min")
            prompt += (" before " + label(row["due"], now.tzinfo) if due else "") + "."
        if existing:
            prompt += " Deadline stays " + label(row["due"], now.tzinfo) + "."
        def approve(lead):
            if provider is not self.calendar or bot.now.tzinfo != now.tzinfo:
                return "Your calendar or time zone changed. Please ask again."
            conflict = self.check_interval(start, end, existing)
            if conflict:
                # A new booking needs an exact choice as well as a move.
                return alternatives.conflict(bot, conflict, task_title(row), start, length, existing, row)
            if conflict is None and (known or verified):
                return "Calendar unavailable. Nothing saved."
            return self.commit(bot, row, s, lead)

        return bot.confirm(prompt, approve, [row] + ([existing] if existing else []))

    def fixed(self, bot, title, start, length, existing=None, verified=False):
        """A personal commitment must fit exactly. Never search for another gap."""
        end = start + length * MIN
        if start < bot.now or not 1 <= length <= 1440 or end.date() != start.date():
            return "Choose a future time with a start and end on the same day."
        calendar = getattr(self.calendar, "target", None)
        s = dict(existing) if existing else record("session", task=None, fixed=True,
                                                   title=title, calendar=calendar)
        s.update(start=start.isoformat(), minutes=length)

        provider = self.calendar
        status = self.check_interval(start, end, existing)
        if status:
            return alternatives.conflict(bot, status, title, start, length, existing)
        if verified and status is None:
            return "I couldn’t check your calendar. Please try again."
        where = "on Google Calendar" if s["calendar"] else "locally"
        prompt = f"{'Move' if existing else 'Reserve'} {title} {where} on {span(start, end)}?"
        if status is None:
            prompt += " Calendar unverified. I can save locally and retry later." if s["calendar"] else " Calendar unverified."
        prompt += " I’ll plan around it."

        def confirm(lead):
            if (calendar != getattr(self.calendar, "target", None) or provider is not self.calendar
                    or start.tzinfo != bot.now.tzinfo):
                return "Your calendar selection changed. Please ask again."
            conflict = self.check_interval(start, end, existing)
            if conflict:
                return alternatives.conflict(bot, conflict, title, start, length, existing)
            if conflict is None and status is not None:
                return "Calendar unavailable. Nothing saved."
            return self.commit(bot, s, s, lead)

        return bot.confirm(prompt, confirm, [existing] if existing else [])

    def commit(self, bot, row, s, lead=None):
        start = instant(s["start"], bot.now.tzinfo)
        end = start + s["minutes"] * MIN
        if not s["deleted"] and (start < bot.now or focus.active(self.db, start) or any(
                a < end and b > start for a, b, _ in self.blocks(bot.now, s["id"]))):
            return "That time is no longer available. Find another slot?"
        alerts, times = [], []
        if not s["deleted"]:
            previous = self.db.get(s["id"])
            if previous and previous["start"] != s["start"]:
                for old in self.db.rows("alert"):
                    if old.get("session") != s["id"] or old["state"] != "waiting":
                        continue
                    at = start - old.get("lead", 0) * MIN
                    if at <= bot.now:
                        return "That would put a reminder in the past. Nothing moved. Try a later time."
                    alerts.append(dict(old, at=at.isoformat()))
                    times.append(at)
            if lead and start - lead * MIN not in times:
                at = start - lead * MIN
                if at <= bot.now:
                    return "That reminder would be in the past. Ask for a shorter lead time."
                alerts.append(alarm(row, at, session=s["id"], lead=lead))
                times.append(at)
        suffix = " I’ll remind you at " + " and ".join(map(clock, sorted(times))) + "." if times else ""
        self.db.change(s, *alerts)
        self.cache = None
        bot.session, bot.focus = s["id"], s["task"]
        if s["calendar"]:
            if self.calendar:
                try:
                    self.calendar.push(s)
                except (OSError, ValueError):
                    pass
            latest = self.db.get(s["id"])
            if latest.get("_conflict"):
                return "Calendar conflict. Local proposal saved for review. Type conflicts."
            if latest.get("_dirty"):
                return "Saved locally. Calendar change waiting to sync · " + span(start, end) + "." + suffix
            if s.get("fixed"):
                return ("Removed " if s["deleted"] else "Booked ") + s["title"] + " on " + span(start, end) + "." + suffix
            return ("Removed " if s["deleted"] else "Booked ") + span(start, end) + "." + suffix
        if s.get("fixed"):
            return ("Removed " if s["deleted"] else "Reserved ") + s["title"] + " locally on " + span(start, end) + "." + suffix
        return ("Removed locally · " if s["deleted"] else "Planned locally · ") + span(start, end) + "." + suffix

    def remember(self, bot, request):
        """Preview inferred tasks and timed requests, including when offline."""
        timed = re.search(TIME + r"|\bin " + DURATION + r"|\bat \d", request, re.I)
        dated = re.search(r" +(?:by |due |on )?(" + DATE + r")$", request, re.I)
        if not timed and (dated or not re.search(DATE, request, re.I)):
            name = request[:dated.start()] if dated else request
            return bot.preview_task(task(clean(name), due=resolve(dated[1], bot.now) if dated else None))
        return bot.confirm(f"Set a reminder to {request}?",
                           lambda _: self.remind(bot, "Remind me to " + request), [])

    def finish_reminder(self, bot, draft, answer):
        name, date, _, selection = draft
        if selection and selection != bot.focus:
            return "The selected task changed. Please repeat the reminder."
        if re.search(DATE, answer, re.I) or answer.lower().startswith("in "):
            date = ""
        return self.remind(bot, f"Remind me to {name} {date} {answer}".strip())

    def remind(self, bot, text):
        now = bot.now
        lead = duration(text)
        relative = re.search(r"\bin " + DURATION, text, re.I)
        if relative and (len(re.findall(DURATION, text, re.I)) != 1 or
                         re.search(DATE + "|" + TIME + r"|\b(?:before|after|at \d)\b", text, re.I)):
            return "Give one reminder time, like “in 20 minutes” or “tomorrow at 5 PM”."
        if "before" in text.lower() and lead:
            row = self.db.get(bot.focus)
            session = self.db.get(bot.session)
            is_due = "due" in text.lower() or "deadline" in text.lower()
            fixed = session and session.get("fixed") and not session["deleted"]
            if fixed and not is_due:
                row = session
            elif not row or row["deleted"] or row["status"] == "Done":
                return "Select an open task first."
            if is_due:
                if not row["due"] or len(row["due"]) == 10:
                    return "Set a timed deadline first."
                anchor, link = row["due"], dict(deadline=True)
            elif fixed or (session and not session["deleted"] and session["task"] == row["id"]):
                anchor, link = session["start"], dict(session=session["id"])
            else:
                return "Which session? Plan a session first."
            at = instant(anchor, now.tzinfo) - lead * MIN
            if at <= now:
                return "That reminder would be in the past."
            self.db.change(alarm(row, at, lead=lead, **link))
        else:
            if not relative and not re.search(TIME, text, re.I) and text.lower().startswith("remind me"):
                day = re.search(DATE, text, re.I)
                date = resolve(day[0], now) if day else ""
                name = re.sub(r"^remind me(?: to)?\b", "", text, flags=re.I)
                name = re.sub(r"\b(?:on )?" + DATE + r"|\bat \d{1,2}$", "", name, flags=re.I)
                name = " ".join(name.strip(" ,").split())
                if not name:
                    return "What should I remind you about? Try “Remind me to stretch in 10 minutes”."
                selection = bot.focus if name.lower() in ("it", "that", "about it") else None
                if not selection and name.lower() in ("it", "that", "about it"):
                    return "Select a task or tell me what to remind you about."
                bot.reminder_draft = name, date, now, selection
                suffix = " on " + label(date, now.tzinfo) if date else ""
                return f"What time{suffix}? Include AM or PM, or say “in 15 minutes”."
            if relative:
                at = datetime.fromtimestamp(now.timestamp() + lead * 60, now.tzinfo)
                text = re.sub(r"\bin " + DURATION + r"(?:,? to)?\b", "", text, flags=re.I)
            else:
                at = instant(resolve(text, now, require_time=True), now.tzinfo)
            body = re.sub(r"\b(?:remind me(?: to)?|mujhe|karne ki yaad dilana|ki yaad dilana|yaad dilana|shaam|sham|subah|raat|dopahar)\b", "", text, flags=re.I)
            body = re.sub(r"\b(?:on )?" + DATE + r"|(?:at )?(?:" + CLOCK + r"|\b\d\d?:\d\d\b)", "", body, flags=re.I)
            if at <= now:
                return "Choose a future time."
            body = " ".join(body.strip(" ,").split())
            body = re.sub(r"^to ", "", body, flags=re.I)
            if body.lower() in ("it", "that", "about it", ""):
                row = self.db.get(bot.focus)
                if not row or row["deleted"] or row["status"] == "Done":
                    return "What should I remind you about?"
                self.db.change(alarm(row, at))
            else:
                row = task(clean(body))
                self.db.change(row, alarm(row, at))
            bot.focus, bot.session = row["id"], None
        return f"I’ll remind you about {task_title(row)} {friendly_time(at.isoformat(), now)}."

    def selected_alerts(self, bot):
        """An event without a task must never select another event's alerts."""
        for a in self.db.rows("alert"):
            if bot.focus and a["task"] == bot.focus:
                yield a
            elif not bot.focus and bot.session and a.get("session") == bot.session:
                yield a

    def review_card(self, bot, op, row):
        entries = [item for item in recovery.recent(self, bot.now) if item[1] == row]
        return recovery.select(bot, gaps, entries, {"Missed": 0, "Worked": "full", "Review": None}[op])

    def route(self, bot, text, event=None, week_draft=None, work_draft=None, collision=None):
        low = text.lower()
        result = alternatives.route(bot, low, collision, gaps)
        if result is not None:
            return result
        result = recovery.route(bot, low, work_draft, gaps)
        if result is not None:
            return result
        week_reply = week.route(self, bot, low, week_draft, gaps)
        if week_reply is not None:
            return week_reply
        timer_reply = focus.route(self, bot, low)
        if timer_reply is not None:
            return timer_reply
        reply = continue_plan(bot, text, event)
        if reply is not None:
            return reply
        reply = agenda.route(self, bot, low, gaps)
        if reply is not None:
            return reply
        reply = dayplan.route(self, bot, low, gaps)
        if reply is not None:
            return reply
        if low in ("briefing", "morning briefing", "today"):
            return self.report(bot, "brief")
        if low in ("what should i do now", "next", "what's next") or re.match("i have " + DURATION, low):
            return self.report(bot, limit=duration(low, 60))
        if low in ("what's due this week", "what is due this week", "due this week"):
            return self.report(bot, "week")
        if low in ("what did i miss", "missed", "missed reminders"):
            return self.report(bot, "missed")
        if low.startswith("remind me") or "yaad dilana" in low:
            return self.remind(bot, text)
        if low.startswith("snooze"):
            delay = duration(low, 10)
            alerts = list(self.selected_alerts(bot))
            if bot.last_notice:
                identifier, fired = bot.last_notice
                if 0 <= (bot.now - fired).total_seconds() < 300:
                    latest = self.db.get(identifier)
                    if latest and latest["kind"] == "routine" and not latest["deleted"] and not latest["paused"]:
                        bot.last_notice = None
                        return routines.snooze(bot, latest, delay)
                    if latest and not latest["deleted"] and latest["state"] in ("fired", "missed"):
                        alerts = [latest]
                bot.last_notice = None
            if not alerts:
                return "Which reminder? Select its task first."
            def snooze(alert):
                at = bot.now + MIN * delay
                self.db.change(dict(alert, state="waiting", at=at.isoformat()))
                bot.alert = alert["id"]
                return "Snoozed until " + label(at.isoformat(), at.tzinfo)
            if len(alerts) == 1:
                return snooze(alerts[0])
            current = next((a for a in alerts if a["id"] == bot.alert), None)
            if current:
                return snooze(current)
            bot.choice = alerts, snooze
            return "Which reminder? Reply with a number.\n" + "\n".join(
                f"{i}. {label(a['at'], bot.now.tzinfo)}" for i, a in enumerate(alerts, 1))
        listing = re.fullmatch(r"(?:(?:list|show|what's on|what is on) )?(?:my )?"
                               r"(?:sessions|events)(?: (?:for |on )?(" + DATE + r"))?", low)
        if listing:
            day = resolve(listing[1], bot.now) if listing[1] else None
            blocks = sorted(self.blocks(bot.now), key=lambda entry: entry[0])
            return "\n".join(f"{s['title']}, {span(a, b)}" for a, b, s in blocks
                             if not day or a.date().isoformat() == day) or "No ORBIT sessions for that time."
        if bot.focus and re.fullmatch(r"(?:(?:" + DAY + r") )?(?:at |after )?(?:" + CLOCK + r"|\d\d?:\d\d)", low):
            row = self.db.get(bot.focus)
            if not row or row["deleted"] or row["status"] == "Done":
                return "Select an open task first."
            length = min(60, self.remaining(row, bot.now) or 30)
            return self.propose(bot, row, low, length)
        flexible = re.fullmatch(r"(?:find(?: me)?|schedule|plan|book) (?P<length>time|" + DURATION +
                                r")(?: for (?P<task>.+?))? (?:on )?(?P<date>" + DATE +
                                r"|this)(?: (?:in the )?(?P<part>morning|afternoon|evening))?", low)
        if flexible:
            def suggest(row):
                now = bot.now
                day = instant(resolve("today" if flexible["date"] == "this" else flexible["date"], now), now.tzinfo)
                part = flexible["part"] or ("evening" if flexible["date"] == "tonight" else "day")
                first, last = dayplan.WINDOWS[part]
                start = max(day.replace(hour=first, minute=0, second=0, microsecond=0),
                            dayplan.round_up(now + 10 * MIN))
                end = day.replace(hour=last, minute=0, second=0, microsecond=0)
                if start >= end:
                    return "That window has passed. Try another day."
                length = duration(flexible["length"], min(60, self.remaining(row, now) or 25))
                return self.propose(bot, row, "", length, window=(start, end))
            return bot.select(flexible["task"] or "it", suggest)
        m = re.fullmatch(r"(?:find(?: me)?|schedule|plan|book) (" + DURATION + r")(?: for (.*?))? ((?:" + DAY + r"|after |at ).*)", low)
        if m:
            return bot.select(m[4] or "it", lambda r: self.propose(bot, r, m[5], duration(m[1])))
        move = re.fullmatch(r"(?:move|reschedule) (reminder|it|that) to (.+)", low)
        if move and (move[1] == "reminder" or not bot.session):
            row = self.db.get(bot.focus)
            alerts = [a for a in self.selected_alerts(bot) if a["state"] == "waiting"]
            if alerts and move[1] != "reminder" and row and row["due"]:
                return "Move the deadline or reminder? Say move reminder to … or move deadline it to …"
            if alerts:
                def reschedule(alert):
                    target = resolve(move[2], bot.now, alert["at"], require_time=True)
                    if instant(target, bot.now.tzinfo) <= bot.now:
                        return "Choose a future time."
                    updated = dict(alert, at=target)
                    if alert.get("session"):
                        start = instant(self.db.get(alert["session"])["start"], bot.now.tzinfo)
                        updated["lead"] = minutes(start - instant(target, bot.now.tzinfo))
                    self.db.change(updated)
                    return "Reminder moved to " + label(target, bot.now.tzinfo)
                if len(alerts) == 1:
                    return reschedule(alerts[0])
                bot.choice = alerts, reschedule
                return "Which reminder? Reply with a number.\n" + "\n".join(
                    f"{i}. {label(a['at'], bot.now.tzinfo)}" for i, a in enumerate(alerts, 1))
            if move[1] == "reminder":
                return "Select a task with a pending reminder first."
        m = re.fullmatch(r"(?:move|reschedule) (?:(?:session|event)(?: (.+?))?|(it|that)) to (.+)", low)
        if m and (not m[2] or bot.session):
            def move_session(s):
                if "worked" in s:
                    return "That session is in your work log. Schedule a new block instead."
                if s.get("fixed"):
                    start = instant(resolve(m[3], bot.now, s["start"], True), bot.now.tzinfo)
                    return self.fixed(bot, s["title"], start, s["minutes"], s)
                return self.propose(bot, self.db.get(s["task"]), m[3], s["minutes"], s)
            return bot.select(m[1] or "it", move_session, kind="session")
        m = re.fullmatch(r"(?:cancel|delete|remove) (?:session|event)(?: (.+))?", low)
        if m:
            def cancel(s):
                if "worked" in s:
                    return "That session is in your work log. Say undo if you just reviewed it."
                row = self.db.get(s["task"]) if s["task"] else s
                return bot.confirm(f"Remove {s['title']} · {label(s['start'], bot.now.tzinfo)} and its alerts?",
                                   lambda _: self.commit(bot, row, dict(s, deleted=True)), [s, row] if s["task"] else [s])
            return bot.select(m[1] or "it", cancel, kind="session")
        if low == "conflicts" or low.startswith(("keep local ", "use remote ")):
            from .sync import review
            return review(bot, low)
        return None

    def tick(self, bot):
        """One summary for overdue/quiet reminders, durable across restarts."""
        now = bot.now
        hm = now.strftime("%H:%M")
        start, end = self.db.pref("quiet_start", "22:00"), self.db.pref("quiet_end", "07:00")
        quiet = start <= hm < end if start <= end else hm >= start or hm < end
        quiet = quiet or not self.db.pref("notifications", True)
        due, notices, missed = [], [], []
        finished = focus.finish(self.db, now)
        if finished:
            self.db.settings(timer_notice=finished)
        timer_notice = self.db.pref("timer_notice")
        if timer_notice and not quiet:
            notices.append(timer_notice)
            self.db.settings(timer_notice=None)
        for a in self.db.rows("alert"):
            at = instant(a["at"], now.tzinfo)
            if a["state"] not in ("waiting", "held") or at > now:
                continue
            if quiet and a["state"] == "held":
                continue
            session = self.db.get(a.get("session")) if a.get("session") else None
            r = self.db.get(a["task"]) if a["task"] else session
            if session and session.get("_conflict"):
                continue
            if not r or r["deleted"] or r.get("status") == "Done":
                a["deleted"] = True
            elif quiet:
                a["state"] = "held"
            elif now - at > MIN or a["state"] == "held":
                a["state"] = "missed"
                missed.append(task_title(r))
            else:
                a["state"] = "fired"
                notices.append("Reminder · " + task_title(r))
            if a["state"] in ("fired", "missed"):
                bot.last_notice = a["id"], now
                # A background alert must not redirect "move it" in an active
                # conversation. An immediate snooze still targets the alert.
                recent = bot.last_command and 0 <= (now - bot.last_command).total_seconds() < 300
                if not recent or not (bot.focus or bot.session):
                    bot.alert = a["id"]
                    bot.focus, bot.session = a["task"], a.get("session")
            due.append(a)
        if due:
            self.db.save(*due)
        routines.tick(bot, now, quiet, notices, missed)
        if missed:
            notices.append(f"Missed {len(missed)} · " + ", ".join(missed) + ". Type missed to review.")
        today = now.date().isoformat()
        if (not quiet and not focus.active(self.db, now) and hm >= self.db.pref("morning", "08:00")
                and self.db.pref("briefed") != today and self.db.pref("briefing", True)):
            selection = bot.focus, bot.session
            notices.append(self.report(bot, "brief"))
            bot.focus, bot.session = selection
            self.db.settings(briefed=today)
        return notices
