from datetime import timedelta
from unittest.mock import Mock

import pytest

from orbit.planner import Planner

LAB = "I have a DBMS lab every Monday and Wednesday from 10 AM to 11 AM for 2 weeks"


@pytest.fixture
def local(bot):
    bot.planner = Planner(bot.db)
    return bot


def test_series_alerts_cancel_future_and_undo(local, now):
    b = local
    assert "Save 4 appointments" in b.ask(LAB)
    assert not b.db.rows("session")
    assert "10 minutes before each" in b.ask("Yes, remind me 10 minutes before")
    assert len(b.db.rows("session")) == len(b.db.rows("alert")) == 4
    assert "9:50 AM" in b.ask("agenda Monday")
    assert not b.db.rows("task") and not b.db.pending()
    b._clock = lambda: now + timedelta(days=1)
    assert "3 upcoming" in b.ask("List series")
    assert "yes or no" in b.ask("Cancel series DBMS")
    assert "Removed 3" in b.ask("yes")
    assert len(b.db.rows("session")) == len(b.db.rows("alert")) == 1
    b.ask("undo")
    assert len(b.db.rows("session")) == len(b.db.rows("alert")) == 4


def test_conflicts_excluded_before_consent_and_checked_again(local, now):
    b = local
    cal = b.planner.calendar = Mock()
    cal.busy.return_value = [(now, now + timedelta(hours=2))]
    reply = b.ask(LAB)
    assert "Skip busy dates · 16 Dec" in reply and "Save 3" in reply
    cal.busy.return_value = []
    assert "changed" in b.ask("yes")
    assert not b.db.rows("session")
    cal.busy.side_effect = OSError()
    assert "unavailable" in b.ask(LAB)
    assert not b.pending and not cal.push.called


def test_repeat_clarifications_and_bounded_horizon(local):
    b = local
    assert "What time" in b.ask("I have a lab every Monday")
    assert "How long" in b.ask("5 PM")
    assert "5 PM – 6:30 PM" in b.ask("an hour and a half")
    assert "3 PM – 4:30 PM" in b.ask("Actually make it 3 PM")
    assert "Save 2" in b.ask("for two weeks")
    b.ask("yes")
    assert {row["minutes"] for row in b.db.rows("session")} == {90}
    reply = b.ask("Every Monday I have cricket at 3 PM for an hour")
    assert "Skip busy dates" in reply and "Save 2" in reply
    b.ask("yes")
    assert len(b.db.rows("session")) == 4
    b.ask("undo")
    assert len(b.db.rows("session")) == 2


@pytest.mark.parametrize("phrase", [
    "I have a class every other Monday from 7 AM to 8 AM",
    "Schedule class every Monday at 7 PM for 1 hour for 12 weeks",
    "I have class every Monday from 7 PM to 4 PM",
    "I have class every Monday from 11 PM to 1 AM",
    "I have a lab every Monday at 10 AM for 90 minutes except Friday",
])
def test_unsupported_series_never_silently_creates_one_event(local, phrase):
    local.ask(phrase)
    local.ask("yes")
    assert not local.db.rows("session") and not local.db.rows("routine")


def test_task_and_reminder_commands_stay_separate(local):
    b = local
    assert "repeating reminder" in b.ask("Remember to call home every Friday at 5 PM")
    b.ask("yes")
    assert len(b.db.rows("routine")) == 1
    assert not b.db.rows("session") and not b.db.rows("alert")
