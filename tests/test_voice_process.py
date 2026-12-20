"""Exercise real process boundaries with no microphone, accounts or model download."""
import threading
import time

import numpy as np
import pytest

from orbit.voice import Speech


def stalled_worker(pipe, path):
    pipe.send("ready")
    pipe.recv()
    time.sleep(60)


def working_worker(pipe, path):
    pipe.send("ready")
    try:
        while True:
            _, device, _ = pipe.recv()
            pipe.send("decoded on " + device)
    except EOFError:
        return


def test_unresponsive_worker_is_replaced(tmp_path, monkeypatch):
    speech = Speech(tmp_path)
    monkeypatch.setattr(speech, "ready", lambda: True)
    monkeypatch.setattr(speech, "CPU_TIMEOUT", 1.5)
    audio = np.zeros(16000, dtype=np.float32)
    def transcribe():
        return speech.transcribe(audio, False, lambda _: None, threading.Event())

    try:
        monkeypatch.setattr("orbit.voice._decode_worker", stalled_worker)
        with pytest.raises(TimeoutError):
            transcribe()
        assert speech.process is speech.channel is None
        monkeypatch.setattr("orbit.voice._decode_worker", working_worker)
        monkeypatch.setattr(speech, "CPU_TIMEOUT", 10)
        assert transcribe() == "decoded on cpu"
        pid = speech.process.pid
        assert transcribe() == "decoded on cpu"
        assert speech.process.pid == pid
        speech.used = time.monotonic() - 200
        speech.release_idle()
        assert speech.process is None
    finally:
        speech.close()
