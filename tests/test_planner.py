from datetime import timedelta

import pytest
from orbit.commands import Assistant
from orbit.store import Store
from orbit.planner import Planner

ADD = "Add my DBMS practical file to College. It's due Friday at 5 PM and needs two hours."
FIND = "Find me an hour for it tomorrow after 6 PM."
YES = "Yes. Remind me 15 minutes before I start."


class Calendar:
    target = "work"

    def __init__(self, db, now):
        self.db, self.now = db, now
        self.offline = False

    def busy(self, start, end):
        if self.offline:
            raise OSError()
        a = (self.now + timedelta(days=1)).replace(hour=18)
        return [(a, a + timedelta(hours=1))]

    def push(self, session):
        if self.offline:
            raise OSError()
        self.db.save(dict(session, _dirty=False, _remote=session["id"]))


@pytest.fixture
def assistant(bot, now):
    bot.planner = Planner(bot.db, Calendar(bot.db, now))
    return bot


def test_dictated_deadline_and_followup(assistant):
    reply = assistant.ask("Add my DBMS assignment to college, due Friday at 5 p.m.")
    assert "Added DBMS assignment" in reply and "5 PM" in reply
    original, = assistant.db.rows("task")
    assert original["project"] == "college"
    assert original["due"] == "2026-12-18T17:00:00+05:30"
    assert "8 PM" in assistant.ask("Move it to 8 p.m.")
    updated, = assistant.db.rows("task")
    assert updated["id"] == original["id"]
    assert updated["due"] == "2026-12-18T20:00:00+05:30"
    assert not assistant.db.rows("session")


def test_dictated_reminder_and_booking(assistant):
    assistant.ask("Remind me to study at 8:30 a.m. tomorrow.")
    assert assistant.db.rows("task")[0]["title"] == "study"
    assert "08:30" in assistant.db.rows("alert")[0]["at"]
    assistant.ask(ADD)
    assert "7 PM to 8 PM" in assistant.ask("Find me an hour for it tomorrow after 6 p. m.")
    assistant.ask("Yes")
    assert "8 PM to 9 PM" in assistant.ask("Move it to eight p.m.")
    assistant.ask("yes")
    assert "17:00" in assistant.db.get(assistant.focus)["due"]


def test_conversation(assistant):
    b = assistant
    assert "Friday" in b.ask(ADD)
    proposal = b.ask(FIND)
    assert "busy until 7 PM" in proposal and "7 PM to 8 PM" in proposal
    assert "one more hour" in proposal
    assert not b.db.rows("session")
    result = b.ask(YES)
    assert "Booked Thursday" in result and "6:45 PM" in result
    due = b.db.get(b.focus)["due"]
    assert "Deadline stays" in b.ask("Move it to 8 PM")
    b.ask("yes")
    assert b.db.get(b.focus)["due"] == due
    assert "19:45" in b.db.rows("alert")[0]["at"]
    assert "Remove" in b.ask("Cancel session")
    b.ask("yes")
    assert not b.db.rows("alert")
    assert not b.db.rows("session")


def test_offline_and_local(assistant):
    b = assistant
    b.planner.calendar.offline = True
    b.ask(ADD)
    assert "unverified" in b.ask(FIND)
    result = b.ask(YES)
    assert "waiting to sync" in result and "booked" not in result.lower()
    assert b.db.pending()
    b.planner.calendar = None
    b.ask("add book")
    assert "locally" in b.ask("Find me an hour for it tomorrow after 8 PM")
    assert "Planned locally" in b.ask("yes")


def test_briefing(assistant):
    b = assistant
    b.ask("Add essay due today at 9:10 AM needs two hours")
    b.ask("Add swim due Friday")
    b.ask("Mark that done")
    assert "swim" not in b.ask("What's due this week?")
    assert "won’t fit" in b.ask("What should I do now?")
    assert "15 min" in b.ask("I have 30 minutes before class")
    summary, = b.planner.tick(b)
    assert "essay" in summary and "6 PM" in summary
    assert b.planner.tick(b) == []


def test_hinglish_snooze_and_cancel(assistant, now):
    b = assistant
    result = b.ask("Kal shaam 7 baje mujhe DBMS revise karne ki yaad dilana.")
    assert "Thursday" in result and "7 PM" in result
    assert b.db.rows("task")[0]["title"] == "DBMS revise"
    b.db.settings(briefing=False)
    b._clock = lambda: now + timedelta(days=1, hours=10)
    assert "DBMS" in b.planner.tick(b)[0]
    assert "7:20 PM" in b.ask("Snooze it for 20 minutes")
    b.ask("Mark that done")
    assert not b.db.rows("alert")
    b.ask("undo that")
    assert b.db.rows("alert")


def test_restart_recovery(tmp_path, now):
    path = tmp_path / "demo.db"
    def make(clock):
        db = Store(path)
        return Assistant(db, lambda: clock, Planner(db))
    first = make(now)
    first.db.settings(briefing=False)
    first.ask("Remind me to read today at 10 PM")
    first.db.db.close()
    quiet = make(now.replace(hour=23))
    assert not quiet.planner.tick(quiet)
    quiet.db.db.close()
    morning = make(now + timedelta(days=1))
    assert "Missed 1" in morning.planner.tick(morning)[0]
    assert not morning.planner.tick(morning)
    assert "read" in morning.ask("What did I miss?")
