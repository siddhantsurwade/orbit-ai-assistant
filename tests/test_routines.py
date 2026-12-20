from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from orbit.commands import Assistant
from orbit.planner import Planner
from orbit.store import Store


@pytest.fixture
def local(bot):
    bot.planner = Planner(bot.db)
    bot.db.settings(briefing=False)
    return bot


def test_weekday_clarification_correct_and_confirm(local):
    b = local
    b.ask("Add notes")
    assert "What time" in b.ask("Remind me to stretch every weekday")
    assert "Weekdays at 5 PM" in b.ask("5 p.m.")
    assert "Weekdays at 8 PM" in b.ask("Actually, make it eight PM")
    assert not b.db.rows("routine")
    b.ask("yes")
    assert len(b.db.rows("task")) == 1 and not b.db.rows("alert")
    assert "stretch (repeats)" in b.ask("agenda Friday")
    assert "stretch" not in b.ask("agenda Saturday")
    assert "already exists" in b.ask("Remind me every weekday at 8 PM to stretch")
    assert not b.db.pending()
    assert "Paused" in b.ask("Pause routine stretch")
    assert "stretch" not in b.ask("agenda Friday")
    assert "Next" in b.ask("Resume routine stretch")
    assert "yes or no" in b.ask("Cancel routine stretch")
    b.ask("no")
    assert len(b.db.rows("routine")) == 1
    b.ask("Cancel routine stretch")
    b.ask("yes")
    assert not b.db.rows("routine")
    b.ask("undo")
    assert "stretch" in b.ask("List routines")


def test_named_days_and_no_duplicate_notification(local, now):
    b = local
    b.ask("Remind me every Wednesday and Friday at 9:05 AM to do yoga")
    b.ask("yes")
    b._clock = lambda: now + timedelta(minutes=5)
    assert b.planner.tick(b) == ["Reminder · do yoga"]
    assert not b.planner.tick(b)
    assert "9:15 AM" in b.ask("Snooze it for 10 minutes")
    b._clock = lambda: now + timedelta(minutes=15)
    assert b.planner.tick(b) == ["Reminder · do yoga"]
    row, = b.db.rows("routine")
    assert row["at"].startswith("2026-12-18T09:05")
    assert "do yoga" not in b.ask("Agenda Thursday")
    assert not b.db.rows("task")


def test_quiet_hours_restart_and_coalescing(tmp_path, now):
    file = tmp_path / "routines.db"
    db = Store(file)
    db.settings(briefing=False)
    b = Assistant(db, lambda: now, Planner(db))
    b.ask("Remind me to read daily at 11 PM")
    b.ask("yes")
    b._clock = lambda: now.replace(hour=23)
    assert not b.planner.tick(b)
    db.db.close()
    db = Store(file)
    b = Assistant(db, lambda: now + timedelta(days=6), Planner(db))
    assert b.planner.tick(b) == ["Missed 1 · read. Type missed to review."]
    assert not b.planner.tick(b)
    assert "read" in b.ask("missed")
    assert "22 Dec" in b.ask("list routines")
    db.db.close()


@pytest.mark.parametrize("request_text", [
    "Remind me every other Friday at 3 PM to read",
    "Remind me to read every day until Friday at 3 PM",
    "Remind me to read daily at 8 AM and 6 PM",
    "Remind me to call every two hours",
])
def test_unsupported_never_becomes_one_off(local, request_text):
    assert "Try" in local.ask(request_text)
    local.ask("yes")
    assert not any(local.db.rows(kind) for kind in ("task", "routine", "alert"))


def test_clocks_and_expiry(local, now):
    local.ask("Remind me every day to walk")
    local._clock = lambda: now + timedelta(minutes=6)
    assert "expired" in local.ask("noon")
    local.db.settings(timezone="America/New_York")
    tz = ZoneInfo("America/New_York")
    local._clock = lambda: datetime(2027, 3, 13, 11, tzinfo=tz)
    local.ask("Remind me every day at 2:30 AM to read")
    local.ask("yes")
    row, = local.db.rows("routine")
    assert row["at"].startswith("2027-03-14T03:30")
    local._clock = lambda: datetime(2027, 3, 14, 9, tzinfo=tz)
    local.planner.tick(local)
    assert local.db.rows("routine")[0]["at"].startswith("2027-03-15T02:30")


def test_day_after_tomorrow(local):
    assert "due Friday" in local.ask("Add read chapter due the day after tomorrow")
    assert "Friday" in local.ask("When am I free the day after tomorrow?")
    assert "Reserve Test locally on Friday" in local.ask(
        "I have a test the day after tomorrow from 9 AM to 11 AM")
