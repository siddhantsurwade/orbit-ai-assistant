"""Tray lifetime, foreground tracking and thread handoff."""
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import win32gui
from PySide6.QtCore import Qt, QThread, QObject, QTimer, Signal, QPoint
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from . import windows
from .runtime import Worker, DEFAULTS
from .settings import Preferences
from .voice import Speech
from .narration import speak
from .neural import NeuralVoice, PACK, VOICES, install
from .handsfree import HandsFree
from .widgets import Orb, Panel, STYLE, icon


def clamp(widget, point, screen=None):
    screen = screen or QApplication.screenAt(point) or QApplication.primaryScreen()
    r = screen.availableGeometry()
    return QPoint(max(r.left(), min(point.x(), r.right() - widget.width() + 1)),
                  max(r.top(), min(point.y(), r.bottom() - widget.height() + 1)))


class Desktop(QObject):
    work = Signal(str, object)
    audio = Signal(str, object)
    voice_event = Signal(object, str, str)

    def __init__(self, app, folder, demo=False, tray_only=False, testing=False):
        super().__init__()
        self.app, self.testing, self.tray_only = app, testing, tray_only
        self.cfg = dict(DEFAULTS, demo=demo, notion=None, google=None, position=None)
        app.setQuitOnLastWindowClosed(False)
        app.setStyleSheet(STYLE)
        app.setWindowIcon(icon())
        self.prefs = self.recording = None
        self.busy = set()
        self.downloading = self.ready = self.transcribing = False
        self.sync_text = "Local only"
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="Download")
        self.narration = ThreadPoolExecutor(max_workers=1, thread_name_prefix="Narration")
        self.dictation = ThreadPoolExecutor(max_workers=1, thread_name_prefix="Dictation")
        self.voice_event.connect(self.voice_update)
        self.cancel_request = None
        self.voice_timer = QTimer(self, singleShot=True)
        self.voice_timer.timeout.connect(self.voice_timeout)
        self.audio.connect(self.receive)
        self.speech = Speech(folder)
        self.neural = NeuralVoice(Path(folder) / PACK)
        self.installing_voice = False
        self.playback_id = 0
        self.speaking = False
        self.thinking = False
        self.live = HandsFree(self, folder)
        self.orb = Orb()
        self.panel = Panel(self)
        self.timer_due = QTimer(self, singleShot=True)
        self.timer_due.timeout.connect(lambda: self.submit("tick"))
        self.orb.clicked.connect(self.toggle)
        self.orb.dragged.connect(self.pin)
        self.hot = windows.Shortcut(self.toggle, self.listen, self.stop_listening)
        if not testing:
            self.hot.watch_lock(int(self.orb.winId()), self.session_locked)
        self.tray = QSystemTrayIcon(icon(), self)
        self.tray.setToolTip("ORBIT  ·  Personal planner")
        self.menu = QMenu()
        self.wake_action = None
        self.orb.menu.connect(self.menu.popup)
        for title, fn in [("Open ORBIT", self.show), ("Today’s briefing", self.brief),
                          ("Sync now", lambda: self.submit("sync")), ("Pin here", self.pin),
                          ("Settings", self.settings), ("Quit ORBIT", app.quit)]:
            if title == "Settings":
                self.wake_action = self.menu.addAction("Set up Hey Orbit…", self.live.toggle)
            self.menu.addAction(title, fn)
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(self.activate)
        self.tray.messageClicked.connect(self.show)
        if not testing:
            self.tray.show()
        self.timers = []
        self.thread = QThread()
        self.worker = Worker(folder, demo)
        self.worker.moveToThread(self.thread)
        self.work.connect(self.worker.run)
        self.worker.output.connect(self.receive)
        self.thread.finished.connect(self.worker.deleteLater)
        self.thread.start()
        self.submit("start")
        for ms, fn in [(400, self.follow), (15000, lambda: self.submit("tick")),
                       (300000, lambda: self.submit("poll")),
                       (60000, lambda: self.dictation.submit(self.speech.release_idle)),
                       (60000, lambda: self.narration.submit(self.neural.release_idle))]:
            timer = QTimer(interval=ms)
            timer.timeout.connect(fn)
            timer.start()
            self.timers.append(timer)
        app.aboutToQuit.connect(self.shutdown)

    def submit(self, job, value=None):
        if job in self.busy and job not in ("command", "position", "turn", "end_chat", "options"):
            return
        self.busy.add(job)
        self.work.emit(job, value)

    def session_locked(self, locked):
        self.live.locked = locked
        if locked:
            self.submit("end_chat")
            if self.prefs:
                self.prefs.stop_mic_test()
            self.interrupt_voice()
            self.reset_voice()
        self.live.sync()

    def receive(self, topic, data):
        p = self.panel
        prefs = self.prefs if self.prefs and self.prefs.isVisible() else None
        if topic == "finished":
            self.busy.discard(data)
        elif topic == "settings":
            first = not self.ready
            self.cfg, self.ready = data, True
            self.speech.microphone = data["microphone"]
            if data["voice_name"] == "female" and not data["demo"] and self.neural.ready():
                self.cfg["voice_name"] = "af_heart"
            if first:
                self.place()
                if not self.testing and not self.hot.register(data["shortcut"]):
                    p.say("ORBIT", "Shortcut unavailable. Choose another in Settings.")
                p.say("ORBIT", "What’s on your mind? Tell me about a plan or ask what’s next.")
                p.starters.show()
                if not self.tray_only:
                    self.show()
            if prefs:
                prefs.notion_disconnect.setEnabled(bool(data["notion"]))
                prefs.google_disconnect.setEnabled(bool(data["google"]))
            self.follow()
            self.live.sync()
        elif topic == "timer_view":
            import time
            self.timer_due.stop()
            if data and data["end"]:
                self.timer_due.setTimerType(Qt.PreciseTimer)
                self.timer_due.start(max(1, int((data["end"] - time.time()) * 1000) + 20))
            p.show_timer(data)
        elif topic == "overview":
            action, due, status = data
            p.action.setText(action)
            p.action.setToolTip(action)
            detail = "\n".join(due) or "No upcoming deadlines"
            p.deadlines.setText(detail)
            p.deadlines.setToolTip(detail)
            self.sync_text = status
            self.live.refresh()
            p.status.setToolTip(status)
        elif topic in ("model_started", "model_done"):
            self.thinking = topic == "model_started"
            if data is not None and data is self.live.listener:
                if self.thinking:
                    data.generating.set()
                    # Only release capture after the transcript has been submitted.
                    # The next phrase may replace a slow local chat request.
                    if data.natural:
                        self.live.answered(data)
                else:
                    data.generating.clear()
                    if not data.natural:
                        self.live.answered(data)
            self.live.refresh()
        elif topic == "turn_reply":
            current, text = data
            if current is self.live.listener:
                p.say("ORBIT", text)
                if self.cfg["spoken"] and not self.testing:
                    self.say_aloud(text, self.cfg["voice_name"], self.cfg["voice_style"])
                self.live.answered(current)
        elif topic == "speech_done":
            if data == self.playback_id:
                self.speaking = False
                self.live.quiet()
        elif topic in ("notice", "reply", "error"):
            p.say("ORBIT", data, notice=topic == "notice")
            if prefs and topic != "notice":
                prefs.info.setText(data)
            if topic == "notice" and not self.testing:
                self.tray.showMessage("ORBIT", data, self.tray.icon(), 12000)
            if topic == "reply" and self.cfg["spoken"] and not self.testing and not self.live.locked:
                self.say_aloud(data, self.cfg["voice_name"], self.cfg["voice_style"])
            if topic == "error" and not self.ready:
                self.show()
        elif topic == "saved":
            if prefs:
                prefs.accept()
        elif topic in ("wake_ready", "wake_download"):
            if topic == "wake_ready":
                self.live.installing = False
            if prefs:
                prefs.wake_status.setText(data)
                prefs.wake_button.setEnabled(not self.live.installing)
                prefs.wake_available()
        elif topic == "notion_ok" and prefs:
            prefs.info.setText("Read access and six fields verified. " +
                               ("Orbit ID found." if data["marker"] else "Optional Orbit ID not found."))
            prefs.notion_enable.setEnabled(True)
        elif topic == "calendars" and prefs:
            prefs.fill(data)
        elif topic == "progress" and prefs:
            prefs.progress.setText(data)
        elif topic == "pack_progress" and prefs:
            prefs.pack_status.setText(data)
        elif topic == "pack_done":
            self.installing_voice = False
            if prefs:
                prefs.pack_status.setText(data)
                prefs.pack_button.setEnabled(True)
                if self.neural.ready():
                    prefs.populate_voices("af_heart")
                    prefs.pack_button.setText("Verify voice pack")
        elif topic == "narration_status":
            if prefs:
                prefs.info.setText(data)
            elif not self.recording:
                p.status.setText(data)
        elif topic == "downloaded":
            self.downloading = False
            if prefs:
                prefs.download.setEnabled(not self.speech.ready())
                prefs.progress.setText(data)
                prefs.wake_available()

    def voice_update(self, request, topic, data):
        # Never let a delayed completion from a cancelled take overwrite a newer one.
        if request is not self.recording:
            return
        if topic == "status":
            if data.startswith("Listening"):
                if self.transcribing:
                    return
                self.orb.listening(True)
                self.panel.light.setFixedWidth(21)
                self.panel.mic.setText("●")
            else:
                self.stop_listening()
            self.panel.status.setText(data)
            return
        self.reset_voice()
        p = self.panel
        if topic == "transcript" and data:
            p.entry.setText((p.entry.text().strip() + " " + data).strip())
            p.entry.setFocus()
            p.status.setText("Review the transcript · Enter to send")
        else:
            p.say("ORBIT", data or "No speech detected. Hold the mic and try again.")

    def reset_voice(self):
        self.voice_timer.stop()
        if self.recording:
            self.cancel_request.set()
            self.recording.set()
        self.recording = self.cancel_request = None
        self.transcribing = False
        self.orb.listening(False)
        self.panel.mic.setText("Mic")
        self.panel.mic.setToolTip("Hold to speak")
        self.panel.mic.setAccessibleName("Hold to speak")
        self.panel.status.setText(self.sync_text)
        self.live.sync()

    def voice_timeout(self):
        if self.recording:
            self.reset_voice()
            self.panel.say("ORBIT", "Voice timed out. Hold Mic to try again or type your command.")

    def say_aloud(self, text, name, style):
        self.interrupt_voice()
        self.speaking = True
        # Keep voice prompts short and avoid reading an approval back into the mic.
        text = getattr(text, "spoken", text).removeprefix("Chat · ").replace("\nReply yes or no.", "")
        self.live.spoken(text)
        self.live.refresh()
        self.narration.submit(self.read, text, name, style, self.playback_id, self.live.listener)

    def interrupt_voice(self):
        self.playback_id += 1
        self.neural.cancelled.set()
        self.speaking = False
        self.live.quiet()

    def read(self, text, name, style, playback_id, listener=None):
        try:
            self._play(text, name, style, playback_id, listener)
        finally:
            self.audio.emit("speech_done", playback_id)

    def _play(self, text, name, style, playback_id, listener):
        if playback_id != self.playback_id:
            return
        self.neural.cancelled.clear()
        reference = listener.echo.write if listener else None
        if name in VOICES:
            try:
                if playback_id == self.playback_id:
                    self.neural.play(text, name, style, reference)
                return
            except Exception:
                if playback_id != self.playback_id:
                    return
                name = "female"
                self.audio.emit("narration_status", "Using the Windows voice. Verify the Kokoro pack in Voice settings.")
        try:
            if playback_id == self.playback_id:
                import numpy as np
                pcm = speak(text, name, style, memory=True)
                if playback_id == self.playback_id:
                    samples = np.frombuffer(pcm, dtype="<i2").astype("f") / 32768
                    self.neural.play_audio([samples], 16000, reference)
        except Exception:
            self.audio.emit("error", "Offline Windows voice unavailable. Check Speech settings.")

    def download_voice(self):
        if self.installing_voice or self.cfg["demo"]:
            return
        self.installing_voice = True
        self.prefs.pack_button.setEnabled(False)
        self.prefs.pack_status.setText("Checking Kokoro files…")
        def fetch():
            try:
                install(self.neural.folder, lambda data: self.audio.emit("pack_progress", data))
                self.audio.emit("pack_done", "Ready · Preview and save your voice")
            except Exception:
                self.audio.emit("pack_done", "Install interrupted · Retry to verify files")
        self.pool.submit(fetch)

    def download(self):
        if self.downloading or self.cfg["demo"]:
            return
        self.downloading = True
        self.prefs.download.setEnabled(False)
        def fetch():
            try:
                self.speech.download(lambda s: self.audio.emit("progress", s))
                self.audio.emit("downloaded", "Multilingual Base ready · hold the mic to speak")
            except Exception:
                self.audio.emit("downloaded", "Download interrupted. Check network and retry.")
        self.pool.submit(fetch)

    def listen(self):
        if self.live.locked:
            return
        if self.prefs:
            self.prefs.stop_mic_test()
        if self.transcribing:
            self.reset_voice()
            self.panel.status.setText("Cancelled · Hold Mic to speak again")
            return
        if self.recording:
            return
        if self.thinking:
            self.submit("cancel_model")
        self.live.pause(keep_context=True)
        previous = self.live.previous
        self.interrupt_voice()
        if not self.panel.isVisible():
            self.show()
        stop = self.recording = threading.Event()
        cancel = self.cancel_request = threading.Event()
        cuda = self.cfg["cuda"]
        self.panel.status.setText("Opening microphone…")
        self.voice_timer.start(35000)

        def emit(topic, data):
            if not cancel.is_set():
                self.voice_event.emit(stop, topic, data)

        def capture():
            try:
                if previous and not previous.wait(3):
                    raise OSError("Microphone is still closing.")
                result = self.speech.capture(stop, cuda, lambda s: emit("status", s), cancel)
                emit("transcript", result)
            except TimeoutError:
                emit("error", "Transcription timed out. Hold Mic to retry.")
            except Exception:
                msg = ("Download the optional speech model in Settings → Voice." if not self.speech.ready()
                       else "Voice input interrupted. Try Settings → Input → Test mic and wake phrase.")
                emit("error", msg)
        self.dictation.submit(capture)

    def stop_listening(self):
        if self.recording and not self.transcribing:
            self.transcribing = True
            self.recording.set()
            self.orb.listening(False)
            self.panel.light.setFixedWidth(9)
            self.panel.mic.setText("Cancel")
            self.panel.mic.setToolTip("Cancel transcription")
            self.panel.mic.setAccessibleName("Cancel transcription")
            self.panel.status.setText("Transcribing on this PC…")
            self.voice_timer.start(45000)

    def settings(self):
        if self.prefs and self.prefs.isVisible():
            self.prefs.raise_()
            self.prefs.activateWindow()
            return
        self.live.pause()
        self.prefs = Preferences(self)
        self.prefs.finished.connect(lambda _: self.live.sync())
        self.prefs.show()
        self.prefs.move(clamp(self.prefs, self.panel.pos()))
        self.prefs.activateWindow()

    def send_text(self):
        text = self.panel.entry.text().strip()
        if text:
            self.panel.entry.clear()
            self.panel.status.setText(self.sync_text)
            self.ask(text)

    def ask(self, text):
        self.interrupt_voice()
        self.panel.say("YOU", text)
        self.submit("command", text)

    def card_action(self, action):
        self.interrupt_voice()
        self.panel.starters.hide()
        self.panel.log.append("YOU", f"{action.operation} · {action.snapshot['title']}")
        self.submit("command", action)

    def collapse(self):
        self.live.end()
        self.panel.hide()

    def brief(self):
        self.show()
        self.ask("briefing")

    def place(self):
        r = self.app.primaryScreen().availableGeometry()
        pos = QPoint(*self.cfg["position"]) if self.cfg["position"] else r.bottomRight() - QPoint(76, 80)
        self.orb.move(clamp(self.orb, pos))
        self.orb.show()

    def pin(self):
        self.orb.move(clamp(self.orb, self.orb.pos()))
        self.cfg["mode"] = "Pin anywhere"
        self.submit("position", [self.orb.x(), self.orb.y()])
        self.submit("options", {"mode": self.cfg["mode"]})
        if self.panel.isVisible():
            self.show()

    def follow(self):
        if not self.ready or self.orb.origin is not None:
            return
        if self.cfg["mode"] == "Pin anywhere":
            if not self.orb.isVisible():
                self.orb.show()
            return
        if ((self.prefs and self.prefs.isVisible()) or self.menu.isVisible()
                or self.panel.isActiveWindow() or self.orb.isActiveWindow() or self.recording or self.live.active):
            return
        try:
            pos = windows.calendar_rect(win32gui.GetForegroundWindow())
        except Exception:
            pos = None
        if pos is None:
            self.panel.hide()
            self.orb.hide()
        else:
            self.orb.move(clamp(self.orb, pos))
            self.orb.show()
            if self.panel.isVisible():
                self.position_panel()

    def activate(self, why):
        if why in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self.show()

    def toggle(self):
        if self.panel.isVisible():
            self.collapse()
        else:
            self.show()

    def position_panel(self):
        screen = self.app.screenAt(self.orb.geometry().center()) or self.app.primaryScreen()
        r = screen.availableGeometry()
        self.panel.resize(self.panel.width(), min(572, r.height() - 68))
        point = self.orb.pos() + QPoint(48 - self.panel.width(), -self.panel.height() - 10)
        if point.y() < r.top():
            point.setY(self.orb.y() + 58)
        self.panel.move(clamp(self.panel, point, screen))

    def show(self, activate=True):
        self.orb.show()
        self.position_panel()
        self.panel.setAttribute(Qt.WA_ShowWithoutActivating, not activate)
        self.panel.show()
        self.panel.raise_()
        if activate:
            self.panel.activateWindow()
            self.panel.entry.setFocus()

    def shutdown(self):
        if self.live.closing:
            return
        self.live.closing = True
        self.timer_due.stop()
        if self.prefs:
            self.prefs.stop_mic_test()
        self.live.pause()
        for t in self.timers:
            t.stop()
        self.hot.clear()
        self.hot.unwatch_lock()
        self.app.removeNativeEventFilter(self.hot)
        self.tray.hide()
        self.reset_voice()
        self.interrupt_voice()
        self.dictation.submit(self.speech.close)
        self.dictation.shutdown(wait=False)
        self.narration.shutdown(wait=False, cancel_futures=True)
        self.pool.shutdown(False, cancel_futures=True)
        self.thread.quit()
        self.thread.wait()
