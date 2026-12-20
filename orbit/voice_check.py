"""Optional offline regression check. Generate microphone substitutes entirely in RAM."""
from PySide6.QtCore import QTimer
from .narration import speak


def synthetic_audio(stop, progress):
    import numpy as np
    pcm = speak("Move it to eight PM.", memory=True)
    return np.frombuffer(pcm, dtype="<i2").astype("float32") / 32768


def run_check(desktop, app, model_dir):
    desktop.speech.path = model_dir
    desktop.speech.read_audio = synthetic_audio
    started = 0
    timer = QTimer(interval=100)

    def advance():
        nonlocal started
        if not desktop.ready or desktop.recording:
            return
        entry = desktop.panel.entry
        if started:
            if not entry.text().strip() or desktop.panel.mic.text() != "Mic":
                app.exit(4)
                return
            entry.clear()
        if started == 6:
            app.exit(0)
            return
        desktop.cfg["cuda"] = True
        started += 1
        desktop.listen()
        desktop.stop_listening()

    timer.timeout.connect(advance)
    timer.start()
    QTimer.singleShot(60000, lambda: app.exit(5))
    return timer
