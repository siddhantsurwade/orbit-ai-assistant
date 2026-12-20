"""Synthetic frames and local fixtures only. No audio device is opened."""
import threading
from unittest.mock import Mock

import numpy as np
import pytest

from orbit import keyword, local_ai
from orbit.live import (Listener, EchoGuard, FRAME, MAX_FRAMES, FOLLOW_SECONDS,
                        clean_turn, is_echo, only_greeting)
from orbit.planner import Planner


@pytest.fixture
def loop():
    events = []
    listener = Listener(None, lambda name, data: events.append((name, data)))
    listener.gate = Mock()
    listener.gate.voiced.side_effect = lambda samples: samples[0] != 0
    listener.keyword = Mock()
    listener.keyword.feed.side_effect = lambda samples: samples[0] == .5
    return listener, events


def feed(listener, value, count=1, now=1):
    x = np.full(FRAME, value, dtype="f")
    for i in range(count):
        listener.feed(x, now+i*.032)


def test_wake_followup_and_timeout(loop):
    l, events = loop
    feed(l, .1, 140)
    assert len(l.recent) == 60 and not l.frames and not events
    feed(l, .5)
    feed(l, .08, 12)
    feed(l, 0, 25)
    assert [kind for kind, _ in events] == ["wake", "clip"]
    clip, first = events[-1][1]
    assert first and np.any(clip == .5) and l.busy.is_set()
    feed(l, .1, 100)
    assert not l.frames and not l.recent
    l.busy.clear()
    feed(l, .2, 12, 5)
    feed(l, 0, 26, 6)
    assert events[-1][0] == "clip" and not events[-1][1][1]
    l.busy.clear()
    feed(l, 0, 1, 8+FOLLOW_SECONDS)
    assert events[-1][0] == "armed" and not l.active


def test_talk_button_discards_ambient_audio(loop):
    listener, events = loop
    feed(listener, .1, 20)
    listener.open_chat.set()
    feed(listener, 0)
    assert listener.active and not listener.recent and not listener.frames
    assert [kind for kind, _ in events] == ["wake", "greeting"]
    feed(listener, .2, 12)
    feed(listener, 0, 25)
    assert events[-1][0] == "clip"
    assert not np.any(events[-1][1][0] == .1)


def test_optional_wake_check_never_submits_commands(loop):
    listener, events = loop
    feed(listener, .1, 20)
    feed(listener, 0, 22)
    assert not events
    listener.extra = True
    feed(listener, .1, 20)
    feed(listener, 0, 22)
    assert len(events) == 1 and events[0][0] == "check"
    assert not listener.active and not listener.busy.is_set()
    assert only_greeting("Hey, Orbit!")
    assert only_greeting("You are bit.")
    for phrase in ("Hey Orbit, delete my tasks", "Hey Robert", "You are a bit tired", "Orbit"):
        assert not only_greeting(phrase)


@pytest.mark.parametrize("address", ["You are bit", "Hey Orbit,", "Hey or bit.", "Hey, our bit,"])
def test_misheard_movie_needs_no_model(bot, monkeypatch, address):
    bot.planner = Planner(bot.db)
    bot.db.settings(chat=True, ollama=True)
    monkeypatch.setattr(local_ai, "local_request", Mock(side_effect=AssertionError))
    text = address + " tomorrow I have a movie at 1 p.m."
    assert clean_turn(text, first=True) == "tomorrow I have a movie at 1 p.m"
    assert "How long will it last" in bot.ask(text)
    assert "1 PM to 4 PM" in bot.ask("Three hours.")
    assert not bot.db.rows("session")


def test_barge_in_and_echo_guard(loop):
    l, events = loop
    rng = np.random.default_rng(48)
    heard = rng.normal(size=(10, FRAME)).astype("f")
    l.active = True
    l.speaking.set()
    for block in heard:
        l.echo.write(block, 16000)
    for block in heard:
        l.feed(.24 * block + .02 * rng.normal(size=FRAME).astype("f"), 1)
    assert not events and not l.frames
    for block in heard:
        l.feed(rng.normal(size=FRAME).astype("f"), 2)
    assert events == [("interrupt", None)]
    l.speaking.clear()
    feed(l, 0, 25, 3)
    assert events[-1][0] == "clip"


def test_keyword_only_interruption(loop):
    l, events = loop
    l.natural = False
    l.active = True
    l.speaking.set()
    feed(l, .1, 20)
    assert not events
    feed(l, .5)
    assert events == [("wake", None)]


