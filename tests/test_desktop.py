import os
import time
import threading
from unittest.mock import Mock

os.environ["QT_QPA_PLATFORM"] = "offscreen"
import pytest
from PySide6.QtCore import Qt, QPoint
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from orbit.desktop import Desktop
from orbit.voice import Speech, FILES


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def until(predicate):
    for _ in range(240):
        QApplication.processEvents()
        if predicate():
            return
        # Let Python audio and storage workers run between Qt events, even
        # when this file runs alone and NumPy is imported for the first time.
        time.sleep(0.02)
    assert predicate()


def test_week_and_record_buttons(app, tmp_path):
    from PySide6.QtWidgets import QPushButton
    from orbit.widgets import ListCard
    d = Desktop(app, tmp_path, testing=True)
    try:
        until(lambda: d.ready and not d.busy)
        p = d.panel
        d.ask("show my week")
        until(lambda: len(p.log.findChildren(QPushButton, "weekDay")) == 7)
        p.log.findChildren(QPushButton, "weekDay")[1].click()
        until(lambda: "ORBIT agenda" in p.log.toPlainText())
        for name in ("one", "two", "three", "four"):
            d.ask("Add " + name)
        d.ask("list tasks")
        until(lambda: p.log.findChildren(ListCard))
        card = p.log.findChildren(ListCard)[0]
        card.next.click()
        until(lambda: "4–4" in card.heading.text())
        row = card.layout_box.itemAt(1).widget()
        done = next(b for b in row.findChildren(QPushButton) if b.text() == "Done")
        done.click()
        until(lambda: "checked off four" in p.log.toPlainText())
        done.click()
        until(lambda: "item has changed" in p.log.toPlainText())
        d.ask("Remind me to stretch every day at 8 AM")
        until(lambda: p.chips[0].text() == "Yes")
        p.chips[0].click()
        until(lambda: "Repeating reminder saved" in p.log.toPlainText())
        d.ask("list routines")
        until(lambda: len(p.log.findChildren(ListCard)) == 2)
        routine = p.log.findChildren(ListCard)[-1]
        next(b for b in routine.findChildren(QPushButton) if b.text() == "Pause").click()
        until(lambda: "Paused" in p.log.toPlainText())
        d.ask("plan my week")
        until(lambda: p.chips[3].text() == "Weekdays")
        p.chips[3].click()
        until(lambda: p.chips[3].text() == "All days")
        p.chips[0].click()
        until(lambda: "work blocks locally" in p.log.toPlainText())
    finally:
        d.shutdown()
        d.orb.hide()
        d.panel.hide()


def test_review_and_alternatives_through_ui(app, tmp_path):
    from datetime import datetime, timedelta
    from PySide6.QtWidgets import QPushButton
    from orbit.dates import zone
    from orbit.store import Store, task, record
    from orbit.widgets import ListCard, WorkBar
    db = Store(tmp_path / "orbit.sqlite3")
    now = datetime.now(zone(db))
    row = task("DBMS", estimate=60)
    db.save(row, record("session", title="DBMS", task=row["id"], calendar=None,
                        start=(now - timedelta(hours=2)).isoformat(), minutes=45))
    db.db.close()
    d = Desktop(app, tmp_path, testing=True)
    try:
        until(lambda: d.ready and not d.busy)
        p = d.panel
        p.chips[3].click()
        until(lambda: p.chips[0].text() == "Review work")
        p.chips[0].click()
        until(lambda: p.log.findChildren(ListCard))
        card = p.log.findChildren(ListCard)[0]
        next(b for b in card.findChildren(QPushButton) if b.text() == "Review").click()
        until(lambda: "How much of the 45 min" in p.log.toPlainText())
        p.chips[1].click()
        assert p.entry.text() == "I did "
        QTest.keyClicks(p.entry, "15 minutes")
        QTest.keyClick(p.entry, Qt.Key_Return)
        until(lambda: p.chips[2].text() == "Tomorrow")
        p.chips[2].click()
        until(lambda: "reserve 30 min locally" in p.log.toPlainText())
        p.chips[0].click()
        until(lambda: "Logged 15 min" in p.log.toPlainText())
        p.chips[0].click()
        until(lambda: p.log.findChildren(WorkBar))
        assert "15 min to plan" in p.log.toPlainText()
        assert p.action.text().endswith("15 min")
        d.ask("I have a movie tomorrow from 8 AM to 10 AM")
        until(lambda: p.chips[0].text() == "Find time")
        p.chips[0].click()
        # The 30-minute replacement occupies 8 to 8:30, leaving 8:30 free.
        until(lambda: p.chips[0].text() == "8:30 AM")
        p.chips[0].click()
        until(lambda: "Reserve Movie locally" in p.log.toPlainText())
        p.chips[1].click()
        until(lambda: "Cancelled." in p.log.toPlainText())
    finally:
        d.shutdown()
        d.orb.hide()
        d.panel.hide()


