from datetime import timedelta, timezone
from unittest.mock import Mock

import pytest

from orbit.dates import instant
from orbit.planner import Planner
from orbit.store import record


@pytest.fixture
def planner(bot):
    bot.planner = Planner(bot.db)
    bot.ask("Add DBMS project due Friday at 7 PM needs 4 hours")
    bot.ask("Add presentation needs two hours")
    bot.ask("I have a movie tomorrow from 5 PM to 8 PM")
    bot.ask("yes")
    return bot


def test_week_view_respects_dates_and_repeating_items(planner, now):
    b = planner
    b.ask("Remind me to stretch every weekday at 7 PM")
    b.ask("yes")
    view = b.ask("What's on my calendar this week?")
    assert view.days[0].weekday() == 0 and view.days[-1].weekday() == 6
    assert "Movie" in view and "Due · DBMS project" in view
    view = b.ask("Show my week")
    assert view.days[0] == now.date() and view.count("stretch (repeats)") == 5
    assert "Movie" not in b.ask("what does next week look like?")
    assert "summary" not in view.spoken and "ORBIT" in view.spoken


def test_revise_then_commit_all_or_undo_all(planner, now):
    b = planner
    before = b.db.rows("session")
    assert "yes or no" in b.ask("Plan my week")
    b.ask("after 6 PM instead")
    proposal = b.ask("Keep weekends free")
    assert "360 min" in proposal
    assert "Weekdays" in proposal
    assert b.db.rows("session") == before
    assert "Saved" in b.ask("yes")
    assigned = {}
    for start, end, row in b.planner.blocks(now):
        if not row["task"]:
            continue
        assert start.weekday() < 5 and 18 <= start.hour < 22
        assert end.hour < 22 or end.hour == 22 and end.minute == 0
        assert not (start.weekday() == 3 and start.hour < 20)
        task = b.db.get(row["task"])
        if task["due"]:
            assert end <= instant(task["due"], now.tzinfo)
        assigned[row["title"]] = assigned.get(row["title"], 0) + row["minutes"]
    assert assigned == {"DBMS project": 240, "presentation": 120}
    assert "No unscheduled" in b.ask("plan my week")
    assert "Undone" in b.ask("undo")
    assert b.db.rows("session") == before


def test_expired_and_rejected_proposals(planner, now):
    b = planner
    b.ask("plan my week")
    b.ask("no")
    b.ask("yes")
    b.ask("plan next week, weekdays only")
    b._clock = lambda: now + timedelta(minutes=6)
    assert "expired" in b.ask("after noon")
    b.ask("yes")
    assert len(b.db.rows("session")) == 1
    assert "Try" in b.ask("plan my week after 6")
    assert not b.pending


def test_remote_conflict_change_and_offline(planner, now):
    b = planner
    cal = b.planner.calendar = Mock()
    cal.busy.return_value = []
    b.ask("plan my week")
    utc = now.astimezone(timezone.utc)
    cal.busy.return_value = [(utc, utc + timedelta(days=1))]
    assert "Nothing saved" in b.ask("yes")
    b.ask("plan my week")
    cal.busy.side_effect = OSError()
    assert "unavailable" in b.ask("yes")
    assert "couldn’t check" in b.ask("plan my week")
    assert not cal.push.called and len(b.db.rows("session")) == 1


def test_estimates_are_reserved_once_and_proposals_track_changes(planner, now):
    b = planner
    b.ask("plan my week")
    task = b.db.rows("task")[0]
    b.db.save(record("session", title=task["title"], task=task["id"], minutes=60, calendar=None,
                     start=now.replace(hour=21).isoformat()))
    assert "changed" in b.ask("yes")
    assert "300 min" in b.ask("plan my week")
    b.db.save(dict(task, status="Done"))
    assert "changed" in b.ask("yes")
    assert len(b.db.rows("session")) == 2


def test_unestimated_once_and_unscheduled_remainder(bot, now):
    bot.planner = Planner(bot.db)
    bot.ask("Add notes")
    bot.ask("Add long assignment needs 20 hours")
    result = bot.ask("plan next week after 9 PM, weekdays only")
    assert result.count(" · notes") == 1 and "still unscheduled" in result
    assert "Sat " not in result and "Sun " not in result
    assert "Saved" in bot.ask("yes")
    assert 0 < len(bot.db.rows("session")) <= 12
    assert all(instant(s["start"], now.tzinfo).date() >= now.date() + timedelta(days=5)
               for s in bot.db.rows("session"))
