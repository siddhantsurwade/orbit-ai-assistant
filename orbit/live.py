"""Local hands-free audio. No GUI, account operations or disk recording."""
from collections import deque
from importlib.util import find_spec
from pathlib import Path
import re
import threading
import time

from .keyword import Keyword
from .dialogue import ADDRESS, HEARD_ADDRESS, strip_address

RATE = 16000
FRAME = 512                         # 32 ms, the streaming Silero frame size
FOLLOW_SECONDS = 12
MAX_FRAMES = 30 * RATE // FRAME
WAKE = re.compile(r"^(?:(?:hey|hi|okay|ok|hello)[, .!-]*)?(?:orbit|or bit|orbid|orb it)\b[, .!?:-]*", re.I)


def clean_turn(text, first=False):
    """Strip the address only at the start. Never search for commands inside a sentence."""
    text = " ".join(text.split()).strip(" .!?")
    text = strip_address(text, activated=first)
    if first:
        text = re.sub(r"^hey[, .!-]+", "", text, flags=re.I)
    return WAKE.sub("", text).strip()


def only_greeting(text):
    """A backup match can open the conversation, never submit a command."""
    text = " ".join(text.split()).strip(" .!?")
    return bool(ADDRESS.fullmatch(text) or HEARD_ADDRESS.fullmatch(text))


def is_echo(text, reply):
    """Reject fragments of ORBIT's own last reply, including a spoken yes/no prompt."""
    def words(s):
        return " " + " ".join(re.findall(r"\w+", s.lower())) + " "
    return bool(reply and words(text) in words(reply))


class SpeechGate:
    """Run one frame at a time against the Silero graph shipped with faster-whisper."""
    def __init__(self):
        import numpy as np
        import onnxruntime as ort
        root = Path(find_spec("faster_whisper").origin).parent
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = opts.inter_op_num_threads = 1
        opts.add_session_config_entry("session.intra_op.allow_spinning", "0")
        self.model = ort.InferenceSession(str(root / "assets" / "silero_vad_v6.onnx"),
                                          opts, providers=["CPUExecutionProvider"])
        self.x = np.zeros((1, FRAME + 64), "f")
        self.h = np.zeros((1, 1, 128), "f")
        self.c = np.zeros_like(self.h)

    def reset(self):
        self.h.fill(0)
        self.c.fill(0)
        self.x.fill(0)

    def voiced(self, samples):
        self.x[0, :64] = self.x[0, -64:]
        self.x[0, 64:] = samples
        prob, self.h, self.c = self.model.run(None, {"input": self.x, "h": self.h, "c": self.c})
        return prob.item() > .5


class EchoGuard:
    """Compare mic frames with recent PCM sent to the output device at any device delay."""
    def __init__(self):
        self.history = deque(maxlen=24)
        self.lock = threading.Lock()
        self.last_write = 0

    def write(self, pcm, rate):
        import numpy as np
        block = np.interp(np.arange(0, len(pcm), rate / RATE), np.arange(len(pcm)), pcm).astype("f")
        with self.lock:
            self.history.append(block)
            self.last_write = time.monotonic()

    def matches(self, samples):
        import numpy as np
        with self.lock:
            if not self.history or time.monotonic() - self.last_write > 1.2:
                return False
            reference = np.concatenate(tuple(self.history))
        n = len(samples)
        if len(reference) < n:
            return False
        # Normalized correlation. Ignore nearly silent reference windows.
        energy = np.cumsum(np.r_[0., reference.astype("d") ** 2])
        denom = np.sqrt((energy[n:] - energy[:-n]) * np.dot(samples, samples))
        corr = np.correlate(reference, samples, "valid")
        return bool(np.any(np.abs(corr) > .34 * np.maximum(denom, .0001)))