def test_shell(app, tmp_path, monkeypatch):
    d = Desktop(app, tmp_path, demo=True, testing=True)
    try:
        until(lambda: d.ready and not d.busy)
        assert d.orb.width() == d.orb.height() == 48
        assert d.tray.contextMenu().actions()[0].text() == "Open ORBIT"
        assert d.panel.isVisible()
        QTest.keyClick(d.panel.entry, Qt.Key_Escape)
        assert not d.panel.isVisible()
        QTest.mouseClick(d.orb, Qt.LeftButton)
        assert d.panel.isVisible()
        QTest.keyClicks(d.panel.entry, "Add demo test due Friday")
        QTest.keyClick(d.panel.entry, Qt.Key_Return)
        until(lambda: "Added demo test" in d.panel.log.toPlainText())
        d.listen()
        until(lambda: "optional speech model" in d.panel.log.toPlainText())
        monkeypatch.setattr(d.speech, "capture", lambda *args: "Add another task")
        d.listen()
        d.stop_listening()
        until(lambda: "another task" in d.panel.entry.text())
        assert "another task" not in d.panel.log.toPlainText()
        d.settings()
        assert not d.prefs.tabs.isTabEnabled(2)
        assert d.prefs.mode.currentIndex() == 0
        assert d.prefs.voice_style.currentText() == "Warm"
        preview = Mock()
        monkeypatch.setattr(d, "say_aloud", preview)
        d.prefs.voice_style.setCurrentText("Bright")
        d.prefs.preview.click()
        assert preview.call_args.args[2] == "Bright"
        d.prefs.fields["timezone"].setText("Europe/Paris")
        d.prefs.save()
        until(lambda: d.cfg["timezone"] == "Europe/Paris" and not d.prefs.isVisible())
        assert d.cfg["voice_style"] == "Bright"
        d.cfg["mode"] = "Follow Notion Calendar"
        d.panel.hide()
        d.orb.hide()
        QApplication.processEvents()
        monkeypatch.setattr("orbit.windows.calendar_rect", lambda hwnd: QPoint(20, 30))
        d.follow()
        assert d.orb.pos() == QPoint(20, 30)
        monkeypatch.setattr("orbit.windows.calendar_rect", lambda hwnd: None)
        d.orb.hide()
        d.follow()
        assert not d.orb.isVisible()
    finally:
        d.shutdown()
        d.orb.hide()
        d.panel.hide()


def test_download_and_cuda_fallback(tmp_path, monkeypatch):
    model = Speech(tmp_path)
    response = Mock(headers={"Content-Length": "4"})
    response.iter_content.return_value = [b"test"]
    from contextlib import nullcontext
    monkeypatch.setattr("requests.get", lambda *a, **kw: nullcontext(response))
    progress, devices = [], []
    model.download(progress.append)
    assert model.ready()
    def decode(audio, device, cancel):
        devices.append(device)
        if device == "cuda":
            raise OSError()
        return "Hello"
    monkeypatch.setattr(model, "_decode", decode)
    for _ in range(3):
        assert model.transcribe([], True, progress.append, threading.Event()) == "Hello"
    assert devices == ["cuda", "cpu", "cpu", "cpu"]


def test_command_recall_day_cards_and_timer(app, tmp_path):
    d = Desktop(app, tmp_path, testing=True)
    try:
        until(lambda: d.ready and not d.busy)
        p = d.panel
        d.ask("Tomorrow I have a movie at 1 PM for three hours")
        until(lambda: p.chips[0].text() == "Yes")
        p.say("ORBIT", "Reminder · another task", notice=True)
        assert p.chips[0].text() == "Yes"
        p.chips[0].click()
        until(lambda: "Reserved Movie" in p.log.toPlainText())
        p.chips[0].click()
        until(lambda: p.chips[1].text() == "Tomorrow")
        p.chips[1].click()
        until(lambda: "1 PM – 4 PM · Movie" in p.log.toPlainText())
        p.chips[2].click()
        until(lambda: "4 PM – 10 PM" in p.log.toPlainText())
        p.chips[4].click()
        assert p.chips[2].text() == "Focus"
        log = p.log.toPlainText()
        p.entry.setText("unfinished")
        for key in (Qt.Key_Up, Qt.Key_Up):
            QTest.keyClick(p.entry, key)
        assert p.entry.text() == "agenda tomorrow"
        for key in (Qt.Key_Down, Qt.Key_Down):
            QTest.keyClick(p.entry, key)
        assert p.entry.text() == "unfinished" and log == p.log.toPlainText()
        p.chips[2].click()
        until(lambda: p.track.isVisible() and p.clock_timer.isActive())
        p.pause.click()
        until(lambda: p.pause.text() == "Resume" and not p.clock_timer.isActive())
        p.pause.click()
        until(lambda: p.clock_timer.isActive())
        p.hide()
        assert not p.clock_timer.isActive()
    finally:
        d.shutdown()
        d.orb.hide()
        d.panel.hide()


