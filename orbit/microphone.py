"""One device policy for dictation, live sessions and the settings check."""
import threading


def inputs():
    """Use host/name pairs. Numeric PortAudio indices can change across boots."""
    import sounddevice as sd
    hosts = sd.query_hostapis()
    choices = {}
    for i, device in enumerate(sd.query_devices()):
        host = hosts[device["hostapi"]]["name"]
        if device["max_input_channels"] < 1 or host not in ("Windows WASAPI", "MME", "Windows DirectSound"):
            continue
        name = device["name"].strip()
        if name in ("Microsoft Sound Mapper - Input", "Primary Sound Capture Driver"):
            continue
        key = name + " · " + host.removeprefix("Windows ")
        # Never guess between identically named devices.
        choices[key] = None if key in choices else i
    return {key: index for key, index in choices.items() if index is not None}


def open_input(device, blocksize, *, live=False):
    import sounddevice as sd
    kwargs = {}
    if device:
        index = inputs().get(device)
        if index is None:
            raise ValueError("The selected microphone is unavailable. Choose another in Settings → Input.")
        kwargs["device"] = index
        if device.endswith(" · WASAPI"):
            kwargs["extra_settings"] = sd.WasapiSettings(auto_convert=True)
    if live:
        kwargs["latency"] = "low"
    return sd.InputStream(channels=1, samplerate=16000, dtype="float32", blocksize=blocksize, **kwargs)


class MicCheck:
    """Report levels and one keyword hit. No transcription or planner entry points."""
    def __init__(self, folder, device, emit):
        self.folder, self.device, self.emit = folder, device, emit
        self.stop = threading.Event()
        self.closed = threading.Event()

    def run(self, previous):
        from . import keyword
        try:
            if previous and not previous.wait(3):
                raise ValueError("The previous microphone is closing. Try again.")
            detector = keyword.Keyword(self.folder) if keyword.ready(self.folder) else None
            if self.stop.is_set():
                return
            with open_input(self.device, 512, live=True) as stream:
                result = self.check(stream, detector)
        except ValueError as exc:
            result = str(exc)
        except Exception:
            result = "Cannot open the mic. Check Windows microphone permissions or choose another input."
        finally:
            self.closed.set()
        self.emit("done", result)

    def check(self, stream, detector):
        peak = overruns = 0
        self.emit("prompt", "Say “Hey Orbit” now, then pause." if detector else "Speak now to check your microphone.")
        for i in range(375):  # 12 seconds at 32 ms per frame
            if self.stop.is_set():
                return "Test stopped."
            block, overflow = stream.read(512)
            overruns += int(overflow)
            level = float(abs(block).max())
            peak = max(peak, level)
            if i % 4 == 0:
                self.emit("level", level)
            if detector and detector.feed(block[:, 0].copy()):
                return "Success! I heard “Hey Orbit”. Save preferences to use this microphone."
        if peak < .0001:
            return "No input detected. Check mute, Windows microphone permissions or try another device."
        if peak < .01:
            return "The signal was very quiet. Move closer or increase the input volume in Windows."
        if overruns > 2:
            return "Input dropped out. Try a different microphone or Windows audio driver."
        if not detector:
            return "Sound detected. Install the wake model in Hey Orbit to test the phrase."
        return "Sound detected, but no wake phrase. Try “Hey Orbit” together or enable the Whisper double-check."
