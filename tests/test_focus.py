from datetime import timedelta

import pytest

from orbit.commands import Assistant
from orbit.planner import Planner
from orbit.store import Store


@pytest.fixture
def assistant(bot):
    bot.planner = Planner(bot.db)
    bot.db.settings(briefing=False)
    return bot


def test_named_focus_pause_resume(assistant, now):
    b = assistant
    b.ask("Add DBMS assignment due Friday at 5 PM")
    tasks = b.db.rows("task")
    assert "DBMS" in b.ask("focus on DBMS for 25 minutes")
    assert "Stop the timer" in b.ask("take a break")
    b._clock = lambda: now + timedelta(minutes=7)
    assert "18:00" in b.ask("pause timer")
    b._clock = lambda: now + timedelta(hours=1)
    assert not b.planner.tick(b)
    assert "18:00" in b.ask("time left")
    assert "10:18 AM" in b.ask("resume focus")
    b._clock = lambda: now + timedelta(minutes=78)
    assert "DBMS assignment" in b.planner.tick(b)[0]
    assert not b.planner.tick(b)
    assert "25 minutes" in b.ask("focus stats")
    assert b.db.rows("task") == tasks and not b.db.rows("session")
    assert "05:00" in b.ask("take a break")
    b.ask("stop break")
    assert not b.db.pref("focus_timer")
    assert "25 minutes" in b.ask("focus stats")


def test_reject_overlap_and_recheck_resume(assistant):
    b = assistant
    b.ask("I have a call today at 9:20 AM for half an hour")
    b.ask("yes")
    assert "Try 20 minutes" in b.ask("start focus")
    assert not b.db.pref("focus_timer")
    assert "20:00" in b.ask("start a 20-minute focus session")
    b.ask("pause timer")
    b.ask("I have a class today at 9:10 AM for 5 minutes")
    b.ask("yes")
    assert "overlaps" in b.ask("resume timer")
    assert b.db.pref("focus_timer")["end"] is None


def test_focus_defers_only_routine_briefing(assistant, now):
    b = assistant
    b.db.settings(briefing=True)
    b.ask("Remind me to submit today at 9:05 AM")
    b.ask("focus for 10 minutes")
    b._clock = lambda: now + timedelta(minutes=5)
    assert b.planner.tick(b) == ["Reminder · submit"]
    b._clock = lambda: now + timedelta(minutes=10)
    done, brief = b.planner.tick(b)
    assert "Focus finished" in done and "Due today" in brief
    assert b.planner.tick(b) == []


def test_restart_and_quiet_hours(tmp_path, now):
    path = tmp_path / "timer.db"
    db = Store(path)
    db.settings(briefing=False)
    b = Assistant(db, lambda: now.replace(hour=21, minute=55), Planner(db))
    b.ask("focus for 10 minutes")
    db.db.close()
    db = Store(path)
    b = Assistant(db, lambda: now.replace(hour=23), Planner(db))
    assert not b.planner.tick(b)
    assert db.pref("timer_notice")
    b._clock = lambda: now + timedelta(days=1)
    assert len(b.planner.tick(b)) == 1
    assert not b.planner.tick(b)
    assert "0 minutes" in b.ask("focus stats")
    db.db.close()
