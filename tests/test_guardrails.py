from orbit.planner import Planner


def test_echoed_model_instruction_is_not_a_task_title(bot):
    from orbit.local_ai import preview
    for text, name in [("Track physics notes", "physics notes"), ("log practice piano", "practice piano")]:
        assert "add " + name in preview(bot, text, {"action": "add", "title": text})
        bot.ask("yes")
    assert [r["title"] for r in bot.db.rows("task")] == ["physics notes", "practice piano"]


def test_move_reminder_not_due(bot):
    bot.planner = Planner(bot.db)
    bot.ask("Kal shaam 7 baje mujhe DBMS revise karne ki yaad dilana.")
    assert "8 PM" in bot.ask("Move it to 8 PM")
    assert not bot.db.get(bot.focus)["due"]
    assert "20:00" in bot.db.rows("alert")[0]["at"]


def test_local_ai_proposals(monkeypatch, bot):
    bot.db.settings(ollama=True)
    monkeypatch.setattr("orbit.local_ai.propose", lambda text: {"action": "add", "title": "notes"})
    assert "suggests" in bot.ask("Could you track notes?")
    assert not bot.db.rows("task")
    bot.ask("yes")
    assert bot.db.rows("task")[0]["title"] == "notes"
    for proposal in [{"action": "shell", "title": "notes"}, {"action": "complete", "title": "all"},
                     {"action": "add", "title": "injected"}, {"action": "add", "title": "notes", "extra": True}]:
        monkeypatch.setattr("orbit.local_ai.propose", lambda text: proposal)
        bot.ask("Could you track all notes?")
        assert not bot.pending
    assert len(bot.db.rows("task")) == 1


def test_demo_does_not_call_ollama(monkeypatch, bot):
    bot.db.demo = True
    bot.db.settings(ollama=True)
    def forbidden(*args):
        raise AssertionError("Unexpected external request")
    monkeypatch.setattr("orbit.local_ai.propose", forbidden)
    assert "help" in bot.ask("Could you track notes?")


def test_direct_start_and_no_change_until_yes(bot):
    bot.planner = Planner(bot.db)
    bot.ask("Add review notes to project Winter School due Friday")
    assert "Winter School" == bot.db.get(bot.focus)["project"]
    assert "Thursday" in bot.ask("tomorrow at 7 PM")
    assert not bot.db.rows("session")
    bot.ask("no")
    assert not bot.db.rows("session")


def test_cancel_old_deadline_reminder(bot):
    bot.planner = Planner(bot.db)
    bot.ask("Add notes due Friday at 6 PM")
    bot.ask("Remind me 15 minutes before the deadline")
    assert bot.db.rows("alert")
    bot.ask("Move deadline it to Friday at 7 PM")
    assert not bot.db.rows("alert")
    bot.ask("Undo")
    assert bot.db.rows("alert")


def test_repeated_reminder_disambiguation(bot):
    bot.planner = Planner(bot.db)
    bot.ask("Add notes")
    bot.ask("Remind me about it tomorrow at 10 AM")
    bot.ask("Remind me about it tomorrow at 11 AM")
    assert "Which reminder" in bot.ask("Snooze it for 20 minutes")
    assert "9:20 AM" in bot.ask("1")