class Listener:
    """One input owner. Qt controls stop, busy and speaking through thread-safe flags."""
    def __init__(self, folder, emit, natural=True):
        self.folder, self.emit, self.natural = folder, emit, natural
        self.stop = threading.Event()
        self.closed = threading.Event()
        self.busy = threading.Event()
        self.generating = threading.Event()
        self.open_chat = threading.Event()
        self.extra = False
        self.microphone = ""
        self.follow_seconds = FOLLOW_SECONDS
        self.pause_frames = 24
        self.probing = threading.Event()
        self.check_id = 0
        self.voice_frames = self.silence = 0
        self.next_check = 0
        self.speaking = threading.Event()
        self.echo = EchoGuard()
        self.active = False
        self.recent = deque(maxlen=60)  # retain 1.92 s to catch "Hey Orbit, <command>"
        self.frames = []
        self.first = False
        self.quiet = self.onset = self.cooldown = 0
        self.idle_since = 0

    def load(self):
        self.gate = SpeechGate()
        self.keyword = Keyword(self.folder)

    def run(self):
        try:
            from .microphone import open_input
            self.load()
            if self.stop.is_set():
                return
            with open_input(self.microphone, FRAME, live=True) as stream:
                self.emit("armed", None)
                level = count = silent = 0
                while not self.stop.is_set():
                    block, overflow = stream.read(FRAME)
                    level = max(level, float(abs(block).max()))
                    count += 1
                    if count == 5:
                        silent = silent + 1 if level < .00001 else 0
                        self.emit("level", -1 if silent >= 50 else level)
                        level = count = 0
                    if overflow and self.frames:
                        # Do not send an incomplete command after losing microphone data.
                        self.end()
                        self.emit("missed", None)
                    else:
                        self.feed(block[:, 0].copy())
        except Exception:
            if not self.stop.is_set():
                self.emit("error", None)
        finally:
            self.recent.clear()
            self.frames.clear()
            self.closed.set()

    def end(self):
        self.check_id += 1
        self.voice_frames = self.silence = 0
        self.active = self.first = False
        self.quiet = self.onset = self.cooldown = 0
        self.frames.clear()
        self.recent.clear()
        self.keyword.reset()
        self.gate.reset()
        self.emit("armed", None)

    def activate(self, now, direct=False):
        self.check_id += 1
        self.voice_frames = self.silence = 0
        self.active = self.first = True
        self.idle_since = now
        self.emit("wake", None)
        self.gate.reset()
        self.quiet = 0
        self.frames = [] if direct else list(self.recent)
        for frame in self.frames:
            self.quiet = 0 if self.gate.voiced(frame) else self.quiet + 1
        self.recent.clear()
        # A stand-alone greeting is already recognized. Stay open for the command.
        if direct or self.quiet >= 8:
            self.frames.clear()
            self.first = False
            self.emit("greeting", None)
        self.quiet = 0

    def check_short_phrase(self, samples, now):
        """Opt-in second pass only after a short, isolated utterance and a pause."""
        import numpy as np
        if self.gate.voiced(samples):
            self.voice_frames += 1
            self.silence = 0
        elif self.voice_frames:
            self.silence += 1
            if self.silence >= 14:
                if (6 <= self.voice_frames <= 48 and now >= self.next_check
                        and not self.probing.is_set()):
                    self.probing.set()
                    self.next_check = now + 2.5
                    clip = np.concatenate(list(self.recent)[-self.voice_frames-22:])
                    self.emit("check", (self.check_id, clip))
                self.voice_frames = self.silence = 0

    def feed(self, samples, now=None):
        """Called only by the audio thread, also exercised with synthetic PCM."""
        import numpy as np
        now = time.monotonic() if now is None else now
        if self.busy.is_set():
            self.idle_since = now
            self.recent.clear()
            return
        talking = self.speaking.is_set()
        if self.open_chat.is_set():
            self.open_chat.clear()
            if not self.active:
                self.keyword.reset()
                self.activate(now, direct=True)
                return
        if not self.active or (talking and not self.natural and not self.frames):
            self.idle_since = now
            if self.echo.matches(samples):
                samples = np.zeros_like(samples)
            self.recent.append(samples)
            if self.keyword.feed(samples):
                self.activate(now)
            elif self.extra and not talking and not self.active:
                self.check_short_phrase(samples, now)
            return
        if talking or self.generating.is_set():
            self.idle_since = now
        if not self.frames and now - self.idle_since >= self.follow_seconds:
            self.end()
            return
        voiced = self.gate.voiced(samples)
        if voiced and self.echo.matches(samples):
            self.cooldown = 2
        if self.cooldown:
            samples = np.zeros_like(samples)
            voiced = False
            self.cooldown -= 1
        if not self.frames:
            self.recent.append(samples)
            self.onset = self.onset + 1 if voiced else 0
            interrupting = talking or self.generating.is_set()
            if self.onset < (6 if interrupting else 2):
                return
            self.emit("interrupt" if interrupting else "hearing", None)
            self.frames = list(self.recent)[-13:]
            self.recent.clear()
            self.onset = self.quiet = 0
            return
        self.frames.append(samples)
        self.quiet = 0 if voiced else self.quiet + 1
        if len(self.frames) >= MAX_FRAMES:
            self.end()
            self.emit("missed", None)
        elif self.quiet >= self.pause_frames:
            clip, first = np.concatenate(self.frames), self.first
            self.frames.clear()
            self.first = False
            self.quiet = 0
            self.idle_since = now
            self.gate.reset()
            self.busy.set()
            self.emit("clip", (clip, first))
