"""Per-profile settings. Secret fields never enter the settings dictionary."""
import threading
from PySide6.QtCore import Qt, QTime, Signal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from PySide6.QtWidgets import (QDialog, QTabWidget, QWidget, QFormLayout, QVBoxLayout, QLabel,
                               QLineEdit, QComboBox, QCheckBox, QTimeEdit, QPushButton,
                               QListWidget, QListWidgetItem, QKeySequenceEdit, QHBoxLayout,
                               QMessageBox, QProgressBar)
from PySide6.QtGui import QKeySequence

from .providers import MAPPING
from .narration import STYLES, PREVIEW, voices, selected_voice
from .neural import VOICES
from . import windows
from . import keyword
from .microphone import MicCheck, inputs


def note(text):
    label = QLabel(text, wordWrap=True)
    label.setTextFormat(Qt.PlainText)
    label.setObjectName("muted")
    return label


def button(text, fn):
    b = QPushButton(text)
    b.setAutoDefault(False)
    b.clicked.connect(fn)
    return b


def line(value="", secret=False):
    w = QLineEdit(value)
    if secret:
        w.setEchoMode(QLineEdit.Password)
    return w


class Preferences(QDialog):
    mic_result = Signal(object, str, object)
    ai_result = Signal(str)

    def __init__(self, owner):
        super().__init__(owner.panel)
        self.owner, cfg = owner, owner.cfg
        self.setWindowTitle("ORBIT     /     Settings")
        self.setMinimumWidth(514)
        outer = QVBoxLayout(self)
        self.tabs = QTabWidget()
        outer.addWidget(self.tabs)
        form = self.tab("General")
        self.fields = {}
        self.mode = QComboBox()
        self.mode.addItems(["Pin anywhere", "Follow Notion Calendar"])
        self.mode.setCurrentText(cfg["mode"])
        form.addRow("Orb position", self.mode)
        self.shortcut = QKeySequenceEdit(QKeySequence(cfg["shortcut"]))
        self.shortcut.setMaximumSequenceLength(1)
        form.addRow("Tap to open · hold to speak", self.shortcut)
        self.fields["timezone"] = line(cfg["timezone"])
        form.addRow("Time zone", self.fields["timezone"])
        for name, desc in [("morning", "Morning briefing"), ("quiet_start", "Quiet from"), ("quiet_end", "Quiet until")]:
            w = QTimeEdit(QTime.fromString(cfg[name], "HH:mm"))
            w.setDisplayFormat("HH:mm")
            self.fields[name] = w
            form.addRow(desc, w)
        for name, desc in [("notifications", "Windows notifications"), ("briefing", "Daily briefing"),
                           ("startup", "Launch at Windows sign-in")]:
            self.check(form, name, desc)
        self.fields["startup"].setEnabled(not cfg["demo"])
        form.addRow(note("Local reminders need the PC awake and ORBIT running. Quiet hours hold alerts until the next active period."))
        voice = self.tab("Voice")
        self.check(voice, "spoken", "Read replies aloud")
        self.voice_name = QComboBox()
        self.populate_voices(cfg["voice_name"])
        voice.addRow("Offline voice", self.voice_name)
        self.voice_style = QComboBox()
        self.voice_style.addItems(list(STYLES))
        self.voice_style.setCurrentText(cfg["voice_style"])
        voice.addRow("Delivery", self.voice_style)
        self.preview = button("Preview voice", lambda: owner.say_aloud(
            PREVIEW, self.voice_name.currentData(), self.voice_style.currentText()))
        voice.addRow(self.preview)
        ready = owner.neural.ready()
        self.pack_button = button("Verify voice pack" if ready else "Get Kokoro · 192 MB", owner.download_voice)
        self.pack_button.setEnabled(not owner.installing_voice and not cfg["demo"])
        self.pack_status = note("English · runs on this PC" if ready else "Optional neural voices from GitHub")
        voice.addRow(self.pack_button, self.pack_status)
        self.check(voice, "cuda", "Try NVIDIA CUDA first, then fall back to CPU")
        voice.addRow(note("Hold the mic or shortcut. Release to review and edit, then press Enter. Audio stays in memory for up to 30 seconds of capture."))
        self.download = button("Download multilingual Whisper Base", owner.download)
        self.download.setEnabled(not owner.speech.ready() and not owner.downloading and not cfg["demo"])
        voice.addRow(self.download)
        self.progress = note("Model ready" if owner.speech.ready() else "Optional · approximately 150 MB from Hugging Face")
        voice.addRow(self.progress)
        self.check(voice, "ollama", "Use local Ollama for unfamiliar phrasing")
        self.fields["ollama"].setEnabled(not cfg["demo"])
        voice.addRow(note("Optional · requires qwen2.5:1.5b already installed on this PC. Only the current command is sent to loopback. Review each suggestion before it runs."))
        notion = self.tab("Notion")
        notion.addRow(note("Use a dedicated Tasks data source. Enable sync only after testing. All local tasks will sync both ways. See README for required property types."))
        self.token, self.source = line(secret=True), line((cfg["notion"] or {}).get("source", ""))
        notion.addRow("Connection token", self.token)
        notion.addRow("Data source ID", self.source)
        self.mapping = {}
        for name, prop in MAPPING.items():
            field = line((cfg["notion"] or {}).get("mapping", MAPPING)[name])
            self.mapping[name] = field
            notion.addRow(name.title(), field)
        self.notion_enable = button("Enable two-way sync", lambda: self.send("enable_notion", None))
        self.notion_enable.setEnabled(False)
        for field in [self.token, self.source, *self.mapping.values()]:
            field.textChanged.connect(lambda: self.notion_enable.setEnabled(False))
        notion.addRow(button("Test access · read only", self.test), self.notion_enable)
        self.notion_disconnect = button("Disconnect Notion", lambda: self.send("disconnect", "Notion"))
        self.notion_disconnect.setEnabled(bool(cfg["notion"]))
        notion.addRow(self.notion_disconnect)
        google = self.tab("Calendar")
        self.provider = QComboBox()
        self.provider.addItems(["Local planning only", "Google Calendar", "Other provider · unsupported"])
        self.provider.setCurrentIndex(1 if cfg["google"] else 0)
        google.addRow("Connected provider", self.provider)
        google.addRow(note("Google is optional. Use a desktop OAuth client. Select calendars to check and one writable calendar for approved sessions. Use Disconnect to remove access from ORBIT."))
        self.cid, self.secret = line(), line(secret=True)
        google.addRow("Client ID", self.cid)
        google.addRow("Client secret", self.secret)
        self.login = button("Sign in with Google", self.google)
        self.login.setEnabled(self.provider.currentIndex() == 1)
        self.provider.currentIndexChanged.connect(self.provider_changed)
        google.addRow(self.login)
        self.available, self.target = QListWidget(), QComboBox()
        self.available.setFixedHeight(100)
        google.addRow("Check availability", self.available)
        google.addRow("Write sessions to", self.target)
        self.enable = button("Connect selected calendars", self.connect_selected)
        self.enable.setEnabled(False)
        self.google_disconnect = button("Disconnect", lambda: self.send("disconnect", "Google"))
        self.google_disconnect.setEnabled(bool(cfg["google"]))
        google.addRow(self.enable, self.google_disconnect)
        live = self.tab("Hey Orbit")
        self.live_tab = live.parentWidget()
        title = note("Hands-free conversation")
        title.setObjectName("action")
        live.addRow(title)
        live.addRow(note("Say “Hey Orbit” and a request in one breath, or wait for the orb to light up. "
                         "Adjust how long I wait for a reply under Input. Say “go to sleep” to end the conversation."))
        self.check(live, "handsfree", "Listen for “Hey Orbit” in the background")
        live.addRow(note("While on, the selected microphone stays open, even with the panel closed. "
                         "English commands are sent to your planner automatically. Audio stays on this PC in memory. "
                         "Anyone nearby can give commands. Use the tray switch to turn the mic off."))
        spoken = QCheckBox("Read replies aloud")
        spoken.setChecked(cfg["spoken"])
        spoken.toggled.connect(self.fields["spoken"].setChecked)
        self.fields["spoken"].toggled.connect(spoken.setChecked)
        live.addRow(spoken)
        self.check(live, "extra_wake", "Double-check missed wake phrases with Whisper")
        live.addRow(note("Say “Hey Orbit” on its own, then pause. While waiting, Whisper checks short utterances "
                         "locally for the greeting only. Uses extra CPU and memory."))
        self.check(live, "natural", "Let me interrupt by talking over a reply")
        live.addRow(note("Headphones work best. If the speakers trigger interruptions, uncheck this "
                         "and say “Hey Orbit” to interrupt instead."))
        self.check(live, "chat", "Allow casual conversation with local Ollama")
        self.fields["chat"].setEnabled(not cfg["demo"])
        live.addRow(note("Uses qwen2.5:1.5b. Starts installed Ollama locally as needed. Your question and up to "
                         "three recent chat exchanges stay on this PC. Chat cannot carry out actions."))
        self.wake_button = button("Get wake model · 18 MB", owner.live.install)
        self.wake_button.setEnabled(not owner.live.installing and not cfg["demo"])
        self.wake_status = note("Wake model ready" if keyword.ready(owner.live.folder) else "One-time download from GitHub")
        live.addRow(self.wake_button, self.wake_status)
        self.wake_hint = note("")
        live.addRow(self.wake_hint)
        self.fields["handsfree"].toggled.connect(self.wake_available)
        self.wake_available()
        self.input_tab()
        if cfg["demo"]:
            for i in (2, 3):
                self.tabs.setTabEnabled(i, False)
        self.info = note("Demo · sync disabled" if cfg["demo"] else "Secrets are stored in Windows Credential Manager.")
        outer.addWidget(self.info)
        actions = QHBoxLayout()
        actions.addStretch()
        actions.addWidget(button("Close", self.reject))
        apply = button("Save preferences", self.save)
        apply.setObjectName("primary")
        actions.addWidget(apply)
        outer.addLayout(actions)

    def input_tab(self):
        form = self.tab("Input")
        title = note("Microphone & timing")
        title.setObjectName("action")
        form.addRow(title)
        form.addRow(note("Choose the microphone used for both hold-to-talk and hands-free conversation. "
                         "After plugging in a new device, restart ORBIT if it isn’t listed."))
        self.mic_choice = QComboBox()
        self.mic_choice.setMinimumContentsLength(14)
        self.mic_choice.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.mic_choice.addItem("Windows default", "")
        selected = self.owner.cfg["microphone"]
        try:
            for name in sorted(inputs(), key=lambda key: not key.endswith(" · WASAPI")):
                self.mic_choice.addItem(name, name)
        except Exception:
            pass  # Keep the typed assistant usable even with no audio subsystem.
        if self.mic_choice.findData(selected) < 0:
            self.mic_choice.addItem("Unavailable · " + selected, selected)
        self.mic_choice.setCurrentIndex(self.mic_choice.findData(selected))
        form.addRow("Microphone", self.mic_choice)
        self.check_meter = QProgressBar()
        self.check_meter.setTextVisible(False)
        self.check_meter.setAccessibleName("Microphone input level")
        self.check_meter.setFixedHeight(10)
        self.check_meter.setStyleSheet("QProgressBar {background:#2b3153; border:none; border-radius:5px;}"
                                        "QProgressBar::chunk {background:#7cebd4; border-radius:5px;}")
        self.check_meter.setValue(0)
        self.mic_job = None
        self.mic_result.connect(self.show_test)
        self.test_button = button("Test mic and wake phrase", self.mic_test)
        self.test_button.setObjectName("primary")
        self.check_message = note("Only the small wake detector runs during this 12-second check. "
                                  "Nothing is recorded, transcribed or sent to your planner.")
        form.addRow("Input level", self.check_meter)
        form.addRow(self.test_button)
        form.addRow(self.check_message)
        self.tabs.currentChanged.connect(lambda _: self.stop_mic_test())
        self.finished.connect(lambda _: self.stop_mic_test())
        self.follow = QComboBox()
        for n in (8, 12, 20, 30, 45):
            self.follow.addItem(f"{n} seconds", n)
        self.follow.setCurrentIndex(self.follow.findData(self.owner.cfg["follow_seconds"]))
        form.addRow("Time to answer", self.follow)
        self.pause_length = QComboBox()
        for n, name in [(18, "Quick · 0.6 seconds"), (24, "Balanced · 0.8 seconds"),
                        (38, "Relaxed · 1.2 seconds"), (50, "Long · 1.6 seconds")]:
            self.pause_length.addItem(name, n)
        self.pause_length.setCurrentIndex(self.pause_length.findData(self.owner.cfg["pause_frames"]))
        form.addRow("Pause to finish", self.pause_length)
        form.addRow(note("If I cut you off mid-sentence, try Relaxed. Increase Time to answer if you need "
                         "longer to think between replies."))
        form.addRow(note("Installed on this PC"))
        for name, available in [("Wake phrase", keyword.ready(self.owner.live.folder)),
                                ("Whisper dictation", self.owner.speech.ready()),
                                ("Kokoro voices", self.owner.neural.ready())]:
            form.addRow(name, note("Installed" if available else "Not installed"))
        self.ai_check = button("Check local AI", self.check_ai)
        self.ai_check.setToolTip("May start Ollama. Sends a fixed test prompt to this PC only.")
        self.ai_check.setEnabled(not self.owner.cfg["demo"])
        self.ai_hint = note("Test Ollama with a short sample prompt.")
        self.ai_result.connect(self.ai_finished)
        form.addRow(self.ai_check, self.ai_hint)

    def check_ai(self):
        self.ai_check.setEnabled(False)
        self.ai_hint.setText("Waiting for local Ollama…")

        def run():
            from .local_ai import check_chat
            try:
                self.ai_result.emit(check_chat())
            except RuntimeError:
                pass  # The settings window was closed.
        threading.Thread(target=run, daemon=True, name="Local model check").start()

    def ai_finished(self, message):
        self.ai_hint.setText(message)
        self.ai_check.setEnabled(True)

    def stop_mic_test(self):
        if self.mic_job:
            self.mic_job.stop.set()
            self.mic_job = None
            self.show_test(None, "done", "Test stopped.")

    def mic_test(self):
        d = self.owner
        if self.mic_job:
            self.stop_mic_test()
            return
        if d.recording or d.live.locked or d.live.listener:
            self.check_message.setText("Finish dictation or unlock Windows first.")
            return
        d.interrupt_voice()
        self.test_button.setText("Stop test")
        self.mic_choice.setEnabled(False)
        self.check_message.setText("Opening your microphone…")
        job = MicCheck(d.live.folder, self.mic_choice.currentData(),
                       lambda kind, value: self.mic_result.emit(job, kind, value))
        previous = d.live.previous
        self.mic_job = job
        d.live.previous = job.closed
        threading.Thread(target=job.run, args=(previous,), daemon=True, name="Input check").start()

    def show_test(self, job, kind, value):
        if job is not self.mic_job:
            return
        if kind == "level":
            self.check_meter.setValue(min(100, int((value * 9) ** .5 * 100)))
            return
        self.check_message.setText(value)
        if kind == "done":
            self.mic_job = None
            self.test_button.setText("Test mic and wake phrase")
            self.mic_choice.setEnabled(True)
            self.check_meter.setValue(0)

    def wake_available(self):
        d = self.owner
        ready = d.live.ready()
        enabled = self.fields["handsfree"]
        enabled.setEnabled((ready or enabled.isChecked()) and not d.cfg["demo"])
        self.fields["natural"].setEnabled(enabled.isChecked())
        self.fields["extra_wake"].setEnabled(enabled.isChecked())
        if keyword.ready(d.live.folder):
            self.wake_button.setText("Verify wake model")
        if not d.speech.ready():
            self.wake_hint.setText("Download Whisper Base in Voice first.")
        elif ready:
            self.wake_hint.setText("Listening pauses here in Settings. Save preferences to apply changes.")

    def populate_voices(self, choice):
        self.voice_name.clear()
        if self.owner.neural.ready():
            for key, name in VOICES.items():
                self.voice_name.addItem(f"Kokoro · {name}" + (" (recommended)" if key == "af_heart" else ""), key)
        installed = voices()
        preferred = selected_voice("female", installed)
        if preferred:
            self.voice_name.addItem(installed[preferred][0], preferred)
        self.voice_name.addItem("Windows default", "system")
        for key, (name, _) in installed.items():
            if key != preferred:
                self.voice_name.addItem(name, key)
        self.voice_name.setCurrentIndex(max(0, self.voice_name.findData(choice)))

    def tab(self, title):
        w = QWidget()
        self.tabs.addTab(w, title)
        form = QFormLayout(w)
        form.setVerticalSpacing(9)
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        return form

    def check(self, form, name, title):
        self.fields[name] = QCheckBox(title)
        self.fields[name].setChecked(self.owner.cfg[name])
        form.addRow(self.fields[name])

    def provider_changed(self, i):
        self.login.setEnabled(i == 1)
        self.enable.setEnabled(i == 1 and self.target.count() > 0)

    def send(self, job, value):
        self.info.setText("Working…")
        self.owner.submit(job, value)

    def test(self):
        self.send("test_notion", (self.token.text().strip(), self.source.text().strip(),
                                  {k: v.text().strip() for k, v in self.mapping.items()}))
        self.token.clear()

    def google(self):
        if self.cid.text().strip().endswith(".apps.googleusercontent.com") and self.secret.text():
            self.send("authorize_google", (self.cid.text().strip(), self.secret.text().strip()))
            self.secret.clear()
        else:
            self.info.setText("Enter the client ID and secret from your Desktop app.")

    def fill(self, values):
        self.target.clear()
        self.available.clear()
        for key, title, writable in values:
            item = QListWidgetItem(title)
            item.setData(Qt.UserRole, key)
            item.setCheckState(Qt.Unchecked)
            self.available.addItem(item)
            if writable:
                self.target.addItem(title, key)
        self.provider_changed(self.provider.currentIndex())
        self.info.setText("The writable calendar is always checked for availability.")

    def connect_selected(self):
        ids = [self.available.item(i).data(Qt.UserRole) for i in range(self.available.count())
               if self.available.item(i).checkState() == Qt.Checked]
        self.send("enable_google", (self.target.currentData(), ids))

    def save(self):
        cfg = self.owner.cfg
        try:
            ZoneInfo(self.fields["timezone"].text().strip())
        except (ValueError, ZoneInfoNotFoundError):
            self.info.setText("Use an IANA timezone, such as Asia/Kolkata.")
            return
        shortcut = self.shortcut.keySequence().toString(QKeySequence.PortableText)
        if shortcut != cfg["shortcut"] and not self.owner.hot.register(shortcut):
            self.owner.hot.register(cfg["shortcut"])
            self.info.setText("Shortcut unavailable. Try Ctrl+Alt with a letter or digit.")
            return
        data = dict(shortcut=shortcut, mode=self.mode.currentText(), microphone=self.mic_choice.currentData(),
                    follow_seconds=self.follow.currentData(), pause_frames=self.pause_length.currentData(),
                    voice_name=self.voice_name.currentData(), voice_style=self.voice_style.currentText())
        for key, w in self.fields.items():
            data[key] = w.isChecked() if isinstance(w, QCheckBox) else w.text().strip()
        if data["startup"] != cfg["startup"] and not cfg["demo"]:
            try:
                windows.startup(data["startup"])
            except OSError:
                self.info.setText("Windows could not change sign-in settings.")
                return
        self.send("options", data)
