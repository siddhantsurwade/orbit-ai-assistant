"""Painted orb and compact, keyboard-first command panel."""
import math
import time
from PySide6.QtCore import Qt, QTimer, Signal, QSize, QEvent
from PySide6.QtGui import QPainter, QPen, QColor, QShortcut, QKeySequence
from PySide6.QtWidgets import (QWidget, QLabel, QHBoxLayout, QVBoxLayout, QPushButton, QGridLayout,
                               QLineEdit, QScrollArea, QFrame, QSizePolicy)
from .art import Sky, glyph, icon, paint_orb
from .focus import seconds, display
from .agenda import DayReply
from .week import WeekView, WeekProposal
from .alternatives import Conflict, Options
from .recovery import Review, Progress, WorkPreview, ReviewPrompt
from .dates import clock, instant
from .replies import CardAction, ListReply, title

STYLE = """
QWidget {font: 10pt 'Segoe UI'; color: #e5e8fc;}
QDialog, QMenu, QTabWidget::pane {background: #141727;}
QFrame#shell {background:qlineargradient(x1:0,y1:0,x2:0.25,y2:1,stop:0 #171a31,stop:0.65 #101321,stop:1 #111425);
  border: 1px solid #404560; border-radius: 23px;}
QLabel#wordmark {color: #f3f5ff; font: 700 12pt 'Segoe UI'; letter-spacing: 3px;}
QLabel#muted, QLabel#deadlines {color: #b2b9d4; font: 9pt 'Segoe UI';}
QLabel#deadlines {color:#c9cee9;}
QLabel#section {font: 700 8pt 'Segoe UI'; color: #84e8ef; letter-spacing: 1.7px;}
QLabel#action {font: 600 13pt 'Segoe UI'; color: #f5f6ff;}
QPushButton, QComboBox, QTimeEdit, QLineEdit, QKeySequenceEdit, QListWidget {
 background: #20253e; border: 1px solid #383f5f; border-radius: 9px; padding: 6px 9px;}
QLineEdit {selection-background-color: #484885;}
QLineEdit:focus, QPushButton:focus, QComboBox:focus {border-color: #8adfea;}
QPushButton:hover {background: #303758; border-color: #687399;}
QPushButton:pressed {background: #3e4f74;}
QPushButton:disabled {color: #777f9b;}
QPushButton#primary {background: #88e6ec; color: #10152f; font-weight: 700; border-color: #88e6ec;}
QPushButton#primary:hover {background:#b3faff;}
QPushButton#quick {background:#1c2138; border:1px solid #343b59; border-radius:13px;
 text-align:left; padding:8px 13px; font:600 10pt 'Segoe UI'; color:#e6e9ff;}
QPushButton#quick:hover, QPushButton#quick:focus {background:#2b3054; border-color:#958bdf;}
QPushButton#quick:pressed {background:#353d66;}
QPushButton#weekDay {text-align:left; border:1px solid transparent; background:#252b47;
 color:#e3e9ff; padding:2px 7px; font:9pt 'Segoe UI'; border-radius:7px;}
QPushButton#weekDay[empty="true"] {color:#a6aecf; background:#20253d;}
QPushButton#weekDay[current="true"] {background:#1a3942;color:#98ffed;}
QPushButton#weekDay:focus, QPushButton#weekDay:hover {border-color:#97ebff; background:#344263;}
QPushButton#weekDay:pressed {background:#494e77;}
QFrame#record {background:#242a46; border-radius:9px;}
QPushButton#rowAction {background:#303756; color:#dddef6; font:9pt 'Segoe UI';
 border:1px solid #414966; border-radius:10px; padding:3px 7px;}
QPushButton#rowAction[accent="true"] {color:#90efda; background:#1e3b40; border-color:#35605f;}
QPushButton#rowAction:hover, QPushButton#rowAction:focus {background:#454f78; border-color:#8adaef;}
QPushButton#rowAction:disabled {color:#828ba8;}
QLabel#recordName {font:600 10pt 'Segoe UI'; color:#f0f3ff;}
QPushButton#tool {background: transparent; border:1px solid transparent; padding:2px;}
QPushButton#tool:hover, QPushButton#tool:focus {background:#292e4c; border-color:#495078;}
QPushButton#chip, QPushButton#wake {font: 9pt 'Segoe UI'; color:#d1d7ef; padding: 4px 8px; border-radius:13px;}
QPushButton#wake {color:#c6c8e6; background:#222641; border-color:#393f61;}
QPushButton#wake:checked {color:#86f0dc; background:#153538; border-color:#31605e;}
QPushButton#wake:hover {border-color:#9daceb;}
QPushButton#end {font: 600 9pt 'Segoe UI';color:#ffc2da; border:none; padding: 2px 5px; background:transparent;}
QPushButton#end:hover {background:#4a263d;}
QFrame#composer {background: #1a1e34; border: 1px solid #434b72; border-radius:17px;}
QLineEdit#entry {font: 11pt 'Segoe UI'; background:transparent; border:none; padding:3px 5px;}
QPushButton#send {border:none; padding:0; border-radius:12px;
 background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #a1edfc,stop:1 #9ba5ff);}
QPushButton#send:hover {background:#c7faff;}
QScrollArea, QWidget#messages {border:none; background: transparent;}
QLabel#orbit, QLabel#user {font: 10.5pt 'Segoe UI'; padding:10px 13px; border-radius:15px;}
QLabel#orbit {background:#20253b; color:#e8eaf9; border-top-left-radius:4px;}
QLabel#user {background:#393975; color:#f8f7ff; border-bottom-right-radius:4px;}
QFrame#day {background:#1d223a; border:1px solid #303858; border-radius:15px; border-top-left-radius:4px;}
QLabel#dayTitle {color:#f4f3ff; font:600 11pt 'Segoe UI';}
QLabel#when {color:#98eee3; font:600 9pt 'Segoe UI';}
QLabel#due {color:#ffc9a0; font:600 9pt 'Segoe UI';}
QLabel#reminder {color:#c8baff; font:600 9pt 'Segoe UI';}
QLabel#event {color:#eaedff; font:10pt 'Segoe UI';}
QLabel#digits {color:#f7f8ff; font:700 18pt 'Segoe UI';}
QWidget#timerTrack {background:#414a71; border-radius:2px;}
QWidget#timerProgress {background:#86efda; border-radius:2px;}
QScrollBar:vertical {background:transparent; width:4px;}
QScrollBar::handle:vertical {background:#475071; border-radius:2px; min-height:20px;}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {height:0px;}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {background:transparent;}
QMenu {padding: 6px; border: 1px solid #404666;}
QMenu::item {padding:7px 20px;}
QMenu::item:selected, QTabBar::tab:selected {background: #353659; color:#a7ebff;}
QTabBar::tab {background: #21253e; padding: 9px 13px;}
QTabWidget::pane {border:1px solid #393e61; border-radius: 9px;}
QToolTip, QComboBox QAbstractItemView {background:#1a2035;color:#deedfa;}
"""
FLOAT = Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool


