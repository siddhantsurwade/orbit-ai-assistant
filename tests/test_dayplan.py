from datetime import timedelta
from unittest.mock import Mock

import pytest

from orbit.planner import Planner


@pytest.fixture
def planner(bot):
    bot.planner = Planner(bot.db)
    bot.ask("Add assignment due tomorrow at 5 PM needs two hours")
    bot.ask("Add slides needs 15 minutes")
    bot.ask("Add test notes")
    bot.ask("Prioritize it high")
    bot.ask("I have a movie tomorrow at 1 PM for three hours")
    bot.ask("yes")
    return bot


def test_make_day_preview_commit_and_group_undo(planner):
    b = planner
    tasks, fixed = b.db.rows("task"), b.db.rows("session")
    reply = b.ask("Plan tomorrow after noon")
    assert "12 PM – 12:25 PM · assignment" in reply
    assert "12:30 PM – 12:55 PM · test notes" in reply
    assert "4 PM – 4:15 PM · slides" in reply
    assert b.db.rows("session") == fixed
    b.ask("no")
    assert b.db.rows("session") == fixed
    b.ask("plan tomorrow after noon")
    assert "3 blocks" in b.ask("yes")
    assert len(b.db.rows("session")) == 4
    assert "No open tasks" in b.ask("plan tomorrow")
    assert "Undone locally" in b.ask("undo")
    assert b.db.rows("session") == fixed and b.db.rows("task") == tasks


def test_day_checks_availability_twice_and_never_posts(planner, now):
    b = planner
    cal = b.planner.calendar = Mock()
    cal.busy.return_value = []
    b.ask("plan my day")
    cal.busy.return_value = [(now, now + timedelta(minutes=45))]
    assert "Nothing saved" in b.ask("yes")
    assert len(b.db.rows("session")) == 1
    assert "9:45 AM" in b.ask("plan my morning")
    assert "Saved" in b.ask("yes")
    assert not cal.push.called and not b.db.pending()
    cal.busy.side_effect = OSError()
    assert "couldn’t verify" in b.ask("plan tomorrow")
    assert b.pending is None


def test_proposal_expires_if_task_changes(planner):
    b = planner
    b.ask("plan my afternoon")
    first = b.db.rows("task")[0]
    b.db.save(dict(first, status="Done"))
    assert "expired or changed" in b.ask("yes")
    assert len(b.db.rows("session")) == 1


def test_focus_follows_current_work_and_never_extends_it(planner, now):
    b = planner
    b.ask("plan my day")
    b.ask("yes")
    b._clock = lambda: now + timedelta(minutes=12)
    assert "runs past" in b.ask("focus for 45 minutes")
    assert "busy" in b.ask("focus on slides for 10 minutes")
    assert "test notes · 23:00" in b.ask("start focus")
    b.ask("pause timer")
    b._clock = lambda: now + timedelta(minutes=15)
    assert "runs past" in b.ask("resume timer")
    assert b.db.pref("focus_timer")["end"] is None


def test_simulated_workdays_respect_windows_deadlines_and_undo(now):
    """Repeatable, offline simulation. The calendar always returns UTC."""
    from datetime import timezone
    from random import Random
    from zoneinfo import ZoneInfo

    from orbit.commands import Assistant
    from orbit.dates import instant
    from orbit.store import Store, task

    rng = Random(851)
    blocks = 0
    for i in range(360):
        tz = ZoneInfo(["Asia/Kolkata", "Europe/Paris", "America/Chicago"][i % 3])
        start = now.replace(tzinfo=tz, hour=rng.randint(6, 19), minute=rng.randrange(60), second=rng.randrange(60))
        midnight = start.replace(hour=0, minute=0, second=0)
        db = Store()
        db.settings(timezone=str(tz))
        remote = []
        for _ in range(rng.randint(1, 6)):
            a = midnight + timedelta(minutes=rng.randint(405, 1240))
            b = a + timedelta(minutes=rng.randint(15, 115))
            remote.append((a.astimezone(timezone.utc), b.astimezone(timezone.utc)))
        calendar = Mock()
        calendar.busy.return_value = remote
        planner = Planner(db, calendar)
        assistant = Assistant(db, lambda: start, planner)
        for j in range(6):
            due = midnight + timedelta(minutes=rng.randint(595, 1320))
            db.save(task(f"Item {j}", due=due.isoformat(), estimate=rng.choice([0, 4, 10, 20, 30, 45, 60]),
                         priority=rng.choice(["Urgent", "High", "Normal", "Low"])))
        original = db.rows("task")
        assistant.ask("plan my day")
        assert not db.rows("session")
        if assistant.pending:
            assistant.ask("yes")
            slots = sorted(planner.blocks(start), key=lambda t: t[0])
            assert 1 <= len(slots) <= 3
            blocks += len(slots)
            earliest = max(start + timedelta(minutes=10), midnight + timedelta(hours=8))
            for a, b, row in slots:
                assert earliest <= a < b <= midnight + timedelta(hours=22)
                assert b <= instant(db.get(row["task"])["due"], tz)
                assert not any(x < b and y > a for x, y in remote)
                earliest = b + timedelta(minutes=5)
            assert assistant.ask("undo").startswith("Undone")
            assert not db.rows("session") and db.rows("task") == original
        db.db.close()
    assert blocks > 750