def test_quick_start_and_isolated_chat_check(app, tmp_path, monkeypatch):
    calls = []
    def test_reply(endpoint, **data):
        calls.append((endpoint, data))
        return {"message": {"content": "Ready"}}
    monkeypatch.setattr("orbit.local_ai.local_request", test_reply)
    d = Desktop(app, tmp_path, testing=True)
    try:
        until(lambda: d.ready and not d.busy)
        p = d.panel
        p.entry.setText("Draft for editing")
        p.starters.layout().itemAtPosition(2, 0).widget().click()
        assert p.entry.text() == "Draft for editing" and p.starters.isHidden()
        p.entry.clear()
        p.starters.layout().itemAtPosition(2, 1).widget().click()
        assert p.entry.text() == "Remind me to "
        d.settings()
        d.prefs.tabs.setCurrentIndex(5)
        d.prefs.ai_check.click()
        until(lambda: d.prefs.ai_check.isEnabled())
        assert "answered locally" in d.prefs.ai_hint.text()
        assert calls == [("chat", {"messages": [{"role": "user", "content": "Reply with the word ready."}]})]
        assert not d.cfg["chat"]
        d.prefs.close()
    finally:
        d.shutdown()
        d.orb.hide()
        d.panel.hide()


def test_input_settings_no_real_device(app, tmp_path, monkeypatch):
    monkeypatch.setattr("orbit.settings.inputs", lambda: {"Headset · WASAPI": 3})
    def fake_run(job, previous):
        job.emit("level", .2)
        job.closed.set()
        job.emit("done", "Success!")
    monkeypatch.setattr("orbit.settings.MicCheck.run", fake_run)
    d = Desktop(app, tmp_path, demo=True, testing=True)
    try:
        until(lambda: d.ready and not d.busy)
        d.settings()
        p = d.prefs
        p.tabs.setCurrentIndex(5)
        assert not p.ai_check.isEnabled()
        p.mic_choice.setCurrentIndex(1)
        p.follow.setCurrentIndex(p.follow.findData(20))
        p.pause_length.setCurrentIndex(p.pause_length.findData(38))
        p.test_button.click()
        until(lambda: p.check_message.text() == "Success!")
        assert not p.mic_job
        p.save()
        until(lambda: d.cfg["pause_frames"] == 38)
        assert d.speech.microphone == "Headset · WASAPI" and d.cfg["follow_seconds"] == 20
    finally:
        d.shutdown()
        d.panel.hide()
        d.orb.hide()


def test_delayed_chat_does_not_block_planner_or_leak_stale_replies(app, tmp_path, monkeypatch):
    started = threading.Event()
    unblock = threading.Event()
    seen = []

    def slow_model(endpoint, **body):
        seen.append(body["messages"])
        if len(seen) == 1:
            started.set()
            unblock.wait(8)
            return {"message": {"content": "Discard this response"}}
        return {"message": {"content": "Fresh reply"}}

    monkeypatch.setattr("orbit.local_ai.local_request", slow_model)
    d = Desktop(app, tmp_path, testing=True)
    try:
        until(lambda: d.ready and not d.busy)
        d.submit("options", {"chat": True})
        until(lambda: d.cfg["chat"])
        d.ask("Talk to me about space")
        until(lambda: started.is_set() and d.thinking)
        assert d.panel.end.text() == "Cancel"
        d.submit("tick")
        d.ask("Add review notes")
        until(lambda: "Added review notes" in d.panel.log.toPlainText() and not d.busy)
        assert not d.thinking and not unblock.is_set()
        d.ask("What is a comet?")
        until(lambda: d.thinking)
        unblock.set()
        until(lambda: "Fresh reply" in d.panel.log.toPlainText() and not d.thinking)
        assert "Discard this response" not in d.panel.log.toPlainText()
        assert len(seen) == 2 and "space" not in str(seen[-1])
        d.ask("And a meteor?")
        until(lambda: len(seen) == 3 and not d.thinking)
        assert "Fresh reply" in str(seen[-1])
    finally:
        unblock.set()
        d.shutdown()
        d.panel.hide()
        d.orb.hide()