class Orb(QWidget):
    clicked = Signal()
    dragged = Signal()
    menu = Signal(object)

    def __init__(self):
        super().__init__(None, FLOAT)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFixedSize(48, 48)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName("Open ORBIT assistant")
        self.setToolTip("ORBIT  ·  Open or drag to pin")
        self.phase, self.origin = None, None
        self.state = "off"
        self.timer = QTimer(interval=75)
        self.timer.timeout.connect(self.animate)

    def animate(self):
        self.phase += .45
        self.update()

    def listening(self, active):
        self.set_state("listening" if active else "off")

    def set_state(self, state):
        if state == self.state:
            return
        self.state = state
        animated = state in ("listening", "thinking", "speaking")
        self.phase = 0 if animated else None
        self.timer.start() if animated else self.timer.stop()
        self.setToolTip("ORBIT  ·  " + ("Listening for Hey Orbit" if state == "armed"
                            else state.capitalize() if animated else "Open or drag to pin"))
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        paint_orb(p, self.phase, self.underMouse() or self.hasFocus(), self.state)
        p.end()

    def enterEvent(self, event):
        self.update()

    def leaveEvent(self, event):
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.origin, self.base = e.globalPosition().toPoint(), self.pos()
        elif e.button() == Qt.RightButton:
            self.menu.emit(e.globalPosition().toPoint())

    def mouseMoveEvent(self, e):
        if self.origin is not None:
            self.move(self.base + e.globalPosition().toPoint() - self.origin)

    def mouseReleaseEvent(self, e):
        if self.origin is not None:
            dist = (self.pos() - self.base).manhattanLength()
            self.origin = None
            if dist < 5:
                self.clicked.emit()
            else:
                self.dragged.emit()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Enter, Qt.Key_Return, Qt.Key_Space, Qt.Key_Escape):
            self.clicked.emit()
        else:
            super().keyPressEvent(e)


def label(name, text=""):
    w = QLabel(text)
    w.setObjectName(name)
    w.setTextFormat(Qt.PlainText)
    w.setWordWrap(True)
    return w


def control(text, name, hint, fn=None):
    b = QPushButton(text)
    b.setObjectName(name)
    b.setToolTip(hint)
    b.setAccessibleName(hint)
    b.setCursor(Qt.PointingHandCursor)
    if fn:
        b.clicked.connect(fn)
    return b


class WorkBar(QWidget):
    """Two segments share the same scale. Empty space is unplanned work."""
    def __init__(self, amount):
        super().__init__()
        self.amount = amount
        self.setFixedHeight(6)
        self.setAccessibleName(f"{amount.worked} minutes logged, {amount.reserved} booked")

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        amt = self.amount
        scale = self.width() / max(amt.estimate, amt.worked + amt.reserved, 1)
        offset = 0
        for length, color in ((amt.worked, "#7ee7d1"), (amt.reserved, "#af99ff"),
                              (amt.available if amt.estimate else 0, "#434d70")):
            if length:
                p.setBrush(QColor(color))
                width = round(scale * length)
                p.drawRoundedRect(offset, 0, max(1, width - 2), 6, 3, 3)
                offset += width


