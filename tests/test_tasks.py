from datetime import timedelta
import pytest
from orbit.dates import resolve


def test_card_actions_target_the_record_and_version(bot):
    from orbit.replies import CardAction
    bot.ask("Add notes")
    bot.ask("Add notes")
    first, second = bot.ask("List tasks").rows
    bot.ask(CardAction("Done", second))
    assert bot.db.get(first["id"])["status"] == "Open"
    assert bot.db.get(second["id"])["status"] == "Done"
    bot.ask(CardAction("Reopen", bot.db.get(second["id"])))
    assert bot.db.get(second["id"])["status"] == "Open"
    bot.db.save(dict(first, title="new name"))
    assert "changed" in bot.ask(CardAction("Done", first))
    assert bot.db.get(first["id"])["status"] == "Open"


def test_lifecycle(bot):
    bot.ask("Add my DBMS practical file to College. It's due Friday at 5 PM and needs two hours.")
    row, = bot.db.rows("task")
    assert (row["title"], row["project"], row["estimate"]) == ("DBMS practical file", "College", 120)
    assert row["due"] == "2026-12-18T17:00:00+05:30"
    assert "8 PM" in bot.ask("Move it to 8 PM")
    assert "high priority" in bot.ask("Prioritize DBMS high")
    assert bot.db.get(bot.focus)["priority"] == "High"
    assert "Work" in bot.ask("Set project it to Work")
    assert "60 min" in bot.ask("Estimate DBMS one hour")
    assert "Draft" in bot.ask("Rename it to Draft")
    assert "Draft" in bot.ask("Search draft")
    assert "Done" in bot.ask("Mark that done")
    assert "Draft" not in bot.ask("List")
    assert "reopened" in bot.ask("Reopen it")
    assert bot.db.get(bot.focus)["status"] == "Open"
    assert "Reply yes" in bot.ask("Delete it")
    assert bot.db.rows("task")
    bot.ask("yes")
    assert not bot.db.rows("task")
    bot.ask("Undo that")
    assert bot.db.rows("task")[0]["id"] == row["id"]


def test_ambiguity_and_bulk(bot):
    bot.ask("Add Read notes")
    bot.ask("Add Read paper due Friday")
    assert "Which one" in bot.ask("complete read")
    assert "paper" in bot.ask("2")
    assert "notes" in bot.ask("delete all")
    bot.ask("no")
    assert len(bot.db.rows("task")) == 2
    bot.ask("complete all")
    bot.ask("yes")
    assert not [r for r in bot.db.rows("task") if r["status"] != "Done"]
    bot.ask("undo")
    assert "notes" in bot.ask("list")


def test_dates(bot, now):
    bot.ask("Add file due Friday")
    bot.ask("Add notes")
    assert [r["due"] for r in bot.db.rows("task")] == ["2026-12-18", None]
    assert resolve("Friday", now + timedelta(days=2)) == "2026-12-18"
    assert resolve("tomorrow", now.replace(hour=23, minute=59)) == "2026-12-17"
    assert resolve("tomorrow", now + timedelta(hours=15)) == "2026-12-18"
    with pytest.raises(ValueError):
        resolve("Friday at 5", now)
    assert "AM or PM" in bot.ask("add lab due Friday at 7")
    assert len(bot.db.rows("task")) == 2


def test_stale_confirmation(bot):
    bot.ask("add report")
    bot.ask("delete it")
    bot.db.save(dict(bot.db.rows("task")[0], title="newer"))
    assert "expired" in bot.ask("yes")
    assert "newer" in bot.ask("list")
    assert "changed" in bot.ask("undo")


@pytest.mark.parametrize("answer", ["8 p.m.", "Move it to 8 PM", "eight P. M.", "20:00"])
def test_time_clarification_keeps_friday_and_does_not_move_previous_task(bot, answer):
    bot.ask("Add other task due Monday")
    previous = bot.db.get(bot.focus)
    assert "AM or PM" in bot.ask("Add DBMS to College due Friday at 5")
    assert bot.db.rows("task") == [previous]
    assert "8 PM" in bot.ask(answer)
    assert bot.db.get(previous["id"]) == previous
    assert bot.db.get(bot.focus)["due"] == "2026-12-18T20:00:00+05:30"


def test_cancel_time_clarification(bot):
    bot.ask("Add DBMS to College due Friday at 5")
    bot.ask("cancel")
    bot.ask("Move it to 8 p.m.")
    assert not bot.db.rows("task")