def test_spoken_correction_interrupts_slow_chat(app, tmp_path, monkeypatch):
    from orbit.live import Listener
    unblock = threading.Event()

    def slow_model(endpoint, **body):
        unblock.wait(8)
        return {"message": {"content": "Stale spoken reply"}}

    monkeypatch.setattr("orbit.local_ai.local_request", slow_model)
    d = Desktop(app, tmp_path, testing=True)
    try:
        until(lambda: d.ready and not d.busy)
        d.submit("options", {"chat": True})
        until(lambda: d.cfg["chat"])
        listener = d.live.listener = Listener(None, None)
        d.live.receive(listener, "wake", None)
        listener.busy.set()
        d.live.receive(listener, "turn", "Describe the solar system")
        until(lambda: d.thinking and listener.generating.is_set() and not listener.busy.is_set())
        d.live.receive(listener, "interrupt", None)
        until(lambda: not d.thinking and not listener.generating.is_set())
        listener.busy.set()
        d.live.receive(listener, "turn", "Remind me in ten minutes to stretch")
        until(lambda: "remind you about stretch" in d.panel.log.toPlainText())
        unblock.set()
        until(lambda: d.worker.running is None)
        assert "Stale spoken reply" not in d.panel.log.toPlainText()
        assert not listener.busy.is_set() and d.live.active
    finally:
        unblock.set()
        d.shutdown()
        d.orb.hide()
        d.panel.hide()


def test_cancelled_local_suggestion_cannot_be_approved(app, tmp_path, monkeypatch):
    unblock = threading.Event()
    def delayed(text):
        unblock.wait(6)
        return {"action": "add", "title": "stale"}
    monkeypatch.setattr("orbit.local_ai.propose", delayed)
    d = Desktop(app, tmp_path, testing=True)
    try:
        until(lambda: d.ready and not d.busy)
        d.submit("options", {"ollama": True})
        until(lambda: d.cfg["ollama"])
        d.ask("Track stale")
        until(lambda: d.thinking)
        d.panel.end.click()
        until(lambda: not d.thinking)
        unblock.set()
        until(lambda: d.worker.running is None)
        d.ask("yes")
        until(lambda: "What would you like me to confirm?" in d.panel.log.toPlainText())
        assert "suggests" not in d.panel.log.toPlainText()
    finally:
        unblock.set()
        d.shutdown()
        d.orb.hide()
        d.panel.hide()


def test_handsfree_control_replies_and_lock(app, tmp_path, monkeypatch):
    from orbit.live import Listener
    d = Desktop(app, tmp_path, testing=True)
    try:
        until(lambda: d.ready and not d.busy)
        assert not d.cfg["handsfree"] and not d.live.listener
        monkeypatch.setattr(d.live, "ready", lambda: True)
        d.panel.live.click()
        assert d.prefs.tabs.currentWidget() == d.prefs.live_tab
        d.prefs.fields["handsfree"].setChecked(True)
        d.prefs.save()
        until(lambda: d.cfg["handsfree"] and not d.prefs.isVisible())
        # Testing mode never opens a real microphone.
        listener = d.live.listener = Listener(None, None)
        d.live.receive(listener, "armed", None)
        assert not d.orb.timer.isActive()
        assert d.panel.talk.isVisible()
        d.panel.talk.click()
        assert listener.open_chat.is_set()
        listener.open_chat.clear()
        d.live.receive(listener, "level", -1)
        assert "Mic silent" in d.panel.status.text()
        d.live.receive(listener, "level", .04)
        assert "Hey Orbit" in d.panel.status.text()
        d.panel.hide()
        d.live.receive(listener, "wake", None)
        assert d.live.active and d.panel.isVisible() and d.orb.timer.isActive()
        d.live.receive(listener, "turn", "Tomorrow I have a movie at one p.m.")
        until(lambda: "How long will it last" in d.panel.log.toPlainText())
        d.speaking = True
        d.neural.cancelled.clear()
        d.live.receive(listener, "interrupt", None)
        assert d.neural.cancelled.is_set() and not d.speaking
        d.live.receive(listener, "turn", "Three hours")
        until(lambda: d.panel.chips[0].text() == "Yes")
        d.live.receive(listener, "turn", "Go to sleep")
        assert listener.stop.is_set() and d.live.listener is None
        assert d.panel.chips[0].text() == "Today"
        d.live.receive(listener, "turn", "yes")
        d.ask("yes")
        until(lambda: "What would you like me to confirm?" in d.panel.log.toPlainText())
        assert "Reserved Movie" not in d.panel.log.toPlainText()
        current = d.live.listener = Listener(None, None)
        d.session_locked(True)
        assert current.stop.is_set() and not d.live.listener
        d.session_locked(False)
        d.wake_action.trigger()
        until(lambda: not d.cfg["handsfree"])
        assert not d.orb.timer.isActive()
    finally:
        d.shutdown()
        d.panel.hide()
        d.orb.hide()


