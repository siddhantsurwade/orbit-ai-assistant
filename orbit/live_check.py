"""Silent end-to-end check with a disposable demo and in-memory Kokoro speech."""
from queue import Queue, Empty
import sys
import threading
import time
from PySide6.QtCore import QTimer

from .keyword import PACK
from .live import Listener, FRAME
from .neural import NeuralVoice, PACK as VOICE


def run_check(d, app, root):
    import numpy as np
    import sounddevice as sd
    commands = Queue()
    playing, aborted = threading.Event(), threading.Event()

    class SilentOutput:
        def __init__(self, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            playing.clear()

        def write(self, audio):
            playing.set()
            time.sleep(.05)

        def abort(self):
            aborted.set()

    sd.OutputStream = SilentOutput
    sd.query_devices = lambda **kwargs: {"default_samplerate": 48000}
    d.live.folder = root / PACK
    d.speech.path = root / "whisper-base"
    d.neural = NeuralVoice(root / VOICE)
    steps = [
        ("Hey Orbit, tomorrow I have a movie at one PM.", "How long will it last?"),
        ("Three hours.", "1 PM to 4 PM"),
        ("Actually, make it five PM.", "5 PM to 8 PM"),
        ("Yes.", "Reserved Movie locally"),
        ("I have a class tomorrow at six PM for one hour.", "overlaps Movie"),
        ("Find another time.", "Pick a number to preview."),
        ("The first one.", "Reserve Class locally"),
        ("No.", "Cancelled."),
        ("Show my progress.", "min to plan"),
        ("Remind me to stretch every day at eight AM.", "Set a local repeating reminder?"),
        ("Yes.", "Repeating reminder saved locally."),
        ("Show my week.", "stretch (repeats)"),
        ("Goodbye.", ""),
    ]

    class Replay(Listener):
        def run(self):
            try:
                self.load()
                clips = []
                for sentence in ["Good evening. Here's my report.", *[s for s, _ in steps], "Hey Orbit."]:
                    pcm = np.concatenate(list(d.neural.render(sentence, "af_heart", "Warm")))
                    clips.append(np.r_[np.zeros(5500), np.interp(np.arange(0, len(pcm), 1.5),
                                 np.arange(len(pcm)), pcm), np.zeros(25000)].astype("f"))
                self.emit("armed", None)
                # Simulate a miss by the small detector. The real local Whisper
                # pass must wake us without submitting the background clip.
                self.extra = True
                primary = self.keyword.feed
                self.keyword.feed = lambda _: False
                for i in range(0, len(clips[-1])-FRAME, FRAME):
                    self.feed(clips[-1][i:i+FRAME])
                if not self.open_chat.wait(25):
                    raise ValueError("Missed backup activation.")
                self.feed(np.zeros(FRAME, "f"))
                if not self.active or self.busy.is_set():
                    raise ValueError("Expected a greeting only.")
                self.end()
                self.keyword.feed = primary
                self.extra = False
                while not self.stop.is_set():
                    try:
                        index = commands.get(timeout=.1)
                    except Empty:
                        continue
                    samples = clips[index]
                    for i in range(0, len(samples)-FRAME, FRAME):
                        self.feed(samples[i:i+FRAME])
                    if not index:
                        if self.active:
                            raise ValueError("Unexpected activation.")
                        commands.put(1)
            except Exception:
                self.emit("error", None)
            finally:
                self.closed.set()

    index = -1
    def advance():
        nonlocal index
        if not d.ready:
            return
        if index == -1:
            index = 0
            d.live.start(Replay)
            commands.put(0)
            return
        log = d.panel.log.toPlainText()
        if d.live.state == "error":
            app.exit(10)
        elif index == len(steps)-1:
            if d.live.listener is None:
                app.exit(0 if aborted.is_set() else 11)
        elif steps[index][1] in log and not d.live.listener.busy.is_set():
            if index == 0:
                if not d.speaking:
                    d.say_aloud("I have the start time for your movie. How long will it last?", "af_bella", "Warm")
                    return
                if not playing.is_set():
                    return
            index += 1
            commands.put(index+1)

    def timeout():
        if sys.stdout:
            print(d.panel.log.toPlainText())
        app.exit(20 + index)

    timer = QTimer(interval=60)
    timer.timeout.connect(advance)
    timer.start()
    QTimer.singleShot(65000, timeout)
    return timer
