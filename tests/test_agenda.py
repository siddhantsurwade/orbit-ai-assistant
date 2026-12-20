from datetime import timedelta, timezone
from unittest.mock import Mock

from orbit.planner import Planner


def test_agenda_and_free_time_distinguish_deadlines_from_reservations(bot):
    bot.planner = Planner(bot.db)
    bot.ask("Tomorrow I have a movie scheduled on 1 p.m.")
    bot.ask("three hours")
    bot.ask("yes")
    bot.ask("Add essay due tomorrow at 5 PM")
    bot.ask("Remind me to buy popcorn tomorrow at noon")
    reply = bot.ask("What's my day like tomorrow?")
    assert reply.index("12 PM · Remind · buy popcorn") < reply.index("1 PM – 4 PM · Movie") < reply.index("5 PM · Due · essay")
    assert bot.ask("agenda tomorrow") == reply
    assert "No plans" in bot.ask("agenda today")
    slots = bot.ask("When am I free tomorrow?")
    assert "8 AM – 1 PM" in slots and "4 PM – 10 PM" in slots and "Only local" in slots
    assert "Movie" in bot.ask("Am I free tomorrow from 1 p.m. to 4 p.m.?")
    assert "Free at 4 PM" in bot.ask("Am I free tomorrow at 4 PM?")
    assert "4 PM – 10 PM" in bot.ask("Do I have half an hour tomorrow after 3 pm?")
    assert len(bot.db.rows("session")) == 1 and len(bot.db.rows("task")) == 2


def test_free_time_checks_remote_blocks_and_reports_offline(bot, now):
    cal = Mock()
    bot.planner = Planner(bot.db, cal)
    cal.busy.return_value = [(now + timedelta(minutes=20), now + timedelta(hours=1))]
    reply = bot.ask("Do I have thirty minutes today before 11 AM?")
    assert "10 AM – 11 AM" in reply and "9 AM –" not in reply and "selected calendars" in reply
    assert "Busy" in bot.ask("Am I free at 9:45 am?")
    cal.busy.side_effect = OSError()
    assert "Only local" in bot.ask("Am I free at 9:45 am?")


def test_utc_busy_boundaries_become_local_display_and_stored_times(bot, now):
    cal = Mock()
    utc = now.astimezone(timezone.utc)
    cal.busy.return_value = [(utc, utc + timedelta(hours=1))]
    bot.planner = Planner(bot.db, cal)
    assert "10 AM – 10 PM" in bot.ask("When am I free today?")
    assert "9 AM to 10 AM" in bot.ask("Am I free at 9:30 AM?")
    bot.ask("Add report")
    assert "10 AM – 10:25 AM" in bot.ask("plan my day")
    bot.ask("yes")
    assert bot.db.rows("session")[0]["start"].endswith("10:00:00+05:30")


def test_background_reminder_does_not_steal_an_active_task(bot, now):
    bot.planner = Planner(bot.db)
    bot.db.settings(briefing=False)
    bot.ask("Remind me to stretch in one minute")
    bot.ask("Add report due Friday at 5 PM")
    bot._clock = lambda: now + timedelta(minutes=1)
    assert bot.planner.tick(bot) == ["Reminder · stretch"]
    assert "9:11 AM" in bot.ask("Snooze for ten minutes")
    assert "report is now due Friday at 8 PM" in bot.ask("Move it to 8 PM")
    assert not bot.db.rows("task")[0]["due"]


def test_unfinished_reminders_accept_time_cancel_and_expire(bot, now):
    bot.planner = Planner(bot.db)
    assert "Thursday" in bot.ask("Remind me to check submission tomorrow at 5")
    assert not bot.db.rows("task")
    assert "Thursday at 8 PM" in bot.ask("actually make it 8 PM")
    assert bot.db.rows("task")[0]["title"] == "check submission"
    bot.ask("Remind me to stretch")
    assert "9:20 AM" in bot.ask("in twenty minutes")
    bot.ask("Remind me to buy fruit")
    bot.ask("cancel")
    bot.ask("at noon")
    assert len(bot.db.rows("alert")) == 2
    bot.ask("Remind me to buy fruit")
    bot._clock = lambda: now + timedelta(minutes=6)
    assert "expired" in bot.ask("noon")
    assert len(bot.db.rows("alert")) == 2


def test_dayparts_compound_lengths_and_corrections(bot):
    bot.planner = Planner(bot.db)
    assert "Saturday" in bot.ask("Add DBMS due in three days needs 1h30m")
    assert bot.db.rows("task")[0]["estimate"] == 90
    assert "8 AM to 9 AM" in bot.ask("Schedule time for DBMS tomorrow morning")
    bot.ask("no")
    assert "12 PM to 12:30 PM" in bot.ask("Find me 30 minutes for DBMS tomorrow afternoon")
    bot.ask("no")
    assert "12 PM – 5 PM" in bot.ask("When am I free tomorrow afternoon?")
    assert "Friday" in bot.ask("What about the day after tomorrow?")
    assert "5 PM – 10 PM" in bot.ask("How about evening?")
    assert "10:30 AM" in bot.ask("Remind me to stretch in an hour and a half")
    assert "call home Saturday" in bot.ask("Remind me in 3 days at 6 PM to call home")
    assert bot.db.rows("alert")[-1]["title"] == "call home"
    assert "3:30 PM" in bot.ask("I have a movie tomorrow at 2 PM for an hour and thirty minutes")
    assert "4 PM to 5:30 PM" in bot.ask("What about 4 PM?")
    assert not bot.db.rows("session")