def progress_row(task, amount, text):
    panel = QFrame(objectName="record")
    panel.setAccessibleName(text)
    panel.setToolTip(text)
    column = QVBoxLayout(panel)
    column.setContentsMargins(10, 6, 10, 7)
    column.setSpacing(4)
    top = QHBoxLayout()
    name = label("recordName")
    name.ensurePolished()
    name.setWordWrap(False)
    name.setText(name.fontMetrics().elidedText(title(task), Qt.ElideRight, 205))
    top.addWidget(name, 1)
    top.addWidget(label("muted", f"{amount.estimate} min" if amount.estimate else "No estimate"))
    column.addLayout(top)
    if amount.estimate:
        column.addWidget(WorkBar(amount))
    line = QHBoxLayout()
    line.addWidget(label("when", f"{amount.worked}m logged"))
    line.addWidget(label("reminder", f"{amount.reserved}m booked"))
    if amount.estimate:
        line.addWidget(label("muted", f"{amount.available}m to plan"))
    column.addLayout(line)
    return panel


class ListCard(QFrame):
    """A fixed-size page of local record snapshots, including duplicate names."""
    def __init__(self, reply, send):
        super().__init__(objectName="day")
        self.setFixedWidth(337)
        self.reply, self.send, self.offset = reply, send, 0
        self.layout_box = QVBoxLayout(self)
        self.layout_box.setContentsMargins(9, 9, 9, 10)
        self.layout_box.setSpacing(5)
        top = QHBoxLayout()
        self.heading = label("section")
        top.addWidget(self.heading, 1)
        self.prev = control("‹", "rowAction", "Previous three", lambda: self.page(-3))
        self.next = control("›", "rowAction", "Next three", lambda: self.page(3))
        for button in (self.prev, self.next):
            button.setFixedSize(26, 23)
            button.setVisible(len(reply.rows) > 3)
            top.addWidget(button)
        self.layout_box.addLayout(top)
        self.page(0)

    def page(self, step):
        count = len(self.reply.rows)
        self.offset = max(0, min(self.offset + step, (count-1) // 3 * 3))
        self.prev.setEnabled(self.offset > 0)
        self.next.setEnabled(self.offset + 3 < count)
        kind = "ROUTINES" if self.reply.routines else "TASKS"
        if isinstance(self.reply, Review):
            kind = "REVIEW WORK"
        if isinstance(self.reply, Progress):
            kind = "TASK PROGRESS"
        amount = str(count) if count <= 3 else f"{self.offset+1}–{min(self.offset+3, count)} / {count}"
        self.heading.setText(f"{kind}   ·   {amount}")
        while self.layout_box.count() > 1:
            item = self.layout_box.takeAt(1).widget()
            item.hide()
            item.deleteLater()
        for i in range(self.offset, min(count, self.offset + 3)):
            row = self.reply.rows[i]
            if isinstance(self.reply, Progress):
                self.layout_box.addWidget(progress_row(row, self.reply.amounts[row["id"]], self.reply.lines[i]))
                continue
            panel = QFrame(objectName="record")
            layout = QHBoxLayout(panel)
            layout.setContentsMargins(9, 7, 7, 7)
            layout.setSpacing(4)
            info = QVBoxLayout()
            info.setSpacing(1)
            name = title(row)
            line = self.reply.lines[i]
            if isinstance(self.reply, Review):
                name = f"{i + 1}. {self.reply.names[i]}"
                detail = self.reply.details[i]
                buttons = ["Missed", "Review"]
            elif self.reply.routines:
                buttons = ["Resume" if row["paused"] else "Pause", "Remove"]
                detail = line.split("\n")[0].removeprefix(name + " · ")
                if row["paused"]:
                    detail = "Paused · " + detail
            else:
                buttons = ["Reopen"] if row["status"] == "Done" else ["Focus", "Done"]
                detail = line.removeprefix(name).lstrip(", ") or "No deadline"
            for style, text in (("recordName", name), ("muted", detail)):
                field = label(style)
                field.setWordWrap(False)
                field.ensurePolished()
                field.setText(field.fontMetrics().elidedText(text, Qt.ElideRight, 163 if len(buttons) == 2 else 221))
                field.setToolTip(line)
                field.setAccessibleName(text)
                info.addWidget(field)
            layout.addLayout(info, 1)
            for op in buttons:
                def act(checked=False, command=CardAction(op, row)):
                    self.send.emit(command)
                b = control(op, "rowAction", f"{op} · {name}", act)
                b.setProperty("accent", op in ("Done", "Resume", "Reopen", "Review"))
                b.setFixedHeight(26)
                layout.addWidget(b)
            self.layout_box.addWidget(panel)


def week_card(reply, ask):
    card = QFrame(objectName="day")
    card.setAccessibleName(str(reply))
    card.setFixedWidth(337)
    layout = QVBoxLayout(card)
    layout.setContentsMargins(11, 9, 11, 10)
    layout.setSpacing(4)
    top = QHBoxLayout()
    top.addWidget(label("section", "YOUR WEEK"))
    top.addStretch()
    top.addWidget(label("muted", reply.heading))
    layout.addLayout(top)
    for date, rows in zip(reply.days, reply.items):
        detail = "  •  ".join(rows) if rows else "No plans"
        action = "agenda " + date.isoformat()
        btn = control("", "weekDay", f"{date:%A, %d %B}\n" + "\n".join(rows),
                      lambda checked=False, value=action: ask.emit(value))
        btn.setProperty("empty", not rows)
        btn.setProperty("current", date == reply.today)
        btn.setFixedHeight(24)
        btn.ensurePolished()
        summary = rows[0] if rows else "Clear"
        summary = summary.replace(" · Remind · ", " · ").replace(" (repeats)", "")
        count = f"   +{len(rows) - 1}" if len(rows) > 1 else ""
        title = f"{date:%a %d}     {summary}"
        title = btn.fontMetrics().elidedText(title, Qt.ElideRight, 288 - btn.fontMetrics().horizontalAdvance(count))
        btn.setText(title.replace("&", "&&") + count)
        btn.setAccessibleName(f"Open {date:%A, %d %B} · {detail}")
        layout.addWidget(btn)
    return card


def plan_card(reply):
    card = QFrame(objectName="day")
    card.setAccessibleName(str(reply))
    card.setFixedWidth(337)
    layout = QVBoxLayout(card)
    layout.setContentsMargins(12, 11, 12, 11)
    layout.setSpacing(6)
    layout.addWidget(label("section", "WEEKDAYS ONLY" if reply.weekdays else "WEEKLY PROPOSAL"))
    layout.addWidget(label("dayTitle", f"{len(reply.slots)} blocks  ·  {reply.minutes} minutes"))
    previous = None
    for a, b, name in reply.slots:
        if previous != a.date():
            layout.addWidget(label("reminder", f"{a:%A, %d %b}"))
            previous = a.date()
        row = QHBoxLayout()
        when = label("when", f"{clock(a)} – {clock(b)}")
        when.setFixedWidth(127)
        row.addWidget(when, 0, Qt.AlignTop)
        row.addWidget(label("event", name), 1)
        layout.addLayout(row)
    if reply.left:
        layout.addWidget(label("due", f"{reply.left} min still unscheduled"))
    layout.addWidget(label("dayTitle", "Save these blocks in ORBIT only?"))
    return card


def review_card(reply):
    card = QFrame(objectName="day")
    card.setFixedWidth(337)
    card.setAccessibleName(str(reply))
    layout = QVBoxLayout(card)
    layout.setContentsMargins(13, 11, 13, 11)
    layout.setSpacing(6)
    draft = reply.draft
    start = instant(draft.session["start"], draft.created.tzinfo)
    heading = QHBoxLayout()
    heading.addWidget(label("section", "WORK LOG"))
    heading.addStretch()
    heading.addWidget(label("muted", f"{start:%a %d %b}  ·  {clock(start)}"))
    layout.addLayout(heading)
    layout.addWidget(label("dayTitle", title(draft.task)))
    layout.addWidget(label("event", f"{draft.worked} of {draft.session['minutes']} min logged  ·  Task stays open"))
    if reply.slot:
        a, b = reply.slot
        panel = QFrame(objectName="record")
        block = QVBoxLayout(panel)
        block.setContentsMargins(10, 7, 10, 7)
        block.setSpacing(2)
        block.addWidget(label("reminder", f"New block  ·  {a:%A, %d %b}"))
        block.addWidget(label("when", f"{clock(a)} – {clock(b)}  ·  {int((b - a).total_seconds() // 60)} min"))
        layout.addWidget(panel)
        layout.addWidget(label("event", "Save this review and book the time locally?"))
    else:
        if reply.note:
            layout.addWidget(label("due", reply.note))
        layout.addWidget(label("event", "Save this review without a new booking?"))
    return card


def options_card(reply):
    card = QFrame(objectName="day")
    card.setFixedWidth(337)
    card.setAccessibleName(str(reply))
    layout = QVBoxLayout(card)
    layout.setContentsMargins(12, 11, 12, 10)
    layout.setSpacing(6)
    layout.addWidget(label("section", "OTHER TIMES"))
    layout.addWidget(label("dayTitle", f"{reply.title}  ·  {reply.slots[0][0]:%a %d %b}"))
    for i, (start, end) in enumerate(reply.slots, 1):
        panel = QFrame(objectName="record")
        row = QHBoxLayout(panel)
        row.setContentsMargins(12, 6, 12, 6)
        row.addWidget(label("reminder", f"{i:02d}"))
        row.addSpacing(7)
        row.addWidget(label("when", f"{clock(start)}  –  {clock(end)}"), 1)
        row.addWidget(label("muted", f"{int((end-start).total_seconds() // 60)} min"))
        layout.addWidget(panel)
    layout.addWidget(label("muted", reply.source + "  ·  Choose a start time below"))
    return card


def day_card(reply):
    card = QFrame(objectName="day")
    card.setAccessibleName(str(reply))
    card.setFixedWidth(330)
    layout = QVBoxLayout(card)
    layout.setContentsMargins(14, 12, 14, 13)
    layout.setSpacing(8)
    title = "FREE TIME" if reply.source else "AGENDA"
    layout.addWidget(label("section", title))
    layout.addWidget(label("dayTitle", reply.day.strftime("%A, %d %B")))
    for item in reply.rows:
        start, sep, text = item.partition(" · ")
        if not sep:
            layout.addWidget(label("event", item))
            continue
        row = QHBoxLayout()
        row.setSpacing(8)
        tint = "due" if text.startswith("Due · ") else "reminder" if text.startswith("Remind · ") else "when"
        when = label(tint, start)
        when.setFixedWidth(124)
        row.addWidget(when, 0, Qt.AlignTop)
        detail = label("event", text)
        detail.setTextInteractionFlags(Qt.TextSelectableByMouse)
        row.addWidget(detail, 1)
        layout.addLayout(row)
    if reply.source:
        layout.addWidget(label("muted", reply.source))
    return card


class Conversation(QScrollArea):
    """Bounded, selectable plain-text bubbles. Provider text never renders as HTML."""
    request = Signal(str)
    record_action = Signal(object)

    def __init__(self):
        super().__init__()
        self.setAccessibleName("Conversation")
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.content = QWidget(objectName="messages")
        self.rows = QVBoxLayout(self.content)
        self.rows.setSpacing(10)
        self.rows.setContentsMargins(0, 3, 5, 3)
        self.rows.setAlignment(Qt.AlignTop)
        self.setWidget(self.content)
        self.messages = []
        self.scroll = QTimer(self, singleShot=True, interval=10)
        self.scroll.timeout.connect(self.to_bottom)

    def to_bottom(self):
        bar = self.verticalScrollBar()
        last = self.rows.itemAt(self.rows.count() - 1)
        # A weekly plan may be taller than the conversation viewport. Begin
        # at its first block so review doesn't skip the early appointments.
        if last and last.widget().height() > self.viewport().height():
            bar.setValue(last.widget().y())
        elif last:
            # A wrapped label can inflate Qt's minimum content height. Align
            # to the actual bubble so the first row stays visible.
            bottom = last.widget().geometry().bottom() + 1 + self.rows.contentsMargins().bottom()
            bar.setValue(bottom - self.viewport().height())
        else:
            bar.setValue(bar.maximum())

    def toPlainText(self):
        return "\n".join(self.messages)

    def append(self, speaker, text):
        if len(self.messages) == 80:
            self.messages.pop(0)
            self.rows.takeAt(0).widget().deleteLater()
        self.messages.append(speaker + "   " + text)
        item = QWidget()
        row = QHBoxLayout(item)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(7)
        mine = speaker == "YOU"
        if mine:
            row.addStretch()
        else:
            avatar = QLabel()
            avatar.setPixmap(icon().pixmap(26, 26))
            row.addWidget(avatar, 0, Qt.AlignTop)
        if isinstance(text, ListReply):
            bubble = ListCard(text, self.record_action)
        elif isinstance(text, Options):
            bubble = options_card(text)
        elif isinstance(text, WorkPreview):
            bubble = review_card(text)
        elif isinstance(text, WeekView):
            bubble = week_card(text, self.request)
        elif isinstance(text, WeekProposal):
            bubble = plan_card(text)
        elif isinstance(text, DayReply) and len(text.rows) <= 10:
            bubble = day_card(text)
        else:
            bubble = label("user" if mine else "orbit", text)
            bubble.setAccessibleName(speaker + " · " + text)
            bubble.setTextInteractionFlags(Qt.TextSelectableByMouse)
            bubble.ensurePolished()
            fm = bubble.fontMetrics()
            longest = max((fm.horizontalAdvance(s) for s in text.splitlines()), default=0)
            bubble.setFixedWidth(min(330, longest + 35))
        bubble.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
        row.addWidget(bubble)
        if not mine:
            row.addStretch()
        self.rows.addWidget(item)
        self.scroll.start()


class Pulse(QWidget):
    """Animate with the orb's clock without another background timer."""
    def __init__(self, orb):
        super().__init__()
        self.orb = orb
        self.color = "#a8aeff"
        self.level = None
        orb.timer.timeout.connect(self.update)
        self.setFixedSize(9, 20)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(self.color), 2.3, Qt.SolidLine, Qt.RoundCap))
        phase = self.orb.phase
        if self.level is not None and phase is None:
            for i in range(5):
                h = 1 + round(max(0, self.level) * (7 - 2*abs(i-2)))
                p.drawLine(2 + 4*i, 10-h, 2 + 4*i, 10+h)
        elif phase is None:
            p.setBrush(QColor(self.color))
            p.drawEllipse(2, 8, 5, 5)
        else:
            for i in range(5):
                h = round((2 + 5 * abs(math.sin(phase + i))) * (1 - .17 * abs(i-2)))
                p.drawLine(2 + 4*i, 10-h, 2 + 4*i, 10+h)
        p.end()


