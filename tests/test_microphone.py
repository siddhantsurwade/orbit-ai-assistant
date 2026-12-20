from unittest.mock import Mock

import numpy as np
import pytest

from orbit import microphone
from orbit.live import Listener, FOLLOW_SECONDS


def test_explicit_selection_survives_reordering(monkeypatch):
    import sounddevice as sd
    devices = [{"name": name, "hostapi": 0, "max_input_channels": n}
               for name, n in [("Headset", 1), ("Speaker", 0), ("Array", 2)]]
    monkeypatch.setattr(sd, "query_hostapis", lambda: [{"name": "Windows WASAPI"}])
    monkeypatch.setattr(sd, "query_devices", lambda: devices)
    opened = Mock()
    monkeypatch.setattr(sd, "InputStream", opened)
    assert list(microphone.inputs()) == ["Headset · WASAPI", "Array · WASAPI"]
    devices.reverse()
    microphone.open_input("Headset · WASAPI", 512, live=True)
    assert opened.call_args.kwargs["device"] == 2
    devices.pop()
    with pytest.raises(ValueError):
        microphone.open_input("Headset · WASAPI", 512)
    assert opened.call_count == 1
    microphone.open_input("", 1600)
    assert "device" not in opened.call_args.kwargs


def test_diagnostic_only_reports_levels_and_wake():
    events = []
    check = microphone.MicCheck(None, "", lambda k, v: events.append((k, v)))
    stream = Mock()
    stream.read.return_value = np.full((512, 1), .14, dtype="f"), False
    detector = Mock()
    detector.feed.side_effect = [False, True]
    assert "Success" in check.check(stream, detector)
    assert all(k in ("level", "prompt") and isinstance(v, (str, float)) for k, v in events)
    stream.read.return_value = np.zeros((512, 1), "f"), False
    assert "No input" in check.check(stream, None)
    check.stop.set()
    assert "stopped" in check.check(stream, None)


def test_follow_time_and_pause_are_independent():
    events = []
    l = Listener(None, lambda k, _: events.append(k))
    l.gate, l.keyword = Mock(), Mock()
    l.gate.voiced.side_effect = lambda samples: samples[0] > 0
    l.follow_seconds, l.pause_frames = 30, 38
    l.activate(0, direct=True)
    for i in range(4):
        l.feed(np.ones(512, "f"), FOLLOW_SECONDS+1)
    for i in range(37):
        l.feed(np.zeros(512, "f"), FOLLOW_SECONDS+2)
    assert l.active and "clip" not in events
    l.feed(np.zeros(512, "f"), FOLLOW_SECONDS+2)
    assert events[-1] == "clip"
    l.busy.clear()
    l.feed(np.zeros(512, "f"), FOLLOW_SECONDS+33)
    assert events[-1] == "armed"
