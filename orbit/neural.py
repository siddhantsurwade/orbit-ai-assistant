"""Kokoro's optional English voice pack. Network access is confined to install()."""
import ctypes
import hashlib
import re
import threading
from pathlib import Path
import time


PACK = "kokoro-v1"
RELEASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/"
MODEL = "kokoro-v1.0.fp16.onnx"
STYLES = "voices-v1.0.bin"
FILES = {
    MODEL: (163527961, "f3a290d384fbb27966d462905c71a46cef9e5fd00516b40df32a0b4afe77ac96"),
    STYLES: (28214398, "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d"),
}
TOTAL = sum(size for size, _ in FILES.values())
VOICES = {"af_heart": "Heart", "af_bella": "Bella", "af_sarah": "Sarah"}
SPEED = {"Warm": 0.96, "Bright": 1.08, "Natural": 1.0}
SAMPLE_RATE = 24000


def valid(path, name, *, verify=True):
    size, digest = FILES[name]
    try:
        if path.stat().st_size != size:
            return False
        if not verify:
            return True
        with path.open("rb") as stream:
            return hashlib.file_digest(stream, "sha256").hexdigest() == digest
    except OSError:
        return False


def install(folder, progress):
    """Use atomic replacements and preserve already verified files on interruption."""
    import requests
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    done = 0
    for name, (size, _) in FILES.items():
        dest = folder / name
        if not valid(dest, name):
            temporary = folder / (name + ".part")
            with requests.get(RELEASE + name, timeout=(10, 60), stream=True) as res:
                res.raise_for_status()
                with temporary.open("wb") as output:
                    for block in res.iter_content(1024 * 1024):
                        if output.tell() + len(block) > size:
                            raise ValueError("Unexpected model size.")
                        output.write(block)
                        progress(f"Downloading Kokoro · {100 * (done + output.tell()) // TOTAL}%")
            if not valid(temporary, name):
                raise ValueError("The Kokoro file did not pass its integrity check.")
            temporary.replace(dest)
        done += size
    progress("Kokoro verified and ready")


def spoken_text(text):
    """Keep common clock times, course initials and short units clear in English."""
    text = text[:500].translate(str.maketrans({"’": "'", "“": "", "”": "", "·": ",", "—": ","}))
    text = re.sub(r"[\x00-\x1f]+", ". ", text)
    text = re.sub(r"\b(\d+)\s*min\b", r"\1 minutes", text)
    text = re.sub(r"\b(\d{1,2}):00\s*([ap]m)\b", r"\1 \2", text, flags=re.I)
    text = re.sub(r"\b(DBMS|SQL|AI|OS|API|CPU|GPU)\b", lambda m: " ".join(m[0]), text)
    return " ".join(text.split())


class English:
    """Only the serial narration worker accesses eSpeak NG's process-wide state."""
    def __init__(self):
        import espeakng_loader
        import win32api
        data = Path(espeakng_loader.get_data_path())
        if not (data / "phontab").is_file():
            raise OSError("Missing pronunciation data.")
        # The Windows native library cannot always resolve UTF-8 paths.
        folder = win32api.GetShortPathName(str(data.parent)).encode("mbcs", errors="strict")
        self.lib = espeakng_loader.load_library()
        if self.lib is None:
            raise OSError("Missing pronunciation library.")
        self.lib.espeak_Initialize.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_char_p, ctypes.c_int]
        self.lib.espeak_SetVoiceByName.argtypes = [ctypes.c_char_p]
        self.lib.espeak_TextToPhonemes.argtypes = [ctypes.POINTER(ctypes.c_char_p), ctypes.c_int, ctypes.c_int]
        self.lib.espeak_TextToPhonemes.restype = ctypes.c_char_p
        if self.lib.espeak_Initialize(2, 0, folder, 0x8000) <= 0 or self.lib.espeak_SetVoiceByName(b"en-us"):
            raise OSError("Could not load the offline English voice data.")

    def phonemes(self, text):
        pieces = []
        for part in re.split(r'([,;.!?:…]+)(?=\s|$)', text):
            part = part.strip()
            if not part:
                continue
            if not part.strip(",;.!?:…"):
                if pieces:
                    pieces[-1] += part[-1]
                continue
            pointer = ctypes.c_char_p(part.encode("utf-8"))
            while pointer.value:
                before = pointer.value
                raw = self.lib.espeak_TextToPhonemes(ctypes.byref(pointer), 1, 2)
                if raw:
                    pieces.append(raw.decode("utf-8").strip())
                if pointer.value == before:
                    break
        return " ".join(pieces)