def test_mic_repeated_capture_cancel_and_recovery(app, tmp_path, monkeypatch):
    desktop = Desktop(app, tmp_path, demo=True, testing=True)
    gate = threading.Event()
    try:
        until(lambda: desktop.ready and not desktop.busy)
        mic, entry = desktop.panel.mic, desktop.panel.entry
        results = iter(["First command", "Late result", "Next command", "", TimeoutError(), "Recovered"])

        def capture(stop, cuda, progress, cancel):
            progress("Listening… release to review")
            assert stop.wait(3)
            progress("Transcribing on this PC…")
            result = next(results)
            if isinstance(result, Exception):
                raise result
            if result == "Late result":
                gate.wait(2)
            return result
        monkeypatch.setattr(desktop.speech, "capture", capture)

        def dictate():
            QTest.mousePress(mic, Qt.LeftButton)
            until(lambda: mic.text() == "●")
            QTest.mouseRelease(mic, Qt.LeftButton)
            assert mic.text() == "Cancel" and desktop.orb.phase is None

        dictate()
        until(lambda: entry.text() == "First command")
        entry.clear()
        dictate()
        old = desktop.recording
        QTest.mouseClick(mic, Qt.LeftButton)
        assert mic.text() == "Mic" and not desktop.transcribing
        gate.set()
        dictate()
        desktop.voice_update(old, "transcript", "Stale result")
        until(lambda: entry.text() == "Next command")
        entry.clear()
        for _ in range(2):
            dictate()
            until(lambda: mic.text() == "Mic")
            assert not entry.text()
        dictate()
        until(lambda: entry.text() == "Recovered")
        assert not desktop.voice_timer.isActive()
        assert "Recovered" not in desktop.panel.log.toPlainText()
    finally:
        gate.set()
        desktop.shutdown()
        desktop.panel.hide()
        desktop.orb.hide()


def test_watchdog_frees_control_and_ignores_late_response(app, tmp_path, monkeypatch):
    d = Desktop(app, tmp_path, demo=True, testing=True)
    def hang(stop, cuda, progress, cancel):
        cancel.wait(2)
        return "stale"
    try:
        until(lambda: d.ready and not d.busy)
        monkeypatch.setattr(d.speech, "capture", hang)
        d.listen()
        d.stop_listening()
        d.voice_timer.start(70)
        until(lambda: d.panel.mic.text() == "Mic")
        assert "Voice timed out" in d.panel.log.toPlainText()
        monkeypatch.setattr(d.speech, "capture", lambda *args: "Fresh")
        d.listen()
        d.stop_listening()
        until(lambda: d.panel.entry.text() == "Fresh")
    finally:
        d.shutdown()
        d.panel.hide()
        d.orb.hide()


def test_neural_voices_and_windows_fallback(app, tmp_path, monkeypatch):
    d = Desktop(app, tmp_path, testing=True)
    try:
        until(lambda: d.ready and not d.busy)
        monkeypatch.setattr(d.neural, "ready", lambda: True)
        d.receive("settings", dict(d.cfg, voice_name="female"))
        assert d.cfg["voice_name"] == "af_heart"
        d.settings()
        assert d.prefs.voice_name.currentData() == "af_heart"
        d.prefs.voice_name.setCurrentIndex(d.prefs.voice_name.findData("af_bella"))
        d.prefs.save()
        until(lambda: d.cfg["voice_name"] == "af_bella")
        backup = Mock(return_value=bytes(16000))
        monkeypatch.setattr("orbit.desktop.speak", backup)
        monkeypatch.setattr(d.neural, "play", Mock(side_effect=RuntimeError()))
        play_audio = Mock()
        monkeypatch.setattr(d.neural, "play_audio", play_audio)
        d.say_aloud("Your task is ready.", "af_bella", "Warm")
        until(lambda: play_audio.called)
        backup.assert_called_once_with("Your task is ready.", "female", "Warm", memory=True)
    finally:
        d.shutdown()
        d.panel.hide()
        d.orb.hide()