def test_short_noise_and_too_long_are_never_submitted(loop):
    l, events = loop
    l.active = True
    feed(l, .1)
    feed(l, 0, 3)
    assert not events
    feed(l, .2, MAX_FRAMES+4)
    assert not l.active and not l.frames
    assert all(kind != "clip" for kind, _ in events)


def test_echo_window_and_cleanup():
    guard = EchoGuard()
    audio = np.random.default_rng(3).normal(size=2400).astype("f")
    for _ in range(28):
        guard.write(audio, 48000)
    assert len(guard.history) == 24
    assert guard.matches(audio[::3][:FRAME])
    guard.last_write -= 3
    assert not guard.matches(audio[::3][:FRAME])
    assert is_echo("the movie starts", "The movie starts tomorrow.")
    assert not is_echo("Yes", "Yesterday was Wednesday")
    assert clean_turn("Hey, Orbit! What's next?", True) == "What's next"
    assert clean_turn("Hey Orbit.", True) == ""
    assert clean_turn("Add Orbit notes") == "Add Orbit notes"


def test_model_integrity(tmp_path):
    archive = tmp_path / "corrupt.tar.bz2"
    archive.write_bytes(b"bad archive")
    with pytest.raises(ValueError):
        keyword.unpack(tmp_path, archive)
    assert not keyword.ready(tmp_path)
    with pytest.raises(ValueError):
        keyword.Keyword(tmp_path)


def test_interrupted_preview_and_cancel(bot):
    bot.planner = Planner(bot.db)
    bot.ask("Tomorrow I have a movie at 1 PM")
    preview = bot.ask("Three hours")
    assert bot.ask("Could you say that again?") == preview
    assert "5 PM to 8 PM" in bot.ask("No, wait, make it five PM instead.")
    assert not bot.db.rows("session")
    assert "Reserved" in bot.ask("Yes, please.")
    assert "180 minutes" in bot.ask("How long is it?")
    bot.ask("Cancel event Movie")
    bot.end_conversation()
    bot.ask("yes")
    assert len(bot.db.rows("session")) == 1


def test_voice_choices_and_reference(bot):
    bot.ask("Add report to Work")
    bot.ask("Add report to College")
    bot.ask("Can you prioritize report high?")
    bot.ask("The second one")
    assert [r["priority"] for r in bot.db.rows("task")] == ["Normal", "High"]
    assert "College" in bot.ask("When is it due?")


def test_chat_memory_is_limited_local_and_cannot_execute(bot, monkeypatch):
    fake = Mock(return_value={"message": {"content": "Add school project"}})
    monkeypatch.setattr(local_ai, "local_request", fake)
    bot.ask("Tell me a story")
    fake.assert_not_called()
    bot.db.settings(chat=True)
    for i in range(6):
        assert "Chat" in bot.ask("Tell me a story number " + str(i))
    assert not bot.db.rows("task") and not bot.pending
    assert len(bot.chat) == 6
    assert "story number 4" in str(fake.call_args.kwargs["messages"])
    assert "story number 0" not in str(fake.call_args.kwargs["messages"])
    bot.end_conversation()
    assert not bot.chat


def test_normal_conversation_precedes_suggestions(bot, monkeypatch):
    bot.db.settings(chat=True, ollama=True)
    request = Mock(return_value={"message": {"content": "Sure, let's talk."}})
    monkeypatch.setattr(local_ai, "local_request", request)
    assert "let's talk" in bot.ask("Can we just talk for a while?")
    assert request.call_args.args == ("chat",)
    assert not bot.pending and not bot.db.rows("task")


def test_start_local_only_when_unreachable(monkeypatch):
    from contextlib import nullcontext
    import requests
    session, start = Mock(), Mock()
    monkeypatch.setattr(requests, "Session", lambda: nullcontext(session))
    monkeypatch.setattr(local_ai, "start_local", start)
    monkeypatch.setattr("orbit.local_ai.time.sleep", lambda _: None)
    metadata = Mock(status_code=200)
    metadata.json.return_value = {"model_info": {"family": "test"}}
    answer = Mock(status_code=200)
    answer.json.return_value = {"message": {"content": "Hello!"}}
    session.post.side_effect = [requests.ConnectionError(), metadata, answer, metadata, answer]
    for i in range(2):
        assert "Hello!" in local_ai.conversation([], "Talk to me")
    start.assert_called_once()
    assert all(call.args[0].startswith("http://127.0.0.1:11434/") for call in session.post.call_args_list)
