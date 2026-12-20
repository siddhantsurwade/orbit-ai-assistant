"""Bridge between the Qt desktop, local keyword thread and serial dictation worker."""
from pathlib import Path
import threading
import time

from PySide6.QtCore import QObject, Signal

from . import keyword
from .live import Listener, clean_turn, is_echo, only_greeting


class HandsFree(QObject):
    event = Signal(object, str, object)

    def __init__(self, desktop, folder):
        super().__init__(desktop)
        self.d = desktop
        self.folder = Path(folder) / keyword.PACK
        self.listener = self.previous = None
        self.active = self.installing = self.closing = self.locked = False
        self.state = "off"
        self.last_speech = ""
        self.ended_at = 0
        self.event.connect(self.receive)

    def ready(self):
        return keyword.ready(self.folder) and self.d.speech.ready()

    def install(self):
        if self.installing or self.d.cfg["demo"]:
            return
        self.installing = True
        self.d.prefs.wake_button.setEnabled(False)
        def fetch():
            try:
                keyword.install(self.folder, lambda msg: self.d.audio.emit("wake_download", msg))
                self.d.audio.emit("wake_ready", "Wake model ready")
            except Exception:
                self.d.audio.emit("wake_ready", "Download failed. Retry when online.")
        self.d.pool.submit(fetch)

    def toggle(self):
        d = self.d
        if d.cfg["handsfree"]:
            self.pause()
            d.submit("options", {"handsfree": False})
        else:
            d.settings()
            d.prefs.tabs.setCurrentWidget(d.prefs.live_tab)

    def talk(self):
        if self.listener and not self.active:
            self.listener.open_chat.set()

    def refresh(self):
        d = self.d
        if self.closing:
            return
        d.panel.live.setText("Hey Orbit  ·  " + ("Off" if not d.cfg["handsfree"] else
                             "On" if self.listener else "Paused"))
        d.wake_action.setText("Turn off Hey Orbit" if d.cfg["handsfree"] else "Set up Hey Orbit…")
        hint = "Listening for Hey Orbit" if self.listener else "Personal planner"
        d.tray.setToolTip("ORBIT  ·  " + hint)
        if d.recording:
            return
        state = "speaking" if d.speaking else "thinking" if d.thinking else self.state
        d.orb.set_state(state)
        d.panel.set_state(state, self.active, d.sync_text)

    def sync(self):
        d = self.d
        if (self.closing or self.locked or not d.ready or d.cfg["demo"] or d.testing
                or not d.cfg["handsfree"] or d.recording or d.prefs and d.prefs.isVisible()):
            self.pause()
        elif not self.listener:
            if not self.ready():
                self.state = "missing"
            else:
                self.start()
        self.refresh()

    def start(self, source=Listener):
        """The optional source lets the packaged regression test inject silent synthetic audio."""
        old = self.previous
        current = source(self.folder, lambda kind, value: self.event.emit(current, kind, value),
                         self.d.cfg["natural"])
        current.extra = self.d.cfg["extra_wake"]
        current.microphone = self.d.cfg["microphone"]
        current.follow_seconds = self.d.cfg["follow_seconds"]
        current.pause_frames = self.d.cfg["pause_frames"]
        self.listener = current
        self.state = "starting"
        if self.d.speaking:
            current.speaking.set()

        def run():
            if old and not old.wait(3):
                current.closed.set()
                self.event.emit(current, "error", None)
            elif not current.stop.is_set():
                current.run()
            else:
                current.closed.set()
        threading.Thread(target=run, daemon=True, name="Wake phrase").start()

    def pause(self, keep_context=False):
        if self.listener:
            self.listener.stop.set()
            self.previous = self.listener.closed
            self.listener = None
        if self.active and not self.closing and not keep_context:
            self.d.submit("end_chat")
            self.d.panel.suggestions(False)
            self.d.interrupt_voice()
        self.active = False
        self.state = "off"
        self.refresh()

    def end(self):
        self.d.interrupt_voice()
        if self.d.thinking:
            self.d.submit("cancel_model")
        if self.active:
            self.pause()
            self.sync()
        self.refresh()

    def spoken(self, text):
        if self.listener:
            self.listener.speaking.set()
            self.last_speech = text

    def quiet(self):
        if self.listener and self.listener.speaking.is_set():
            self.listener.speaking.clear()
            self.ended_at = time.monotonic()
        self.refresh()

    def receive(self, current, kind, data):
        if current is not self.listener or current.stop.is_set():
            return
        d = self.d
        if kind == "level":
            if self.state == "armed" and d.panel.isVisible() and not d.speaking and not d.thinking:
                d.panel.meter(data)
            return
        if kind == "check":
            check_id, clip = data
            def verify():
                try:
                    if current.stop.is_set() or current.check_id != check_id:
                        return
                    # Keep the wake check on CPU. Discard all text on this worker.
                    text = d.speech.transcribe(clip, False, lambda _: None, current.stop, conversational=True)
                    if (only_greeting(text) and current.check_id == check_id
                            and not current.active and not current.speaking.is_set()):
                        current.open_chat.set()
                except (OSError, ValueError, EOFError):
                    self.event.emit(current, "check_failed", None)
                finally:
                    current.probing.clear()
            d.dictation.submit(verify)
            return
        if kind == "check_failed":
            current.extra = False
            d.panel.say("ORBIT", "The extra wake check paused. You can still use Start chat.")
            return
        if kind == "armed":
            if self.active:
                d.submit("end_chat")
                d.panel.suggestions(False)
            self.state, self.active = "armed", False
        elif kind in ("wake", "interrupt", "hearing"):
            if d.thinking:
                d.submit("cancel_model")
            if kind == "wake":
                d.show(activate=False)
            self.active, self.state = True, "listening"
            d.interrupt_voice()
        elif kind == "greeting":
            self.greet()
        elif kind == "clip":
            self.state = "thinking"
            clip, first = data
            cuda = d.cfg["cuda"]
            recent = self.last_speech if time.monotonic() - self.ended_at < 2.5 else ""

            def transcribe():
                try:
                    text = d.speech.transcribe(clip, cuda, lambda _: None, current.stop, conversational=True)
                    text = clean_turn(text, first)
                    if is_echo(text, recent):
                        text = ""
                    self.event.emit(current, "turn", text)
                except Exception:
                    self.event.emit(current, "retry", None)
            d.dictation.submit(transcribe)
        elif kind in ("turn", "retry"):
            low = (data or "").lower().strip(" ,.!?")
            if low in ("stop listening", "go to sleep", "goodbye", "good bye", "bye", "bye orbit",
                       "end conversation", "that's all", "that’s all", "stop", "that's it"):
                self.end()
                return
            if not low or low in ("wait", "hold on", "one second", "pause"):
                if kind == "retry":
                    d.panel.say("ORBIT", "I missed that. Try again or type here.")
                elif not low and not self.last_speech:
                    self.greet()
                self.state = "listening"
                current.busy.clear()
            else:
                d.panel.say("YOU", data)
                d.submit("turn", (current, data))
        elif kind == "missed":
            d.panel.say("ORBIT", "I missed part of that. Please wake me again with a shorter request.")
        elif kind == "error":
            self.pause()
            self.state = "error"
            d.panel.say("ORBIT", "Hey Orbit paused. Open Settings → Input to test your microphone and wake phrase.")
        self.refresh()

    def greet(self):
        self.d.panel.say("ORBIT", "I’m listening. What’s on your mind?")

    def answered(self, current):
        if current is self.listener:
            self.state = "listening"
            current.busy.clear()
            self.refresh()