class Panel(QWidget):
    def __init__(self, owner):
        super().__init__(None, FLOAT)
        self.owner = owner
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowTitle("ORBIT")
        self.setFixedWidth(430)
        frame = QFrame(objectName="shell")
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(frame)
        main = QVBoxLayout(frame)
        main.setContentsMargins(16, 13, 16, 11)
        main.setSpacing(10)
        header = QHBoxLayout()
        header.setSpacing(4)
        mark = QLabel()
        mark.setPixmap(icon().pixmap(35, 35))
        header.addWidget(mark)
        header.addWidget(label("wordmark", "ORBIT"))
        header.addStretch()
        self.live = control("Hey Orbit  ·  Off", "wake", "Set up or turn off the wake phrase", owner.live.toggle)
        self.live.setCheckable(True)
        self.live.setIcon(glyph("sound", "#99daff"))
        self.live.setFixedHeight(28)
        header.addWidget(self.live)
        self.week_key = QShortcut(QKeySequence("Ctrl+7"), self)
        self.week_key.activated.connect(lambda: owner.ask("show my week"))
        self.progress_key = QShortcut(QKeySequence("Ctrl+P"), self)
        self.progress_key.activated.connect(lambda: owner.ask("show my progress"))
        self.review_key = QShortcut(QKeySequence("Ctrl+R"), self)
        self.review_key.activated.connect(lambda: owner.ask("review work"))
        for kind, desc, fn in [("day", "Show my week · Ctrl+7", lambda: owner.ask("show my week")),
                               ("sync", "Sync now", lambda: owner.submit("sync")),
                               ("settings", "Settings", owner.settings), ("collapse", "Collapse · Esc", owner.collapse)]:
            b = control("", "tool", desc, fn)
            b.setFixedSize(29, 29)
            b.setIcon(glyph(kind))
            b.setIconSize(QSize(19, 19))
            header.addWidget(b)
        main.addLayout(header)
        card = Sky()
        card.setMinimumHeight(104)
        summary = QVBoxLayout(card)
        summary.setContentsMargins(16, 12, 122, 12)
        summary.setSpacing(4)
        self.section = label("section", "UP NEXT   /   TODAY")
        summary.addWidget(self.section)
        self.action = label("action", "Opening planner…")
        self.deadlines = label("deadlines")
        self.action.setMaximumHeight(45)
        self.deadlines.setMaximumHeight(55)
        summary.addWidget(self.action)
        summary.addWidget(self.deadlines)
        self.timer_row = QWidget()
        tools = QHBoxLayout(self.timer_row)
        tools.setContentsMargins(0, 0, 0, 0)
        self.countdown = label("digits")
        self.countdown.setWordWrap(False)
        self.pause = control("Pause", "chip", "Pause or resume timer", self.toggle_timer)
        stop = control("Stop", "chip", "Stop timer", lambda: self.owner.ask("stop timer"))
        count = QVBoxLayout()
        count.setSpacing(0)
        count.addWidget(self.countdown)
        self.timer_name = label("muted")
        self.timer_name.setWordWrap(False)
        count.addWidget(self.timer_name)
        tools.addLayout(count, 1)
        tools.addWidget(self.pause)
        tools.addWidget(stop)
        self.timer_row.hide()
        self.timer_data = None
        self.clock_timer = QTimer(self, interval=1000)
        self.clock_timer.timeout.connect(self.draw_timer)
        summary.addWidget(self.timer_row)
        self.track = QFrame(objectName="timerTrack")
        self.track.setFixedHeight(4)
        self.track.hide()
        self.progress = QFrame(self.track, objectName="timerProgress")
        summary.addWidget(self.track)
        main.addWidget(card)
        self.log = Conversation()
        self.log.request.connect(owner.ask)
        self.log.record_action.connect(owner.card_action)
        self.log.setMinimumHeight(90)
        main.addWidget(self.log, 1)
        self.starters = QWidget()
        grid = QGridLayout(self.starters)
        grid.setContentsMargins(0, 0, 0, 4)
        grid.setSpacing(7)
        grid.addWidget(label("section", "QUICK START"), 0, 0)
        grid.addWidget(label("muted", "Ctrl + K"), 0, 1, Qt.AlignRight)
        for i, (caption, command, symbol, tint) in enumerate([
                ("Plan my day", "plan my day", "day", "#9aefdb"),
                ("Find free time", "when am I free?", "clock", "#99cafa"),
                ("New task", "Add ", "plus", "#cbb3ff"),
                ("Remind me", "Remind me to ", "bell", "#ffbc98")]):
            b = control("  " + caption, "quick", command.strip())
            b.setFixedHeight(46)
            b.setIconSize(QSize(21, 21))
            b.setIcon(glyph(symbol, tint))
            b.clicked.connect(lambda checked=False, value=command: self.quick(value))
            grid.addWidget(b, 1 + i // 2, i % 2)
        self.starters.hide()
        main.addWidget(self.starters)
        self.quick_key = QShortcut(QKeySequence("Ctrl+K"), self)
        self.quick_key.activated.connect(lambda: self.starters.setVisible(self.starters.isHidden()))
        chips = QHBoxLayout()
        chips.setSpacing(5)
        self.chips = []
        for i in range(5):
            b = control("", "chip", "")
            b.setFixedHeight(28)
            b.clicked.connect(lambda checked=False, n=i: self.trigger(n))
            chips.addWidget(b)
            self.chips.append(b)
        self.suggestions(False)
        main.addLayout(chips)
        composer = QFrame(objectName="composer")
        inputs = QHBoxLayout(composer)
        inputs.setContentsMargins(8, 6, 6, 6)
        inputs.setSpacing(4)
        self.entry = QLineEdit(placeholderText="Ask Orbit or make a plan…", objectName="entry")
        self.entry.setMaxLength(600)
        self.entry.setAccessibleName("Type a command")
        self.entry.setToolTip("Up and Down recall recent commands for editing. Press Enter to send.")
        self.history = []
        self.recalled = 0
        self.draft = ""
        self.entry.installEventFilter(self)
        self.entry.textEdited.connect(self.edited)
        self.entry.returnPressed.connect(owner.send_text)
        self.mic = control("Mic", "tool", "Hold to speak")
        self.mic.setIcon(glyph("mic", "#aebaff"))
        self.mic.setFixedWidth(63)
        self.mic.pressed.connect(owner.listen)
        self.mic.released.connect(owner.stop_listening)
        inputs.addWidget(self.entry, 1)
        inputs.addWidget(self.mic)
        submit = control("", "send", "Send command", owner.send_text)
        submit.setIcon(glyph("send", "#121633"))
        submit.setIconSize(QSize(22, 22))
        for w in (self.entry, self.mic, submit):
            w.setFixedHeight(38)
        submit.setFixedWidth(38)
        inputs.addWidget(submit)
        main.addWidget(composer)
        footer = QHBoxLayout()
        footer.setContentsMargins(5, 0, 5, 0)
        footer.setSpacing(6)
        self.light = Pulse(owner.orb)
        footer.addWidget(self.light)
        self.status = label("muted", "Starting locally…")
        self.status.setMaximumHeight(42)
        footer.addWidget(self.status, 1)
        self.talk = control("Start chat", "chip", "Start a voice conversation without the wake phrase", owner.live.talk)
        self.talk.setFixedHeight(28)
        self.talk.hide()
        footer.addWidget(self.talk)
        self.end = control("End chat", "end", "End conversation", owner.live.end)
        self.end.setFixedHeight(22)
        self.end.hide()
        footer.addWidget(self.end)
        self.sync = label("muted", "Local only")
        footer.addWidget(self.sync)
        main.addLayout(footer)
        self.resize(430, 572)

    def edited(self):
        self.recalled = 0

    def quick(self, value):
        if value.endswith(" "):
            self.starters.hide()
            self.entry.setFocus()
            if not self.entry.text():
                self.entry.setText(value)
                self.recalled = 0
        else:
            self.owner.ask(value)

    def eventFilter(self, obj, event):
        if (obj is getattr(self, "entry", None) and event.type() == QEvent.KeyPress
                and event.key() in (Qt.Key_Up, Qt.Key_Down) and not event.modifiers() and self.history):
            if not self.recalled:
                self.draft = self.entry.text()
            move = 1 if event.key() == Qt.Key_Up else -1
            self.recalled = max(0, min(self.recalled + move, len(self.history)))
            self.entry.setText(self.history[-self.recalled] if self.recalled else self.draft)
            self.entry.setCursorPosition(len(self.entry.text()))
            return True
        return super().eventFilter(obj, event)

    def trigger(self, index):
        command = self.actions[index][1]
        if command:
            self.quick(command)
        else:
            self.suggestions(False)
            self.entry.setFocus()

    def suggestions(self, confirm, reply=""):
        self.confirming = confirm
        back = ("Back", "")
        today = ("Today", "agenda today")
        review = ("Review work", "review work")
        progress = ("Progress", "show my progress")
        if confirm:
            self.actions = [("Yes", "yes"), ("No", "no"), ("Repeat", "say that again")]
            if isinstance(reply, WeekProposal):
                self.actions = self.actions[:2] + [("After 4 PM", "after 4 PM instead"),
                    ("All days", "include weekends") if reply.weekdays else ("Weekdays", "weekdays only")]
            elif isinstance(reply, WorkPreview) and reply.draft.worked < reply.draft.session["minutes"]:
                self.actions = self.actions[:2] + [("Tomorrow", "tomorrow"), ("Log only", "log only")]
        elif isinstance(reply, Conflict):
            self.actions = [("Find time", "find another time"), ("Earlier", "earlier"), ("Later", "later"),
                            ("Cancel", "cancel")]
        elif isinstance(reply, Options):
            self.actions = [(clock(a), f"option {i}") for i, (a, _) in enumerate(reply.slots, 1)]
            self.actions += [("Tomorrow", "tomorrow"), ("Cancel", "cancel")]
        elif isinstance(reply, Progress):
            self.actions = [review, ("Plan week", "plan my week"), ("Tasks", "list tasks"), back]
        elif isinstance(reply, ReviewPrompt) or (isinstance(reply, Review) and len(reply.rows) == 1):
            self.actions = [("All done", "I did it"), ("Partial", "I did "), ("Missed it", "I missed it"), progress, back]
        elif isinstance(reply, Review) or reply.startswith("No local work sessions"):
            self.actions = [progress, ("Refresh", "review work"), ("Plan day", "plan my day"), back]
        elif reply.endswith("Say undo to reverse this review."):
            self.actions = [progress, review, ("Undo", "undo"), back]
        elif reply.startswith("Overdue · ") and "\nMissed reminders · " in reply:
            self.actions = [review, progress]
            if "\nMissed reminders · none" not in reply:
                self.actions.append(("Snooze 10m", "snooze for 10 minutes"))
            self.actions.append(back)
        elif isinstance(reply, WeekView):
            other = ("This week", "show this week") if reply.period == "next week" else ("Next week", "show next week")
            self.actions = [("Plan week", "plan " + reply.period), other, ("Routines", "list routines"), back]
        elif reply.startswith(("My routines\n", "No routines yet.", "Repeating reminder saved locally.")):
            self.actions = [("New routine", "Remind me every day at "), ("Refresh", "list routines"),
                            ("Week", "show my week"), back]
        elif isinstance(reply, ListReply):
            self.actions = [("Add", "Add "), progress, ("Completed", "show completed"),
                            ("Plan day", "plan my day"), back]
        elif isinstance(reply, DayReply):
            switch = ("Agenda", "agenda ") if reply.source else ("Free time", "free time ")
            self.actions = [today, ("Tomorrow", "agenda tomorrow"), (switch[0], switch[1] + reply.day.isoformat()),
                            ("Plan day", "plan " + reply.day.isoformat()), back]
        elif reply.startswith(("Reminder · ", "Missed ")) or (
                "\nMissed reminders · " in reply and not reply.endswith("reminders · none")):
            self.actions = [("Snooze 10m", "snooze for 10 minutes"), ("30m", "snooze for 30 minutes"),
                            ("Missed", "missed"), back]
        elif reply.startswith("Focus finished · "):
            self.actions = [("Break 5m", "take a break"), ("My focus", "focus stats"), today, back]
        elif reply.endswith("Say undo to remove this plan."):
            self.actions = [("Sessions", "list sessions"), ("Undo plan", "undo"), today, back]
        else:
            self.actions = [today, ("Tasks", "list tasks"), ("Focus", "start focus"),
                            ("Missed", "missed"), ("Done", "mark that done")]
        for i, b in enumerate(self.chips):
            b.setVisible(i < len(self.actions))
            if i < len(self.actions):
                name, command = self.actions[i]
                b.setText(name)
                b.setToolTip(command or "Back to shortcuts")
                b.setAccessibleName(command or "Back to shortcuts")

    def show_timer(self, data):
        self.timer_data = data
        self.timer_row.setVisible(bool(data))
        self.track.setVisible(bool(data))
        self.deadlines.setVisible(not data)
        self.action.setVisible(not data)
        self.section.setText("UP NEXT   /   TODAY" if not data else
                             data["kind"].upper() + ("   /   PAUSED" if not data["end"] else "   /   RUNNING"))
        self.draw_timer()

    def toggle_timer(self):
        if self.timer_data:
            self.owner.ask("pause timer" if self.timer_data["end"] else "resume timer")

    def draw_timer(self):
        t = self.timer_data
        if not t or not self.isVisible():
            self.clock_timer.stop()
            return
        left = seconds(t, time.time())
        self.countdown.setText(display(left))
        self.timer_name.setText(self.timer_name.fontMetrics().elidedText(t["name"], Qt.ElideRight, 112))
        self.timer_name.setToolTip(t["name"])
        filled = round(self.track.width() * min(1, left / t["total"]))
        self.progress.setGeometry(0, 0, filled, 4)
        self.pause.setText("Pause" if t["end"] else "Resume")
        if t["end"] and left:
            if not self.clock_timer.isActive():
                self.clock_timer.start()
        else:
            self.clock_timer.stop()

    def showEvent(self, event):
        super().showEvent(event)
        self.draw_timer()

    def hideEvent(self, event):
        self.clock_timer.stop()
        super().hideEvent(event)

    def set_state(self, state, active, sync):
        self.live.setChecked(state in ("armed", "listening", "thinking", "starting") or
                             self.owner.live.listener is not None)
        self.sync.setText(sync)
        self.sync.setToolTip(sync)
        self.sync.setMaximumWidth(125)
        self.sync.setMaximumHeight(36)
        color, title = {
            "armed": ("#70eed5", "Say “Hey Orbit”"),
            "listening": ("#73efde", "Listening…"),
            "thinking": ("#ffd197", "Working on it…"),
            "speaking": ("#ffacd9", "Speaking…"),
            "starting": ("#beaafc", "Starting microphone…"),
            "missing": ("#ffd399", "Get the voice models in Settings"),
            "error": ("#ffa4ab", "Microphone paused"),
        }.get(state, ("#a8aeff", "Hold Mic to talk"))
        self.light.color = color
        self.light.level = 0 if state == "armed" else None
        self.light.setFixedWidth(21 if self.owner.orb.phase is not None or state == "armed" else 9)
        self.light.update()
        self.status.setText(title)
        self.talk.setVisible(state == "armed")
        show_end = active or state in ("speaking", "thinking")
        if self.end.isHidden() == show_end:
            self.log.scroll.start()
        self.end.setVisible(show_end)
        self.end.setText("End chat" if active else "Cancel" if state == "thinking" else "Stop voice")
        self.end.setToolTip(self.end.text())
        self.end.setAccessibleName(self.end.text())

    def meter(self, peak):
        """A small input meter distinguishes silence from a missed keyword."""
        level = round(min(1., math.sqrt(max(0., peak) * 9)), 1)
        if self.light.level != level:
            self.light.level = level
            self.light.update()
        message = "Mic silent · check input" if peak < 0 else "Say “Hey Orbit”"
        if self.status.text() != message:
            self.status.setText(message)

    def say(self, speaker, text, notice=False):
        self.starters.hide()
        self.log.append(speaker, text)
        if speaker == "YOU":
            if not self.history or self.history[-1] != text:
                self.history.append(text)
                del self.history[:-12]
            self.recalled = 0
        elif not notice or not self.confirming:
            self.suggestions(text.endswith("Reply yes or no."), text)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.owner.collapse()
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event):
        self.owner.collapse()
        event.ignore()
