"""Windows entry point. --smoke exercises a disposable, disconnected profile."""
import argparse
import multiprocessing
import os
from pathlib import Path
import sys
import tempfile

if __name__ == "__main__":
    # PyInstaller must dispatch the isolated decoder before acquiring the app lock.
    multiprocessing.freeze_support()

from PySide6.QtCore import QLockFile, QTimer
from PySide6.QtWidgets import QApplication
from orbit.desktop import Desktop


def main():
    parser = argparse.ArgumentParser()
    for flag in ("demo", "tray", "smoke"):
        parser.add_argument("--" + flag, action="store_true")
    parser.add_argument("--voice-check", type=Path, metavar="MODEL_DIR",
                        help="Test repeated synthetic dictation using a local Whisper directory")
    parser.add_argument("--handsfree-check", type=Path, metavar="MODEL_ROOT",
                        help="Silently test wake, interruption and follow-ups with local models")
    parser.add_argument("--neural-check", type=Path, metavar="PACK_DIR",
                        help="Verify the local Kokoro voices silently, without opening a profile")
    args = parser.parse_args()
    if args.neural_check:
        from orbit.neural import NeuralVoice, VOICES, SAMPLE_RATE
        engine = NeuralVoice(args.neural_check)
        if not engine.ready():
            return 6
        try:
            for voice in VOICES:
                chunks = engine.render("Your assignment is due Friday at 8 PM.", voice, "Warm")
                if sum(len(chunk) for chunk in chunks) < SAMPLE_RATE:
                    return 7
            return 0
        except Exception:
            return 8
    if args.voice_check or args.handsfree_check:
        args.smoke = True
    temp = None
    if args.smoke:
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
    root = Path(temp.name if temp else os.environ["LOCALAPPDATA"]) / "OrbitDesktop"
    root.mkdir(parents=True, exist_ok=True)
    lock = QLockFile(str(root / "instance.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(100):
        return 0
    app = QApplication([])
    app.setApplicationName("ORBIT")
    demo = args.demo or args.smoke
    desktop = Desktop(app, root / ("demo" if demo else "personal"), demo, args.tray, args.smoke)
    if args.handsfree_check:
        from orbit.live_check import run_check
        timer = run_check(desktop, app, args.handsfree_check)
    elif args.voice_check:
        from orbit.voice_check import run_check
        timer = run_check(desktop, app, args.voice_check)
    elif args.smoke:
        step = 0
        def verify():
            nonlocal step
            log = desktop.panel.log.toPlainText()
            if desktop.ready and step == 0:
                step = 1
                desktop.panel.entry.setText("Add my DBMS assignment to college, due Friday at 5 p.m.")
                desktop.send_text()
            elif step == 1 and "Added DBMS assignment" in log and "at 5 PM" in log:
                step = 2
                desktop.panel.entry.setText("Move it to 8 p.m.")
                desktop.send_text()
            elif step == 2 and "DBMS assignment is now due" in log and "at 8 PM" in log:
                step = 3
                desktop.panel.entry.setText("Prioritize it high")
                desktop.send_text()
            elif step == 3 and "as high priority." in log:
                step = 4
                desktop.panel.entry.setText("Tomorrow I have a movie scheduled on 1 p.m.")
                desktop.send_text()
            elif step == 4 and "How long will it last?" in log:
                step = 5
                desktop.panel.entry.setText("The movie will last for three hours 1 p.m. to 4 p.m. "
                                            "So use that slot for tomorrow's movie and Don't jumble up "
                                            "any other schedule in it")
                desktop.send_text()
            elif step == 5 and "Reserve Movie locally" in log and "1 PM to 4 PM" in log:
                step = 6
                desktop.panel.entry.setText("Yes")
                desktop.send_text()
            elif step == 6 and "Reserved Movie locally" in log:
                step = 7
                desktop.ask("Agenda tomorrow")
            elif step == 7 and "1 PM – 4 PM · Movie" in log:
                step = 8
                desktop.panel.chips[2].click()
            elif step == 8 and "4 PM – 10 PM" in log:
                step = 9
                desktop.panel.chips[3].click()
            elif step == 9 and "Save this plan in ORBIT only?" in log:
                step = 10
                desktop.ask("yes")
            elif step == 10 and "Say undo to remove this plan." in log:
                step = 11
                desktop.ask("undo")
            elif step == 11 and "Undone locally" in log:
                step = 12
                desktop.ask("start focus")
            elif step == 12 and desktop.panel.timer_data:
                step = 13
                desktop.panel.pause.click()
            elif step == 13 and desktop.panel.pause.text() == "Resume":
                step = 14
                desktop.ask("Remind me to stretch every weekday at 8 AM")
            elif step == 14 and "Set a local repeating reminder?" in log:
                step = 15
                desktop.panel.chips[0].click()
            elif step == 15 and "Repeating reminder saved locally" in log:
                step = 16
                desktop.ask("show my week")
            elif step == 16 and "stretch (repeats)" in log:
                step = 17
                desktop.panel.chips[0].click()
            elif step == 17 and "Save these blocks in ORBIT only?" in log:
                step = 18
                desktop.panel.chips[1].click()
            elif step == 18 and "Cancelled." in log:
                step = 19
                desktop.ask("list routines")
            elif step == 19 and "My routines" in log:
                step = 20
                desktop.ask("I have a lab tomorrow at 2 PM for 1 hour")
            elif step == 20 and "overlaps Movie" in log:
                step = 21
                desktop.panel.chips[0].click()
            elif step == 21 and "Pick a number to preview" in log:
                step = 22
                desktop.panel.chips[0].click()
            elif step == 22 and "Reserve Lab locally" in log:
                step = 23
                desktop.ask("no")
                desktop.ask("show my progress")
            elif step == 23 and "min to plan" in log:
                timer.stop()
                try:
                    if any(item in log for item in ("#", "Inbox", "Updated\n")):
                        raise RuntimeError("Unexpected task metadata in the conversation")
                    import sounddevice, win32cred, google_auth_oauthlib
                    import numpy as np
                    from faster_whisper.vad import get_speech_timestamps
                    silence = np.zeros(16000, dtype=np.float32)
                    if get_speech_timestamps(silence):
                        raise RuntimeError("Silence classified as speech.")
                except Exception:
                    app.exit(3)
                else:
                    app.exit(0)
        timer = QTimer(interval=150)
        timer.timeout.connect(verify)
        timer.start()
        QTimer.singleShot(30000, lambda: app.exit(2))
    code = app.exec()
    lock.unlock()
    return code


if __name__ == "__main__":
    sys.exit(main())
