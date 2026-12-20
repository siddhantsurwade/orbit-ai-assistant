"""The only entry point for typed commands and reviewed voice transcripts."""
import re
from datetime import datetime, timedelta

from .dates import CLOCK, DAY, DURATION, duration, instant, label, resolve, zone
from .store import task, record
from .replies import DICTATED_DUE, CardAction, ListReply, describe, edited, when
from .dialogue import phrase, quick_reply, implied_task, REVISE
from . import routines, series

HELP = """Add report to College due Friday at 5 PM needs two hours
Agenda tomorrow • When am I free tomorrow?
Plan my day • Plan tomorrow after 10 AM • Plan my evening
Show my week • Plan my week after 4 PM • Keep weekends free
Focus on report for 25 minutes • Pause timer • Resume timer
Stop timer • Take a break • Focus stats
List tasks • Search report • Show completed
Rename report to Draft • Set project Draft to Work
Prioritize Draft high • Estimate Draft 45 minutes
Move deadline Draft to Monday • Clear deadline Draft
Complete Draft • Reopen Draft • Delete Draft • Undo
Find me an hour for Draft tomorrow after 6 PM
Tomorrow I have a movie at 1 PM for three hours
I have a lab every Monday from 9 AM to 11 AM for 3 weeks
List series • Cancel series lab
Show my schedule tomorrow • Cancel event Movie
Find another time • Anything later? • The second one
List sessions • Move session Draft to 8 PM • Cancel session Draft
Remind me to call home tomorrow at 5 PM
Remind me in 20 minutes to check the oven
Remind me to stretch every weekday at 5 PM
List routines • Pause routine stretch • Resume routine stretch • Cancel routine stretch
Remind me 15 minutes before I start • Snooze it for 20 minutes
Briefing • What's due this week? • What did I miss?
Review work • I missed my Draft session • I did 15 minutes of Draft
Tomorrow morning • Log only • Show my progress
Conflicts • Keep local 1 • Use remote 1"""


def short(row):
    return "#" + row["id"][:8]


def clean(value):
    value = " ".join(value.split()).strip(" ,.")
    if not 1 <= len(value) <= 200:
        raise ValueError("Use a name between 1 and 200 characters.")
    return value


