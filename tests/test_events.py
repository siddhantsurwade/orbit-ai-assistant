from datetime import timedelta

import pytest

from orbit.planner import Planner
from orbit.store import record


FIRST = "Tomorrow I have a movie scheduled on 1 p.m."
SECOND = ("The movie will last for three hours 1 p.m. to 4 p.m. "
          "So use that slot for tomorrow's movie and Don't jumble up any other schedule in it")


@pytest.fixture
def local(bot):
    bot.planner = Planner(bot.db)
    return bot


def test_movie_exchange_and_protected_slot(local):
    local.ask("Add DBMS assignment due Friday at 5 PM")
    original = local.db.rows("task")
    question = local.ask(FIRST)
    assert "1 PM" in question and "How long" in question and "Movie" in question
    preview = local.ask(SECOND)
    assert "1 PM to 4 PM" in preview and "yes or no" in preview
    assert not local.db.rows("session")
    assert "Reserved Movie locally" in local.ask("yes")
    block, = local.db.rows("session")
    assert block["start"] == "2026-12-17T13:00:00+05:30"
    assert block["minutes"] == 180 and block["task"] is None
    assert "Movie" in local.ask("What's on my schedule tomorrow?")
    assert "Movie" not in local.ask("show my schedule today")
    assert "overlaps Movie" in local.ask(SECOND)
    assert "overlaps Movie" in local.ask("I have a class tomorrow at 12:30 pm for 45 minutes")
    assert "4 PM to 5 PM" in local.ask("Find me an hour for DBMS tomorrow after 1 PM")
    local.ask("yes")
    assert local.db.rows("task") == original
    assert local.db.get(block["id"]) == block
    assert "overlaps DBMS" in local.ask("Move event Movie to 2 PM")
    assert local.pending is None
    assert local.db.get(block["id"]) == block


@pytest.mark.parametrize("phrase,title", [
    (SECOND, "Movie"),
    (FIRST + " " + SECOND, "Movie"),
    ("Block three hours for a movie tomorrow at 1 PM", "Movie"),
    ("I have a dentist appointment tomorrow at one p. m. for three hours", "Dentist appointment"),
    ("I'm busy tomorrow from 13:00 to 16:00", "Busy"),
    ("Block tomorrow from 1 PM to 4 PM for a movie", "Movie"),
    ("Schedule a team meeting tomorrow from 1 PM to 4 PM", "Team meeting"),
    ("Tomorrow, I have a lab scheduled at 1pm for 180 minutes.", "Lab"),
])
def test_one_message(local, phrase, title):
    preview = local.ask(phrase)
    assert title in preview and "1 PM to 4 PM" in preview
    assert "Cancelled" in local.ask("no")
    local.ask("yes")
    assert not local.db.rows("session") and not local.db.rows("task")


@pytest.mark.parametrize("answer", ["three hours", "It will last for 3 hours.", "Until 4 p.m.", "1 PM to 4 PM"])
def test_short_reply(local, answer):
    local.ask(FIRST)
    assert "1 PM to 4 PM" in local.ask(answer)
    assert "Reserved" in local.ask("yes")
    assert "Undone" in local.ask("undo")
    assert not local.db.rows("session")


def test_clarification_and_expiry(local, now):
    assert "Which day" in local.ask("I have a lecture at 1 pm for two hours")
    assert "1 PM to 3 PM" in local.ask("Tomorrow")
    local.ask("cancel")
    assert "Include AM" in local.ask("I have a class tomorrow at 1 for 2 hours")
    assert "1 PM to 3 PM" in local.ask("1 PM")
    assert "disagree" in local.ask("I have a class tomorrow from 1 PM to 4 PM for two hours")
    assert local.pending is None
    assert "1 PM to 4 PM" in local.ask("from 1 PM to 4 PM")
    local.ask(FIRST)
    local._clock = lambda: now + timedelta(minutes=6)
    assert "expired" in local.ask("3 hours")
    local.ask(FIRST)
    local.ask("Add notes due Friday")
    local.ask("3 hours")
    assert not local.pending and not local.db.rows("session")
    assert len(local.db.rows("task")) == 1


def test_alert_move_snooze_and_cancel(local, now):
    local.db.settings(briefing=False)
    local.ask(SECOND)
    local.ask("yes")
    assert "12:45 PM" in local.ask("Remind me 15 minutes before I start")
    assert "2 PM to 5 PM" in local.ask("Move it to 2 PM")
    assert "1:45 PM" in local.ask("yes")
    alert, = local.db.rows("alert")
    assert alert["at"].startswith("2026-12-17T13:45")
    local._clock = lambda: now + timedelta(days=1, hours=4, minutes=45)
    assert "Movie" in local.planner.tick(local)[0]
    assert "1:50 PM" in local.ask("Snooze it for 5 minutes")
    assert "Remove Movie" in local.ask("Cancel event Movie")
    local.ask("yes")
    assert not local.db.rows("alert") and not local.db.rows("session")
    assert not local.db.rows("task")


def test_new_local_conflict_after_preview(local, now):
    local.ask(SECOND)
    meeting = record("session", title="Meeting", task=None, minutes=30, calendar=None,
                     start=(now + timedelta(days=1, hours=6)).isoformat())
    local.db.save(meeting)
    assert "overlaps Meeting" in local.ask("yes")
    assert local.db.rows("session") == [meeting]


def test_revision_before_confirmation(local):
    local.ask(SECOND)
    assert "5 PM to 8 PM" in local.ask("Actually make it 5 PM")
    assert not local.db.rows("session")
    assert "5 PM to 8 PM" in local.ask("yes, remind me 15 minutes before")
    alert, = local.db.rows("alert")
    assert alert["at"].startswith("2026-12-17T16:45")
    assert "overlaps Movie" in local.ask("I have a call tomorrow at 6 PM for half an hour")
    assert "8 PM to 8:30 PM" in local.ask("Then make it 8 pm")
    local.ask("no")
    assert len(local.db.rows("session")) == 1


def test_calendar_check_again_at_confirmation(local):
    class Calendar:
        target = "work"
        taken = True
        offline = False

        def busy(self, start, end, ignore=None):
            if self.offline:
                raise OSError()
            return [(start, end)] if self.taken else []

        def push(self, s):
            if self.offline:
                raise OSError()
            assert not self.taken
            local.db.save(dict(s, _dirty=False, _remote=s["id"]))

    cal = local.planner.calendar = Calendar()
    assert "calendar is busy" in local.ask(SECOND)
    assert not local.pending
    cal.taken = False
    assert "Google Calendar" in local.ask(SECOND)
    cal.taken = True
    assert "calendar is busy" in local.ask("yes")
    assert not local.db.rows("session")
    cal.taken = False
    local.ask(SECOND)
    assert "Booked Movie" in local.ask("yes")
    cal.offline = True
    assert "unverified" in local.ask("Move it to 6 PM")
    assert "waiting to sync" in local.ask("yes")