def test_find_time_never_spills_into_a_later_period(bot):
    bot.planner = Planner(bot.db)
    bot.ask("Add review notes due Friday")
    bot.ask("I have a lab tomorrow from 8 AM to noon")
    bot.ask("yes")
    assert "No gap" in bot.ask("Find time for review notes tomorrow morning")
    assert not bot.pending
    assert "12 PM to 12:25 PM" in bot.ask("Find time for review notes tomorrow")


def test_remember_request_is_previewed_even_without_model(bot):
    bot.planner = Planner(bot.db)
    assert "Add “buy fruit” as a task?" in bot.ask("Remember to buy fruit")
    assert not bot.db.rows("task")
    bot.ask("yes")
    assert "due Friday at 5 PM" in bot.ask("Remember to submit by Friday at 5 PM")
    bot.ask("no")
    assert "Set a reminder" in bot.ask("Remember to study tomorrow at 5 PM")
    assert not bot.db.rows("alert")
    bot.ask("yes")
    assert bot.db.rows("alert")[0]["title"] == "study"
    assert len(bot.db.rows("task")) == 2


def test_no_false_availability(bot, now):
    bot.planner = Planner(bot.db)
    assert "both times" in bot.ask("Am I free tomorrow from 1 to 4pm?")
    assert "Which day" in bot.ask("When am I free this weekend?")
    assert "passed" in bot.ask("Am I free today from 8 AM to 10 AM?")
    assert "AM or PM" in bot.ask("Am I free at 1?")
    assert "one day" in bot.ask("When am I free today and tomorrow?")
    assert "25:00" in bot.ask("focus for twenty-five minutes")
    assert "9:25 AM" in bot.ask("agenda today")
    assert "9:25 AM – 10 PM" in bot.ask("When am I free?")
    assert "9:25 AM" in bot.ask("Am I free at 9:10 AM?")
    bot._clock = lambda: now + timedelta(seconds=20)
    assert "No matching" in bot.ask("Do I have 40 minutes today before 10 AM?")


def test_read_only_follow_ups_expire(bot, now):
    bot.planner = Planner(bot.db)
    bot.ask("Do I have 45 minutes today after 4 PM?")
    assert "4 PM – 10 PM" in bot.ask("How about tomorrow?")
    assert "Thursday" in bot.ask("And at 5 PM?")
    assert "5 PM – 5:45 PM" in bot.ask("And Friday?")
    bot._clock = lambda: now + timedelta(minutes=6)
    assert "ORBIT agenda" in bot.ask("What about tomorrow?")
    assert not bot.db.rows("session")


def test_natural_task_confirmation_correction_cancel_and_due_filter(bot, now):
    bot.planner = Planner(bot.db)
    assert "as a task" in bot.ask("I have a DBMS project due Friday at 5 p.m.")
    assert "Friday at 8 PM" in bot.ask("No, make it eight PM.")
    assert not bot.db.rows("task") and not bot.db.rows("session")
    bot.ask("yes")
    assert "DBMS project" in bot.ask("What tasks are due Friday?")
    assert "No open tasks" in bot.ask("What's due tomorrow?")
    assert "yes or no" in bot.ask("I need to submit my report by tomorrow at noon")
    bot.ask("no")
    assert "as a task" in bot.ask("My essay is due Thursday")
    bot._clock = lambda: now + timedelta(minutes=6)
    assert "expired" in bot.ask("actually at noon")
    bot.ask("yes")
    assert len(bot.db.rows("task")) == 1


def test_relative_reminders_are_durable_and_avoid_double_times(bot, now):
    bot.planner = Planner(bot.db)
    bot.db.settings(briefing=False)
    assert "9:20 AM" in bot.ask("Remind me in twenty minutes to stretch.")
    assert "9:30 AM" in bot.ask("Remind me to call home in half an hour")
    assert "one reminder time" in bot.ask("Remind me in 20 minutes to call tomorrow at 4 PM")
    assert [r["title"] for r in bot.db.rows("task")] == ["stretch", "call home"]
    bot._clock = lambda: now + timedelta(minutes=20)
    assert bot.planner.tick(bot) == ["Reminder · stretch"]


def test_imminent_briefing_and_timer_protection(bot, now):
    bot.planner = Planner(bot.db)
    bot.ask("start focus")
    assert "overlaps your running timer" in bot.ask("I have a call today at 9:05 AM for 20 minutes")
    bot.ask("stop timer")
    bot.ask("I have a call today at 9:05 AM for 20 minutes")
    bot.ask("yes")
    bot._clock = lambda: now + timedelta(minutes=4, seconds=41)
    assert "under a minute" in bot.ask("briefing")