class Assistant:
    def __init__(self, db, now=None, planner=None, defer_model=False):
        self.db, self.planner = db, planner
        self._clock = now or (lambda: datetime.now(zone(db)))
        self.focus = self.session = self.pending = self.choice = None
        self.alert = None
        self.last_command = self.last_notice = None
        self.work_draft = None
        self.alternatives = None
        self.awaiting_time = None
        self.routine_draft = None
        self.week_draft = None
        self.series_draft = None
        self.reminder_draft = None
        self.event_draft = None
        self.last_availability = None
        self.inferred = None
        self.last_reply = ""
        self.chat = []
        self.defer_model = defer_model

    def end_conversation(self):
        self.series_draft = None
        self.week_draft = None
        self.routine_draft = None
        self.pending = self.choice = self.awaiting_time = self.event_draft = None
        self.reminder_draft = None
        self.last_availability = None
        self.last_notice = self.last_command = None
        self.work_draft = None
        self.alternatives = None
        self.inferred = None
        self.last_reply = ""
        self.chat.clear()

    @property
    def now(self):
        return self._clock().astimezone(zone(self.db))

    def describe(self, row):
        return describe(row, self.now)

    def ask(self, text):
        try:
            if isinstance(text, CardAction):
                return self.apply_card(text)
            text = " ".join(text.replace("’", "'").split()).strip(" .?!")
            if not text or len(text) > 600:
                return "Type a short command or help."
            text = phrase(text, self)
            self.last_command = self.now
            if not text.lower().startswith("snooze"):
                self.last_notice = None
            response = quick_reply(self, text)
            if response:
                return response
            self.last_availability = None
            answer = self.route(text)
            if isinstance(answer, str):
                self.last_reply = answer
            return answer
        except (ValueError, OverflowError) as exc:
            return str(exc) if isinstance(exc, ValueError) else "Choose a smaller date or duration."

    def confirm(self, prompt, action, rows):
        self.pending = (action, rows, self.now)
        return prompt + "\nReply yes or no."

    def route(self, text):
        low = text.lower()
        pending, self.pending = self.pending, None
        choice, self.choice = self.choice, None
        draft, self.awaiting_time = self.awaiting_time, None
        event, self.event_draft = self.event_draft, None
        inferred, self.inferred = self.inferred, None
        reminder, self.reminder_draft = self.reminder_draft, None
        routine, self.routine_draft = self.routine_draft, None
        week, self.week_draft = self.week_draft, None
        work, self.work_draft = self.work_draft, None
        alternatives, self.alternatives = self.alternatives, None
        recurring, self.series_draft = self.series_draft, None
        if low in ("cancel", "no", "never mind"):
            return "Cancelled."
        if reminder and ((timing := REVISE.fullmatch(text)) or re.fullmatch(r"in " + DURATION, low)):
            if self.now - reminder[2] > timedelta(minutes=5):
                return "That reminder draft expired. Please repeat the request."
            return self.planner.finish_reminder(self, reminder, timing[1] if timing else text)
        if draft:
            row, day, asked_at = draft
            answer = re.sub(r"^(?:(?:move|change) (?:it|that) to |at )", "", low)
            if re.fullmatch(CLOCK + r"|\d{1,2}:\d{2}", answer):
                if self.now - asked_at > timedelta(minutes=5):
                    return "The draft expired. Please repeat the task and deadline."
                row["due"] = resolve(answer, self.now, day, require_time=True)
                return self.save_new_task(row)
        if choice and re.fullmatch(r"#?[a-f0-9]+", low):
            rows, fn = choice
            matches = [r for i, r in enumerate(rows, 1)
                       if low in (str(i), short(r))]
            if len(matches) == 1 and self.db.get(matches[0]["id"]) == matches[0]:
                return fn(matches[0])
            return "Please repeat the command and choose a listed number."
        if re.match(r"^(yes|confirm|ok|okay)\b", low) and (pending or low in ("yes", "confirm", "ok", "okay")):
            if not pending:
                return "What would you like me to confirm?"
            fn, rows, when = pending
            if self.now - when > timedelta(minutes=5) or any(self.db.get(r["id"]) != r for r in rows):
                return "The preview expired or changed. Please ask again."
            tail = re.sub(r"^(yes|confirm|ok|okay)\b[\s,.!]*", "", low)
            if tail and not re.fullmatch(r"remind me " + DURATION + r" before(?: i start| the session| it starts| the event)?", tail):
                return "Nothing changed. Confirm with yes, or ask again with a reminder."
            return fn(duration(tail) if tail else None)
        if low in ("help", "commands", "?"):
            return HELP
        if low in ("undo", "undo that", "undo last change"):
            return self.db.undo()
        if self.planner:
            result = routines.route(self, text, routine)
            if result is not None:
                return result
            result = series.route(self, text, recurring)
            if result is not None:
                return result
        if inferred and pending and (revision := REVISE.fullmatch(text)):
            if self.now - pending[2] > timedelta(minutes=5):
                return "That draft expired. Please repeat the task and deadline."
            deadline = resolve(revision[1], self.now, inferred["due"])
            return self.preview_task(dict(inferred, due=deadline))
        if request := implied_task(text):
            name, deadline = request
            return self.preview_task(task(clean(name), due=resolve(deadline, self.now)))
        if self.planner and (remember := re.fullmatch(r"(?:remember to|don't let me forget to) (.+)", text, re.I)):
            return self.planner.remember(self, remember[1])
        if self.planner:
            answer = self.planner.route(self, text, event, week, work, alternatives)
            if answer is not None:
                return answer
        if re.match(r"^(add|create|new)\s", low):
            return self.add(re.sub(r"^(?:add|create|new)\s+(?:a task |task |my )?", "", text, flags=re.I))
        if low in ("list", "list tasks", "my tasks", "show tasks", "show my tasks", "show completed",
                   "all tasks", "list all", "list completed"):
            return self.listing([r for r in self.db.rows("task")
                                 if low in ("all tasks", "list all") or
                                 (r["status"] == "Done") == ("completed" in low)])
        m = re.match(r"^(?:search|find|show)(?: for)? (.+)", low)
        if m:
            return self.listing([r for r in self.db.rows("task")
                                 if m[1] in (r["title"] + " " + r["project"]).lower()])
        m = re.fullmatch(r"(delete|remove|complete|finish|reopen|mark done|clear deadline) (.+)", text, re.I)
        if m:
            return self.select(m[2], lambda r: self.edit(r, m[1].lower()), bulk=True)
        m = re.fullmatch(r"mark (.+?) (?:as )?(done|complete|completed|open)", text, re.I)
        if m:
            return self.select(m[1], lambda r: self.edit(r, "reopen" if m[2].lower() == "open" else "complete"), bulk=True)
        m = re.fullmatch(r"(rename|edit|set project|reschedule|move deadline|move|set deadline) (.+?) (?:to|for) (.+)", text, re.I)
        if m:
            return self.select(m[2], lambda r: self.edit(r, m[1].lower(), m[3]), bulk=True)
        m = re.fullmatch(r"(?:prioriti[sz]e|set priority(?: of)?) (.+?)(?: (?:to )?(high|normal|medium|low|urgent))?", text, re.I)
        if m:
            return self.select(m[1], lambda r: self.edit(r, "priority", (m[2] or "high").title()), bulk=True)
        m = re.fullmatch(r"(?:set )?estimate (.+?) (?:to )?(" + DURATION + ")", text, re.I)
        if m:
            return self.select(m[1], lambda r: self.edit(r, "estimate", duration(m[2])))
        # Free conversation is the default for unrecognized speech. Only explicit
        # planning requests should go through the structured suggestion model.
        planning = re.match(r"^(?:track|log|remember|remind|put|organize|schedule|plan|book|block|"
                            r"complete|reopen|prioritize|mark|show me my tasks)\b", low)
        if not self.db.demo:
            chat = self.db.pref("chat", False) and not planning
            if chat or self.db.pref("ollama", False):
                from .local_ai import Request
                request = Request(text, list(self.chat) if chat else None)
                if self.defer_model:
                    return request
                try:
                    return request.finish(self, request.generate())
                except (OSError, ValueError, TypeError, KeyError, AttributeError):
                    return "Check that Ollama is installed. I can still take direct requests."
        return "What would you like to change? Type help for examples."

    def apply_card(self, action):
        # A card remains in the scrollback after a sync or edit. Require the
        # same record and state, even if somebody reused the same name.
        row, op = action.snapshot, action.operation
        self.last_command, self.last_notice = self.now, None
        self.pending = self.choice = self.event_draft = self.reminder_draft = None
        self.week_draft = self.routine_draft = self.inferred = self.awaiting_time = None
        self.alternatives = None
        self.work_draft = None
        self.series_draft = None
        self.last_availability = None
        if row["deleted"] or self.db.get(row["id"]) != row:
            return "That item has changed. Open a fresh list before editing it."
        if row["kind"] == "task" and op in ("Focus", "Done", "Reopen"):
            self.focus, self.session = row["id"], None
            return self.ask({"Focus": "focus on it", "Done": "complete it", "Reopen": "reopen it"}[op])
        if row["kind"] == "routine" and op in ("Pause", "Resume", "Remove"):
            self.last_reply = routines.manage(self, op.lower(), "", selected=row)
            return self.last_reply
        if row["kind"] == "session" and self.planner and op in ("Missed", "Worked", "Review"):
            self.last_reply = self.planner.review_card(self, op, row)
            return self.last_reply
        return "Please choose an action from the list."

    def listing(self, rows):
        if len(rows) == 1:
            self.focus, self.session = rows[0]["id"], None
        return ListReply(rows, list(map(self.describe, rows))) if rows else "I couldn’t find any matching tasks."

    def select(self, name, fn, bulk=False, kind="task"):
        name = name.lower().strip()
        rows = self.db.rows(kind)
        if name in ("it", "that", "this", "that task", "this task", ""):
            key = self.focus if kind == "task" else self.session
            rows = [r for r in rows if r["id"] == key]
        elif name.startswith("#"):
            rows = [r for r in rows if short(r) == name]
        elif name in ("all", "all tasks", "all completed", "all open") and bulk:
            rows = [r for r in rows if name in ("all", "all tasks") or
                    (r["status"] == "Done") == (name == "all completed")]
            if rows:
                return fn(rows)
        else:
            rows = [r for r in rows if name in r["title"].lower()]
        if len(rows) == 1:
            return fn(rows[0])
        if not rows:
            return f"Which {kind} do you mean? Say its name or ask me to list {kind}s."
        self.choice = rows, fn
        return "Which one? Reply with a number.\n" + "\n".join(
            f"{i}. " + (self.describe(r) if kind == "task" else r["title"] + " on " + when(r["start"], self.now))
            for i, r in enumerate(rows, 1))

    def add(self, text):
        estimate = 0
        match = re.search(r"\b(?:and )?(?:needs?|takes?|estimate|for) (" + DURATION + r")$", text, re.I)
        if match:
            estimate, text = duration(match[1]), text[:match.start()].rstrip(". ,")
        dictated = DICTATED_DUE.fullmatch(text)
        if dictated:
            text = f"{dictated[1]} to project {dictated[2]} due {dictated[3]}"
        parts = re.split(r"\s+(?:it'?s )?due(?: on)?\s+", text, 1, flags=re.I)
        # An incomplete new task must never leave "it" pointing at an older task.
        self.focus = self.session = None
        if len(parts) == 1 and re.search(r"\bdue$", text, re.I):
            return "When is it due?"
        pieces = re.split(r"\s+(?:to|in) (?=[^ ]+\s*$)|\s+(?:to|in) project ", parts[0], 1, flags=re.I)
        row = task(clean(pieces[0]), clean(pieces[1]) if len(pieces) > 1 else "Inbox", estimate=estimate)
        if len(parts) > 1:
            incomplete = re.fullmatch(r"(" + DAY + r")\s+(?:at\s+)?\d{1,2}", parts[1], re.I)
            if incomplete:
                day = resolve(incomplete[1], self.now)
                self.awaiting_time = row, day, self.now
                return f"What time on {label(day, self.now.tzinfo)} for {row['title']}? Include AM or PM."
            row["due"] = resolve(parts[1], self.now)
        return self.save_new_task(row)

    def preview_task(self, row):
        self.inferred = row
        self.focus = self.session = None
        deadline = " due " + when(row["due"], self.now) if row["due"] else ""
        prompt = f"Add “{row['title']}” as a task{deadline}?"

        def save(lead):
            if lead:
                return "No session selected. Please repeat the task first."
            return self.save_new_task(row)
        return self.confirm(prompt, save, [])

    def save_new_task(self, row):
        due = row["due"]
        self.db.change(row)
        self.focus, self.session = row["id"], None
        project = "" if row["project"].casefold() == "inbox" else " to " + row["project"]
        deadline = f" It’s due {when(due, self.now)}." if due else ""
        return f"Added {row['title']}{project}.{deadline} When do you want to start?"

    def edit(self, target, op, arg=None):
        bulk = isinstance(target, list)
        rows = target if bulk else [target]
        changed = []
        for row in rows:
            if op in ("remove", "delete"):
                updated = dict(row, deleted=True)
            elif op in ("rename", "edit", "set project"):
                updated = {**row, "project" if op == "set project" else "title": clean(arg)}
            elif op in ("priority", "estimate"):
                updated = {**row, op: "Normal" if arg == "Medium" else arg}
            elif op in ("move", "move deadline", "reschedule", "set deadline", "clear deadline"):
                if op in ("move", "reschedule") and any(s["task"] == row["id"] for s in self.db.rows("session")):
                    return "Should I move the work session or the deadline? Say which one, the task name and the new time."
                updated = dict(row, due=resolve(arg, self.now, row["due"]) if arg else None)
            else:
                updated = dict(row, status="Open" if op == "reopen" else "Done")
            changed.append(updated)

        def commit(lead=None):
            if lead:
                return "No session selected. Please repeat the change."
            self.db.change(*changed)
            self.focus, self.session = rows[-1]["id"], None
            if changed[0]["deleted"]:
                count = f"{len(rows)} tasks" if bulk else rows[0]["title"]
                return f"I’ve removed {count}. Say undo to restore."
            if bulk:
                return f"I’ve updated {len(changed)} tasks."
            return edited(changed[0], op, self.now)

        if bulk or changed[0]["deleted"]:
            extras = []
            for r in changed:
                extras.extend("Cancel reminder for " + when(a["at"], self.now) for a in self.db.obsolete(r))
                extras.extend("Keep session " + when(s["start"], self.now) for s in self.db.rows("session") if s["task"] == r["id"])
            if changed[0]["deleted"]:
                preview = "Remove " + ("these tasks?" if bulk else "this task?")
                lines = [describe(r, self.now, exact=True) for r in rows]
            else:
                preview = f"Apply {op} to these tasks?"
                lines = [describe(r, self.now, exact=True) for r in changed]
            return self.confirm("\n".join([preview, *lines, *extras]), commit, rows)
        return commit()
