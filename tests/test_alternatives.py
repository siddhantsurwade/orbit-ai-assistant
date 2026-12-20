from datetime import timedelta
from unittest.mock import Mock

import pytest

from orbit.alternatives import Options, Conflict
from orbit.planner import Planner
from orbit.providers import Google
from orbit.store import record


@pytest.fixture
def lab(bot):
    bot.planner = Planner(bot.db)
    bot.ask("I have a lab tomorrow from noon to 3 PM")
    bot.ask("yes")
    return bot


MOVIE = "I have a movie tomorrow from 1 PM to 4 PM"


def test_original_commitment_is_untouched(lab):
    before = lab.db.rows("session")
    assert isinstance(lab.ask(MOVIE), Conflict)
    assert not lab.pending
    results = lab.ask("Find another time")
    assert isinstance(results, Options)
    assert "3 PM – 6 PM" in results and "9 AM – 12 PM" in results
    assert "9 AM to 12 PM" in lab.ask("the second one")
    assert lab.db.rows("session") == before
    assert "Reserved Movie" in lab.ask("yes")
    assert "Undone" in lab.ask("undo")
    assert lab.db.rows("session") == before


def test_correction_and_invalid_choice(lab):
    lab.ask(MOVIE)
    assert "5 PM – 8 PM" in lab.ask("find another time after 5 PM")
    assert "listed number" in lab.ask("option three")
    assert "8 PM to 11 PM" in lab.ask("actually make it 8 PM")
    lab.ask(MOVIE)
    assert "9 AM – 12 PM" in lab.ask("anything earlier")
    assert "Friday" in lab.ask("How about Friday afternoon?")
    assert "Friday" in lab.ask("go with the first one")
    assert "Cancelled" in lab.ask("no")
    assert len(lab.db.rows("session")) == 1


def test_move_after_options_keeps_the_appointment_and_duration(lab):
    lab.ask(MOVIE)
    lab.ask("find another time")
    revised = lab.ask("Move it to 7 p.m.")
    assert "Reserve Movie" in revised and "7 PM to 10 PM" in revised
    assert "Reserved Movie" in lab.ask("yes")


def test_stale_selection_and_fresh_availability(lab, now):
    lab.ask(MOVIE)
    choices = lab.ask("other options")
    a, _ = choices.slots[0]
    other = record("session", title="Class", task=None, fixed=True, minutes=30,
                   calendar=None, start=a.isoformat())
    lab.db.save(other)
    assert "overlaps Class" in lab.ask("one")
    assert not lab.pending
    lab.ask("anything later")
    lab._clock = lambda: now + timedelta(minutes=6)
    assert "expired" in lab.ask("first")
    assert not lab.pending


def test_moving_work_keeps_deadline_and_all_future_alerts(lab):
    b = lab
    b.ask("Add DBMS due tomorrow at 5 PM needs 90 minutes")
    b.ask("Find me an hour for DBMS tomorrow at 9 AM")
    b.ask("yes, remind me 10 minutes before")
    b.ask("remind me 20 minutes before I start")
    before = b.db.rows("alert")
    tasks = b.db.rows("task")
    assert len(before) == 2
    assert "overlaps Lab" in b.ask("Move it to 1 PM")
    assert not b.pending
    result = b.ask("anything later")
    assert len(result.slots) == 2 and result.slots[-1][1].hour == 17
    assert "3 PM to 4 PM" in b.ask("first")
    assert "2:40 PM and 2:50 PM" in b.ask("yes")
    assert sorted(a["at"][11:16] for a in b.db.rows("alert")) == ["14:40", "14:50"]
    assert b.db.rows("task") == tasks
    b.ask("undo")
    assert b.db.rows("alert") == before


def test_change_while_work_preview_open(lab, now):
    b = lab
    cal = b.planner.calendar = Mock()
    cal.target = "selected"
    cal.busy.return_value = []
    b.ask("Add algebra notes")
    b.ask("find me 30 minutes for algebra tomorrow morning")
    cal.busy.return_value = [(now + timedelta(hours=23), now + timedelta(hours=24))]
    assert "calendar is busy" in b.ask("yes")
    assert "Calendar checked" in b.ask("find another time")
    assert "9 AM to 9:30 AM" in b.ask("first")
    cal.busy.side_effect = OSError()
    assert "unavailable" in b.ask("yes")
    assert len(b.db.rows("session")) == 1 and not cal.push.called


def test_offline_does_not_claim_alternatives(lab):
    lab.ask(MOVIE)
    lab.planner.calendar = Mock()
    assert "changed" in lab.ask("find another time")
    lab.ask(MOVIE)
    lab.planner.calendar.busy.side_effect = OSError()
    assert "couldn’t check" in lab.ask("find another time")
    assert not lab.pending


def test_provider_excludes_only_the_original_event(bot, now):
    api = Mock()
    start, end = now, now + timedelta(hours=1)
    events = [{"id": "original"}, {"id": "second", "start": {"dateTime": start.isoformat()},
              "end": {"dateTime": end.isoformat()}}, {"id": "ignore", "transparency": "transparent"}]
    api.side_effect = [{"calendars": {"mine": {"busy": [{}]}}}, {"items": events}]
    google = Google(bot.db, api, {"target": "mine", "ids": ["mine"]})
    assert google.busy(now, now + timedelta(hours=8), "original") == [(start, end)]
