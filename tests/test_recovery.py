from datetime import timedelta
from unittest.mock import Mock

import pytest

from orbit.commands import Assistant
from orbit.planner import Planner
from orbit.replies import CardAction
from orbit.store import Store, record, task


@pytest.fixture
def work(bot, now):
    bot.planner = Planner(bot.db)
    bot.ask("Add DBMS assignment due Friday at 5 PM needs two hours")
    bot.ask("Find me an hour for DBMS today at 10 AM")
    assert "Planned locally" in bot.ask("yes")
    bot._clock = lambda: now + timedelta(hours=3)
    return bot


def session(row, start, length=30, **values):
    return record("session", title=row["title"], task=row["id"], start=start.isoformat(),
                  minutes=length, calendar=values.pop("calendar", None), **values)


def test_review_is_explicit_and_preserves_estimate(work):
    b = work
    task_before, = b.db.rows("task")
    block, = b.db.rows("session")
    assert "Work sessions to review · 1" in b.ask("What did I miss?")
    assert "0 min logged" in b.ask("show my progress")
    assert "DBMS" in b.ask("catch me up")
    assert "reserve 60 min" in b.ask("I missed it")
    assert "reserve 45 min" in b.ask("Actually, I only did 15 minutes")
    assert "8 AM – 8:45 AM" in b.ask("tomorrow morning")
    assert "Thu 17 Dec, 5 PM – 5:45 PM" in b.ask("After 5 PM instead")
    assert b.db.rows("session") == [block]
    assert "Logged 15 min" in b.ask("yes, remind me 10 minutes before")
    alert, = b.db.rows("alert")
    assert alert["at"].startswith("2026-12-17T16:50")
    assert b.db.rows("task") == [task_before]
    assert "15 min logged · 45 min booked · 60 min to plan" in b.ask("show progress")
    assert "60 min · 2 blocks" in b.ask("Plan my week")
    assert "No local work" in b.ask("review work")
    assert "Which one" in b.ask("move session DBMS to 9 PM")
    assert "work log" in b.ask("the first one")
    assert "Undone" in b.ask("undo")
    assert b.db.rows("session") == [block]
    assert not b.db.rows("alert")
    assert "120 min to plan" in b.ask("my progress")


@pytest.mark.parametrize("phrase", ["I missed my DBMS session", "I skipped the DBMS block",
                                    "Reschedule missed work", "I missed my session"])
def test_never_assumes_missed_time(work, phrase):
    assert "Log 0 of 60" in work.ask(phrase)
    work.ask("no")
    work.ask("yes")
    assert "worked" not in work.db.rows("session")[0]


def test_remaining_work_shared_and_card_snapshot(work):
    b = work
    current, = b.db.rows("task")
    b.db.save(dict(current, estimate=65))
    card = b.ask("review sessions")
    action = CardAction("Worked", card.rows[0])
    assert "Log 60 of 60" in b.ask(action)
    assert "Logged 60" in b.ask("yes")
    assert "changed" in b.ask(action)
    assert "5 min" in b.ask("plan tomorrow")
    assert "for 5 min" in b.ask("next")
    assert "work log" in b.ask("move session DBMS to 9 PM")
    assert "work log" in b.ask("cancel session DBMS")
    assert "5 min to plan" in b.ask("my progress")


def test_combined_speech_revision_and_same_day_log_only(work):
    b = work
    assert "Thu 17 Dec, 5 PM – 5:45 PM" in b.ask(
        "I only did 15 minutes of DBMS. Can you reschedule the rest for tomorrow after 5 p.m.?")
    assert "Thu 17 Dec, 8 PM – 8:45 PM" in b.ask("Move it to 8 p.m.")
    assert "Thu 17 Dec, 6 PM – 6:45 PM" in b.ask("Actually, 6 PM")
    b.ask("log only")
    b.ask("yes")
    assert len(b.db.rows("session")) == 1
    assert "15 min logged · 0 min booked · 105 min to plan" in b.ask("progress")
    assert "DBMS" in b.ask("plan the rest of my day")
    row = b.db.rows("task")[0]
    b.db.save(session(row, b.now + timedelta(days=1)))
    assert "schedule changed" in b.ask("yes")


def test_missed_block_in_single_turn_and_new_draft(work):
    assert "Thu 17 Dec, 5 PM – 6 PM" in work.ask("I missed my DBMS session, fit it in tomorrow evening")
    work.end_conversation()
    assert "Log " not in work.ask("8 PM")
    assert "reserve 60 min" in work.ask("I missed DBMS")
    work.ask("cancel")
    assert not work.pending and not work.work_draft


