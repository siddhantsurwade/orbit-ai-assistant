import re
from xml.etree import ElementTree

from orbit.narration import markup, selected_voice
from orbit.planner import Planner
from orbit.store import task


def test_replies_are_specific_to_the_change(bot):
    bot.planner = Planner(bot.db)
    reply = bot.ask("Add my DBMS assignment due Friday at 5pm.")
    assert "Inbox" not in reply and "Friday at 5 PM" in reply
    assert bot.ask("Move it to 8pm") == "DBMS assignment is now due Friday at 8 PM."
    assert bot.ask("Prioritize it high") == "I’ve marked “DBMS assignment” as high priority."
    listing = bot.ask("List tasks")
    assert listing == "DBMS assignment, high priority, due Friday at 8 PM"
    for command in ["help", "Complete it", "Reopen it", "Delete it"]:
        text = bot.ask(command)
        assert not re.search(r"#|Inbox|\b0 min|Updated", text)


def test_correct_dictated_project_and_preserve_existing_title(bot):
    bot.ask("Add my DBMS assignment to college, you Friday at 5pm.")
    row = bot.db.get(bot.focus)
    assert row["title"] == "DBMS assignment" and row["project"] == "college"
    assert "T17:00" in row["due"]
    old = task("DBM assignment to college, you Friday at 5pm", due="2026-12-18T20:00:00+05:30")
    bot.db.change(old)
    bot.focus = old["id"]
    assert bot.ask("Prioritize it high") == "I’ve marked “DBM assignment” as high priority."
    assert bot.db.get(old["id"])["title"] == old["title"]
    assert old["title"] in bot.ask("Remove it")


def test_numbered_choices_keep_distinct_tasks(bot):
    bot.ask("Add report to School")
    bot.ask("Add report to Work")
    prompt = bot.ask("Prioritize report high")
    assert "#" not in prompt and "1. report, School" in prompt and "2. report, Work" in prompt
    bot.ask("2")
    assert [r["priority"] for r in bot.db.rows("task")] == ["Normal", "High"]


def test_local_voice_preference_and_untrusted_input():
    installed = {"a": ("David", "Male"), "b": ("Zira", "Female")}
    assert selected_voice("female", installed) == "b"
    assert selected_voice("missing", installed) is None
    assert selected_voice("a", installed) == "a"
    title = '<voice required="Name=Other">A & B</voice>'
    root = ElementTree.fromstring(markup(title, 2))
    assert root.text == title and len(root) == 0