class NeuralVoice:
    """Lazy local engine. Only file size checks and interrupt() run on the Qt thread."""
    def __init__(self, folder):
        self.folder = Path(folder)
        self.session = self.english = None
        self.styles = {}
        self.last_used = 0
        self.cancelled = threading.Event()

    def ready(self):
        return all(valid(self.folder / name, name, verify=False) for name in FILES)

    def load(self):
        if self.session is not None:
            return
        if not all(valid(self.folder / name, name) for name in FILES):
            raise ValueError("Kokoro is missing or damaged. Reinstall the voice pack.")
        import numpy as np
        import onnxruntime as ort
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 4
        opts.inter_op_num_threads = 1
        opts.add_session_config_entry("session.intra_op.allow_spinning", "0")
        opts.log_severity_level = 3
        if self.english is None:
            self.english = English()
        with np.load(self.folder / STYLES, allow_pickle=False) as pack:
            self.styles = {key: pack[key] for key in VOICES}
        self.session = ort.InferenceSession(str(self.folder / MODEL), opts, providers=["CPUExecutionProvider"])

    def release_idle(self):
        if time.monotonic() - self.last_used >= 180:
            self.session = None
            self.styles.clear()

    def render(self, text, name, style):
        """Yield 24 kHz waveform chunks so longer briefings can start promptly."""
        from .kokoro_vocab import VOCAB
        self.load()
        import numpy as np
        self.last_used = time.monotonic()
        phones = self.english.phonemes(spoken_text(text))
        if not phones:
            raise ValueError("No speakable text.")
        speed = np.array([SPEED.get(style, 1.0)], dtype=np.float32)
        while phones:
            if self.cancelled.is_set():
                return
            cut = len(phones)
            if cut > 210:
                cut = max((phones.rfind(mark, 55, 210) + 1 for mark in ".!?,;"), default=0)
                cut = cut or phones.rfind(" ", 0, 210)
                if cut <= 0:
                    cut = 210
            part, phones = phones[:cut].strip(), phones[cut:].strip()
            tokens = [VOCAB[p] for p in part if p in VOCAB]
            if not tokens:
                continue
            feeds = {"input_ids": np.asarray([[0, *tokens, 0]], dtype=np.int64),
                     "style": self.styles[name][len(tokens)].astype(np.float32), "speed": speed}
            audio = self.session.run(["waveform"], feeds)[0].reshape(-1)
            if audio.size < 100 or not np.isfinite(audio).all() or np.max(np.abs(audio)) < 0.001:
                raise ValueError("No usable audio.")
            self.last_used = time.monotonic()
            yield np.clip(audio, -1.0, 1.0)

    def play(self, text, name, style, reference=None):
        self.play_audio(self.render(text, name, style), SAMPLE_RATE, reference)

    def play_audio(self, chunks, source_rate, reference=None):
        """Shared cancellable playback for Kokoro and Windows voice samples."""
        import numpy as np
        import sounddevice as sd
        rate = int(sd.query_devices(kind="output")["default_samplerate"])
        for samples in chunks:
            if self.cancelled.is_set():
                return
            if rate != source_rate:
                samples = np.interp(np.arange(0, len(samples), source_rate / rate),
                                    np.arange(len(samples)), samples).astype("float32")
            block = rate // 20
            with sd.OutputStream(samplerate=rate, channels=1, dtype="float32") as stream:
                for start in range(0, len(samples), block):
                    if self.cancelled.is_set():
                        stream.abort()
                        return
                    pcm = samples[start:start + block]
                    if reference:
                        reference(pcm, rate)
                    stream.write(pcm)
