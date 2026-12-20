"""Offline checks for integrity, voice switching and local playback."""
import hashlib
from contextlib import nullcontext
from unittest.mock import Mock

import numpy as np
import pytest

from orbit import neural


def test_pack_is_verified_and_install_reuses_files(tmp_path, monkeypatch):
    name = neural.MODEL
    data = b"fixture"
    monkeypatch.setattr(neural, "FILES", {name: (len(data), hashlib.sha256(data).hexdigest())})
    monkeypatch.setattr(neural, "TOTAL", len(data))
    response = Mock()
    download = Mock(return_value=nullcontext(response))
    monkeypatch.setattr("requests.get", download)
    response.iter_content.return_value = [b"corrupt"]
    with pytest.raises(ValueError):
        neural.install(tmp_path, lambda _: None)
    assert not (tmp_path / name).exists()
    response.iter_content.return_value = [data[:4], data[4:]]
    neural.install(tmp_path, lambda _: None)
    assert neural.NeuralVoice(tmp_path).ready()
    neural.install(tmp_path, lambda _: None)
    assert download.call_count == 2
    (tmp_path / name).write_bytes(b"corrupt")
    with pytest.raises(ValueError):
        neural.NeuralVoice(tmp_path).load()


def test_local_text_and_pronunciation():
    text = neural.spoken_text("DBMS · 30 min at 8:00 PM.")
    assert text == "D B M S , 30 minutes at 8 PM."
    assert "?" in neural.English().phonemes("Are you ready?")


def test_cpu_chunks_speed_and_idle_release(tmp_path):
    engine = neural.NeuralVoice(tmp_path)
    engine.session = Mock()
    engine.english = Mock()
    engine.english.phonemes.return_value = "hello. " * 160
    engine.styles["af_heart"] = np.zeros((510, 1, 256), np.float32)
    engine.session.run.return_value = [np.full(1200, 0.2, np.float32)]
    chunks = list(engine.render("A long briefing", "af_heart", "Warm"))
    assert len(chunks) > 2
    for call in engine.session.run.call_args_list:
        feeds = call.args[1]
        assert feeds["style"].shape == (1, 256)
        assert feeds["input_ids"].shape[1] <= 212
        assert feeds["speed"][0] == pytest.approx(0.96)
    engine.cancelled.set()
    assert not list(engine.render("Stop", "af_heart", "Warm"))
    engine.release_idle()
    assert engine.session is not None
    engine.last_used -= 190
    engine.release_idle()
    assert not engine.styles and engine.session is None


def test_playback_resamples_to_device_and_can_be_interrupted(tmp_path, monkeypatch):
    engine = neural.NeuralVoice(tmp_path)
    output = Mock()
    monkeypatch.setattr(engine, "render", lambda *args: [np.ones(24000, np.float32)])
    monkeypatch.setattr("sounddevice.query_devices", lambda **kw: {"default_samplerate": 48000})
    monkeypatch.setattr("sounddevice.OutputStream", lambda **kw: nullcontext(output))
    engine.play("hello", "af_bella", "Bright")
    assert sum(len(c.args[0]) for c in output.write.call_args_list) == 48000
    output.write.side_effect = lambda _: engine.cancelled.set()
    engine.play("hello", "af_bella", "Bright")
    output.abort.assert_called_once()
