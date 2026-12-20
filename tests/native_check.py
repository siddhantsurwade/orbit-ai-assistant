"""Optional interactive Windows session check. Uses no accounts or microphone."""
import tempfile
from pathlib import Path

from PySide6.QtWidgets import QApplication, QSystemTrayIcon
from PySide6.QtTest import QTest
from PySide6.QtCore import Qt
import win32gui
from win32com.client.dynamic import Dispatch

from orbit.desktop import Desktop
from orbit.windows import calendar_rect


def check():
    app = QApplication([])
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        d = Desktop(app, Path(tmp), demo=True, tray_only=True, testing=True)
        try:
            for _ in range(150):
                QTest.qWait(30)
                if d.ready and not d.busy:
                    break
            assert d.ready and app.platformName() == "windows"
            assert QSystemTrayIcon.isSystemTrayAvailable()
            d.tray.show()
            assert d.tray.isVisible()
            assert d.hot.register("Ctrl+Alt+Shift+9")
            d.hot.watch_lock(int(d.orb.winId()), d.session_locked)
            assert d.hot.session_window
            assert calendar_rect(int(d.orb.winId())) is None
            d.show()
            QTest.qWait(150)
            QTest.keyClicks(d.panel.entry, "Add windows check")
            QTest.keyClick(d.panel.entry, Qt.Key_Return)
            for _ in range(150):
                QTest.qWait(30)
                if "Added windows check" in d.panel.log.toPlainText():
                    break
            assert "Added windows check" in d.panel.log.toPlainText()
            QTest.keyClick(d.panel.entry, Qt.Key_Escape)
            assert not d.panel.isVisible()
            print("Native Qt, tray, hotkey registration, typing, Escape and window filter passed.")
            # Render a short SAPI response to memory, never to speakers.
            voice = Dispatch("SAPI.SpVoice")
            stream = Dispatch("SAPI.SpMemoryStream")
            voice.AudioOutputStream = stream
            voice.Speak("Task added.", 16)
            assert len(stream.GetData()) > 100
            print("Windows offline SAPI rendered speech to memory.")
        finally:
            d.shutdown()
            d.orb.hide()
            d.panel.hide()


if __name__ == "__main__":
    check()
