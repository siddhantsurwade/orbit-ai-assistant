"""Small Win32 adapter. No hooks in other processes, screen reads or input injection."""
import ctypes
from ctypes import wintypes
from pathlib import Path
import sys
import winreg

import win32api
import win32gui
import win32process
import win32ts
from PySide6.QtCore import QAbstractNativeEventFilter, QPoint, QTimer
from PySide6.QtWidgets import QApplication

USER = ctypes.windll.user32
HOTKEY_ID = 0x4F42
RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"


def startup(enable):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN) as key:
        if enable:
            if getattr(sys, "frozen", False):
                command = f'"{sys.executable}"'
            else:
                command = f'"{Path(sys.executable).with_name("pythonw.exe")}" "{Path(sys.argv[0]).resolve()}"'
            winreg.SetValueEx(key, "OrbitDesktop", 0, winreg.REG_SZ, command + " --tray")
        else:
            try:
                winreg.DeleteValue(key, "OrbitDesktop")
            except FileNotFoundError:
                pass


def calendar_rect(hwnd):
    """Map the active Calendar window's physical coordinates into Qt screen space."""
    if not hwnd or win32gui.IsIconic(hwnd) or not win32gui.IsWindowVisible(hwnd):
        return None
    _, pid = win32process.GetWindowThreadProcessId(hwnd)
    handle = win32api.OpenProcess(0x1000, False, pid)
    try:
        buffer = ctypes.create_unicode_buffer(32768)
        size = wintypes.DWORD(len(buffer))
        if not ctypes.windll.kernel32.QueryFullProcessImageNameW(
                wintypes.HANDLE(int(handle)), 0, buffer, ctypes.byref(size)):
            return None
        if Path(buffer.value).name.lower() not in ("notion calendar.exe", "cron.exe", "notioncalendar.exe"):
            return None
    finally:
        handle.Close()
    left, top, right, bottom = win32gui.GetWindowRect(hwnd)
    monitor = win32api.GetMonitorInfo(win32api.MonitorFromPoint((right - 30, bottom - 30), 2))
    x, y = monitor["Monitor"][:2]
    screen = next((s for s in QApplication.screens() if s.name() == monitor["Device"]),
                  QApplication.primaryScreen())
    dpr = screen.devicePixelRatio()
    origin = screen.geometry().topLeft()
    return origin + QPoint(round((right - x) / dpr) - 78, round((bottom - y) / dpr) - 88)


class Shortcut(QAbstractNativeEventFilter):
    """RegisterHotKey handles the press. Poll the release only during a hold."""
    def __init__(self, toggle, begin, finish):
        super().__init__()
        self.toggle, self.begin, self.finish = toggle, begin, finish
        self.key = None
        self.hold = QTimer(singleShot=True, interval=270)
        self.hold.timeout.connect(self.held)
        self.poll = QTimer(interval=35)
        self.poll.timeout.connect(self.release)
        self.speaking = False
        self.session_window = self.on_lock = None
        QApplication.instance().installNativeEventFilter(self)

    def watch_lock(self, window, on_lock):
        try:
            win32ts.WTSRegisterSessionNotification(window, win32ts.NOTIFY_FOR_THIS_SESSION)
        except win32api.error:
            return
        self.session_window, self.on_lock = window, on_lock

    def unwatch_lock(self):
        if self.session_window:
            try:
                win32ts.WTSUnRegisterSessionNotification(self.session_window)
            except win32api.error:
                pass
            self.session_window = self.on_lock = None

    def register(self, binding):
        mods = {"Alt": 1, "Ctrl": 2, "Shift": 4, "Win": 8}
        parts = binding.split("+")
        if len(parts) < 2 or len(parts[-1]) != 1 or parts[-1] not in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789":
            return False
        if any(p not in mods for p in parts[:-1]):
            return False
        self.clear()
        key = ord(parts[-1])
        if not USER.RegisterHotKey(None, HOTKEY_ID, sum(mods[k] for k in set(parts[:-1])) | 0x4000, key):
            return False
        self.key = key
        return True

    def clear(self):
        self.poll.stop()
        self.hold.stop()
        if self.key:
            USER.UnregisterHotKey(None, HOTKEY_ID)
        self.key = None

    def nativeEventFilter(self, kind, message):
        if kind in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
            msg = wintypes.MSG.from_address(int(message))
            # WM_WTSSESSION_CHANGE, WTS_SESSION_LOCK and WTS_SESSION_UNLOCK.
            if self.on_lock and msg.message == 0x02B1 and msg.wParam in (7, 8):
                self.on_lock(msg.wParam == 7)
            if self.key and msg.message == 0x0312 and msg.wParam == HOTKEY_ID:
                self.hold.start()
                self.poll.start()
                return True, 0
        return False, 0

    def held(self):
        self.speaking = True
        self.begin()

    def release(self):
        if not USER.GetAsyncKeyState(self.key) & 0x8000:
            self.hold.stop()
            self.poll.stop()
            if self.speaking:
                self.finish()
            else:
                self.toggle()
            self.speaking = False