def test_duplicate_titles_choose_by_number_and_expiry(work, now):
    b = work
    twin = task("DBMS assignment", estimate=35)
    earlier = session(twin, now - timedelta(hours=2))
    b.db.save(twin, earlier)
    assert "Which work session" in b.ask("I did 10 minutes of DBMS")
    assert "Log 10 of 30" in b.ask("the second one")
    assert "No new booking" in b.ask("just log it")
    assert "Logged 10" in b.ask("yes")
    assert b.db.get(earlier["id"])["worked"] == 10
    assert "worked" not in b.db.rows("session")[0]
    b.ask("review work")
    assert "Log 60 of 60" in b.ask("I finished it")
    b._clock = lambda: now + timedelta(hours=3, minutes=6)
    assert "expired" in b.ask("tomorrow")
    assert b.db.get(twin["id"])["status"] == "Open"
    assert not b.pending


def test_reject_changed_task_and_new_reservation(work, now):
    b = work
    row, = b.db.rows("task")
    b.ask("I did 20 minutes of DBMS")
    b.db.save(dict(row, estimate=45))
    assert "changed" in b.ask("yes")
    assert "reserve 25 min" in b.ask("I did 20 minutes of DBMS")
    b.db.save(session(row, now + timedelta(days=1)))
    assert "changed" in b.ask("yes")
    assert "No new booking" in b.ask("I did 20 minutes of DBMS")
    b.ask("yes")
    assert len(b.db.rows("session")) == 2


def test_dont_move_fixed_or_remote_or_expired(work, now):
    b = work
    row, = b.db.rows("task")
    old = now - timedelta(days=8)
    b.db.save(session(row, now, fixed=True), session(row, now, calendar="Google"),
              session(row, old), session(row, now, _conflict=True), session(row, now, series="team"),
              session(row, b.now), session(row, now, _remote="existing"))
    assert len(b.ask("review work").rows) == 1
    for extra in [dict(_conflict=True), dict(_uncertain=True), dict(status="Done"), dict(deleted=True)]:
        b.db.save(dict(row, **extra))
        assert "No local" in b.ask("review work")


def test_exact_conflict_overdue_and_too_many_minutes(work):
    b = work
    row, = b.db.rows("task")
    b.ask("I have a movie today from 1 PM to 4 PM")
    b.ask("yes")
    assert "How much" in b.ask("I did 80 minutes of DBMS")
    assert not b.pending
    assert "reserve 45" in b.ask("15 minutes")
    assert "No free slot" in b.ask("at 1 PM")
    assert "4 PM – 4:45 PM" in b.ask("after 1 PM")
    b.db.save(dict(row, due=b.now.isoformat()))
    assert "changed" in b.ask("yes")
    assert "won’t fit" in b.ask("I missed my DBMS session")
    assert "Logged 0" in b.ask("yes")
    assert len(b.db.rows("session")) == 2


def test_remote_race_and_reminder_in_past(work):
    b = work
    cal = b.planner.calendar = Mock()
    cal.busy.return_value = []
    b.ask("I missed my DBMS session")
    assert "past" in b.ask("yes, remind me 15 minutes before")
    b.ask("I missed my DBMS session")
    cal.busy.return_value = [(b.now, b.now + timedelta(hours=1))]
    assert "no longer free" in b.ask("yes")
    assert "1 PM – 2 PM" in b.ask("I missed my session")
    cal.busy.side_effect = OSError()
    assert "unavailable" in b.ask("yes")
    assert "couldn’t check" in b.ask("I missed my session")
    assert not cal.push.called
    assert len(b.db.rows("session")) == 1 and "worked" not in b.db.rows("session")[0]


def test_undo_after_restart_and_unestimated_tasks(tmp_path, now):
    path = tmp_path / "planner.sqlite3"
    db = Store(path)
    row = task("Maths")
    block = session(row, now - timedelta(hours=2))
    db.save(row, block)
    b = Assistant(db, lambda: now, Planner(db))
    b.ask("review work")
    b.ask("I did it")
    b.ask("yes")
    db.db.close()
    db = Store(path)
    b = Assistant(db, lambda: now, Planner(db))
    assert "No unscheduled" in b.ask("plan my week")
    assert "Undone" in b.ask("undo")
    assert db.rows("session") == [block]
    assert "25 min" in b.ask("plan my week")
    db.db.close()
