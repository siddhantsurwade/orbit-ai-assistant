"""One-shot microphone capture and lazy local inference. Audio stays in RAM."""
import os
import multiprocessing
import time
from pathlib import Path

FILES = ("config.json", "tokenizer.json", "vocabulary.txt", "model.bin")
ROOT = "https://huggingface.co/Systran/faster-whisper-base/resolve/main/"


def _decode_worker(connection, path):
    """Keep Whisper and its native runtime on a single thread in a disposable process."""
    os.environ["HF_HUB_OFFLINE"] = "1"
    with connection:
        import numpy as np
        from faster_whisper import WhisperModel
        model = device = None
        connection.send("ready")
        while True:
            try:
                request = connection.recv()
            except EOFError:
                return
            if request is None:
                return
            raw, target, conversational = request
            try:
                if device != target:
                    model = WhisperModel(str(path), device=target, local_files_only=True,
                                         compute_type="float16" if target == "cuda" else "int8",
                                         cpu_threads=4, num_workers=1)
                    device = target
                segments, _ = model.transcribe(
                    np.frombuffer(raw, dtype=np.float32), beam_size=1,
                    # Live turns already passed streaming VAD. Language detection
                    # is unreliable on one-word confirmations like "yes".
                    language="en" if conversational else None,
                    vad_filter=not conversational, condition_on_previous_text=False)
                text = " ".join(s.text.strip() for s in segments).strip()
                del request, raw, segments, _
                connection.send(text)
            except Exception:
                # A failed CUDA initialization can poison subsequent calls in this process.
                connection.send(None)
                return


class Speech:
    GPU_TIMEOUT = 12
    CPU_TIMEOUT = 25

    def __init__(self, root):
        self.path = Path(root) / "whisper-base"
        self.process = self.channel = None
        self.cpu_only = False
        self.microphone = ""
        self.used = 0

    def ready(self):
        return all((self.path / f).is_file() for f in FILES)

    def download(self, progress):
        import requests
        self.path.mkdir(parents=True, exist_ok=True)
        for name in FILES:
            dest = self.path / name
            if dest.exists():
                continue
            tmp = self.path / (name + ".part")
            with requests.get(ROOT + name, stream=True, timeout=(8, 35)) as r:
                r.raise_for_status()
                size = int(r.headers.get("Content-Length", 0))
                with tmp.open("wb") as out:
                    for chunk in r.iter_content(512 * 1024):
                        out.write(chunk)
                        total = f" / {size / 1e6:.1f} MB" if size else ""
                        progress(f"{name} · {out.tell() / 1e6:.1f} MB" + total)
                    if not out.tell() or size and size != out.tell():
                        raise OSError("Incomplete download.")
            tmp.replace(dest)
        progress("Base multilingual · ready")

    def release_idle(self):
        if time.monotonic() - self.used > 180:
            self.close()

    def close(self):
        process, channel = self.process, self.channel
        self.process = self.channel = None
        if channel:
            channel.close()
        if process:
            process.join(0.2)
            if process.is_alive():
                process.terminate()
                process.join(1)
            if not process.is_alive():
                process.close()

    def _start(self):
        ctx = multiprocessing.get_context("spawn")
        parent, child = ctx.Pipe()
        process = ctx.Process(target=_decode_worker, args=(child, self.path), daemon=True)
        try:
            process.start()
        except Exception:
            parent.close()
            raise
        finally:
            child.close()
        self.process, self.channel = process, parent

    def _receive(self, deadline, cancel):
        while not self.channel.poll(0.05):
            if cancel.is_set():
                raise InterruptedError()
            if time.monotonic() >= deadline:
                raise TimeoutError()
            if not self.process.is_alive():
                raise OSError("Speech worker exited.")
        return self.channel.recv()

    def _decode(self, audio, device, cancel, conversational=False):
        timeout = self.GPU_TIMEOUT if device == "cuda" else self.CPU_TIMEOUT
        deadline = time.monotonic() + timeout
        if self.process is None or not self.process.is_alive():
            self.close()
            self._start()
            # A full audio buffer can block send() until the child starts reading.
            if self._receive(deadline, cancel) != "ready":
                raise OSError("Speech worker did not start.")
        self.channel.send((audio.tobytes(), device, conversational))
        result = self._receive(deadline, cancel)
        if result is None:
            raise OSError("Speech engine unavailable.")
        return result

    def transcribe(self, audio, cuda, progress, cancel, conversational=False):
        """Run on the voice executor. A bad GPU is skipped for the rest of this launch."""
        if not self.ready():
            raise ValueError("Download the optional speech model in Settings → Voice first.")
        for device in (("cuda", "cpu") if cuda and not self.cpu_only else ("cpu",)):
            if cancel.is_set():
                raise InterruptedError()
            try:
                result = (self._decode(audio, device, cancel, True) if conversational
                          else self._decode(audio, device, cancel))
                self.used = time.monotonic()
                return result
            except (EOFError, OSError):
                self.close()
                if cancel.is_set() or device == "cpu":
                    raise
                self.cpu_only = True
                progress("CUDA unavailable · switching to CPU for this launch")

    def capture(self, stop, cuda, progress, cancel):
        if not self.ready():
            raise ValueError("Download the optional speech model in Settings → Voice first.")
        audio = self.read_audio(stop, progress)
        if audio is None or cancel.is_set():
            return ""
        progress("Transcribing on this PC…")
        return self.transcribe(audio, cuda, progress, cancel)

    def read_audio(self, stop, progress):
        import numpy as np
        from .microphone import open_input
        parts = []
        with open_input(self.microphone, 1600) as stream:
            progress("Listening… release to review")
            for _ in range(300):
                if stop.is_set():
                    break
                data, overflow = stream.read(1600)
                if overflow:
                    raise OSError("Microphone input interrupted.")
                parts.append(data[:, 0].copy())
        return np.concatenate(parts) if len(parts) >= 3 else None
