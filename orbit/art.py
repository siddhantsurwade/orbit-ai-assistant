"""Resolution-independent artwork for the companion and the daily sky."""
import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QBrush, QColor, QIcon, QLinearGradient, QPainter, QPainterPath,
                           QPen, QPixmap, QRadialGradient)
from PySide6.QtWidgets import QFrame


def gradient(x, y, dx, dy, *colors):
    g = QLinearGradient(x, y, dx, dy)
    for i, color in enumerate(colors):
        g.setColorAt(i / (len(colors) - 1), QColor(color))
    return g


def glow(p, x, y, radius, color, alpha=140):
    c = QColor(color)
    g = QRadialGradient(x, y, radius)
    c.setAlpha(alpha)
    g.setColorAt(0, c)
    c.setAlpha(0)
    g.setColorAt(1, c)
    p.setPen(Qt.NoPen)
    p.setBrush(g)
    p.drawEllipse(QPointF(x, y), radius, radius)


def star(p, x, y, size, color):
    p.save()
    p.translate(x, y)
    p.scale(size, size)
    path = QPainterPath(QPointF(0, -1))
    path.quadTo(.1, -.1, .82, 0)
    path.quadTo(.1, .1, 0, 1)
    path.quadTo(-.1, .1, -.82, 0)
    path.quadTo(-.1, -.1, 0, -1)
    p.fillPath(path, QColor(color))
    p.restore()


def paint_orb(p, phase=None, hover=False, state="off"):
    """48 logical pixels. Static while armed, expressive only during interaction."""
    p.setRenderHint(QPainter.Antialiasing)
    light = {"speaking": "#ffb1e4", "thinking": "#ffda9b",
             "listening": "#8affe0", "armed": "#6efadd"}.get(state, "#9feaff")
    p.translate(24, 24)
    glow(p, 0, 0, 24, light, 220 if hover else 138)
    g = QRadialGradient(-8, -12, 36)
    for at, color in [(0, "#e0ffff"), (.16, "#81e7fe"), (.44, "#7188fd"),
                      (.68, "#523dbe"), (.84, "#302776"), (1, "#86c9fc")]:
        g.setColorAt(at, QColor(color))
    p.setBrush(g)
    p.setPen(QPen(QColor("#cdffff" if hover else "#70edff"), 1.2))
    p.drawEllipse(QRectF(-19.5, -19.5, 39, 39))
    p.setPen(Qt.NoPen)
    p.setBrush(gradient(0, -10, 0, 12, "#0e1036", "#101a44", "#273875"))
    p.drawRoundedRect(QRectF(-15, -10, 30, 22), 11, 11)
    for sign in (-1, 1):
        x = 5.7 * sign
        glow(p, x, 0, 7, light, 112)
        p.setBrush(QColor(light))
        height = 2.4 if hover else 3.8
        if phase is not None:
            height = 2.8 + 1.2 * math.sin(phase + sign)
        p.drawRoundedRect(QRectF(x - 1.75, -height, 3.5, height * 2), 1.7, 1.7)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor(light), 1.25, Qt.SolidLine, Qt.RoundCap))
    if state == "speaking":
        p.drawEllipse(QPointF(0, 4.8), 1.6, 1.4 + math.sin(phase or 0))
    else:
        p.drawArc(QRectF(-2.3, .7, 4.6, 4), 200 * 16, 140 * 16)
    p.rotate(-24)
    ring = gradient(-23, 0, 21, 0, "#80e9ff", "#fff6ff", "#e8b7ff", light)
    p.setPen(QPen(QBrush(ring), 1.55, Qt.SolidLine, Qt.RoundCap))
    p.drawArc(QRectF(-24, -6, 48, 19), 147 * 16, 239 * 16)
    x = 19 if phase is None else 18 + 2 * math.sin(phase)
    glow(p, x, -8, 6, light, 230)
    star(p, x, -8, 4.4 if state in ("armed", "listening") else 3.7, "#f8ffff")
    if state == "armed":
        p.setBrush(QColor("#6bffd8"))
        p.setPen(QPen(QColor("#192842"), 1))
        p.drawEllipse(QPointF(8, 19), 3.3, 3.3)


def icon():
    pix = QPixmap(192, 192)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.scale(4, 4)
    paint_orb(p)
    p.end()
    return QIcon(pix)


def glyph(kind, color="#c0c6e1"):
    pix = QPixmap(72, 72)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(3, 3)
    p.setPen(QPen(QColor(color), 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    if kind == "settings":
        p.drawEllipse(QPointF(12, 12), 3, 3)
        p.drawEllipse(QPointF(12, 12), 7, 7)
        p.translate(12, 12)
        for _ in range(8):
            p.drawLine(0, 7, 0, 9)
            p.rotate(45)
    elif kind == "sync":
        p.drawArc(QRectF(4, 4, 16, 16), 48 * 16, 274 * 16)
        p.drawLine(18, 3, 18, 7)
        p.drawLine(18, 7, 14, 7)
    elif kind == "collapse":
        p.drawLine(5, 12, 19, 12)
    elif kind == "day":
        p.drawRoundedRect(QRectF(3, 5, 18, 16), 3, 3)
        p.drawLine(7, 3, 7, 7)
        p.drawLine(17, 3, 17, 7)
        p.drawLine(3, 10, 21, 10)
        p.drawLine(8, 15, 11, 18)
        p.drawLine(11, 18, 16, 13)
    elif kind == "clock":
        p.drawEllipse(QPointF(12, 12), 9, 9)
        p.drawLine(12, 7, 12, 12)
        p.drawLine(12, 12, 16, 14)
    elif kind == "plus":
        p.drawRoundedRect(QRectF(3, 3, 18, 18), 5, 5)
        p.drawLine(8, 12, 16, 12)
        p.drawLine(12, 8, 12, 16)
    elif kind == "bell":
        p.drawArc(QRectF(6, 3, 12, 12), 0, 180*16)
        p.drawLine(6, 9, 6, 13)
        p.drawLine(18, 9, 18, 13)
        p.drawLine(6, 13, 4, 17)
        p.drawLine(18, 13, 20, 17)
        p.drawLine(4, 17, 20, 17)
        p.drawArc(QRectF(10, 17, 4, 4), 200*16, 140*16)
    elif kind == "mic":
        p.drawRoundedRect(QRectF(9, 3, 6, 12), 3, 3)
        p.drawArc(QRectF(5, 5, 14, 14), 180 * 16, 180 * 16)
        p.drawLine(12, 19, 12, 22)
    elif kind == "send":
        p.drawLine(12, 5, 12, 20)
        p.drawLine(5, 12, 12, 5)
        p.drawLine(19, 12, 12, 5)
    elif kind == "sound":
        for i, height in enumerate([2, 5, 8, 4, 2]):
            p.drawLine(4 + 4*i, 12 - height, 4 + 4*i, 12 + height)
    p.end()
    return QIcon(pix)


class Sky(QFrame):
    """Procedural twilight landscape drawn behind the live next-action text."""
    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(.5, .5, w - 1, h - 1), 17, 17)
        p.setClipPath(clip)
        p.fillRect(self.rect(), gradient(0, 0, 0, h, "#212554", "#5345a8", "#be7db7", "#ffc798"))
        glow(p, w-64, h-16, 80, "#ffbb98", 205)
        rng = random.Random(32)
        for _ in range(85):
            x, y = rng.uniform(w-205, w), rng.uniform(0, h * .77)
            r = rng.uniform(.3, .95)
            p.setBrush(QColor(242, 240, 255, rng.randrange(80, 242)))
            p.drawEllipse(QPointF(x, y), r, r)
        for x, y, r in [(22, 20, 2.6), (120, 32, 3.7), (88, 14, 2.1), (137, 58, 2.3)]:
            star(p, w-x, y, r, "#fff3e7")
        p.save()
        p.translate(w - 65, h * .405)
        p.rotate(-21)
        glow(p, 0, 0, 47, "#ffb4ed", 100)
        p.setPen(QPen(QColor("#a197df"), 3.5))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(QRectF(-40, -7, 80, 14))
        p.setPen(Qt.NoPen)
        p.setBrush(gradient(-7, -22, 11, 20, "#fff0c5", "#ffadbc", "#bc6dc5", "#6751ae"))
        p.drawEllipse(QPointF(), 22, 22)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor("#fdd9eb"), 3.2))
        p.drawArc(QRectF(-40, -7, 80, 14), 180*16, 180*16)
        p.setPen(QPen(QColor("#fae8ef"), .8))
        p.drawArc(QRectF(-45, -9.7, 90, 19.4), 145*16, 245*16)
        p.restore()
        for layer, color in enumerate(["#6b519a", "#423674", "#292653", "#191c39"]):
            path = QPainterPath(QPointF(w, h))
            for x in range(0, 258, 5):
                ridge = 10 * math.cos(x/24 + layer * .75) + 4 * math.sin(x/8 + layer)
                path.lineTo(w - x, h - 28 + layer * 8 - ridge - rng.random() * 5)
            path.lineTo(w - 260, h)
            p.fillPath(path, QColor(color))
        g = gradient(w-170, 0, w-46, 0, "#1b213f", "#dc22254c", "#30212449", "#00212449")
        p.fillRect(self.rect(), g)
        p.setPen(QPen(QColor("#4a4c7c"), 1))
        p.setBrush(Qt.NoBrush)
        p.drawPath(clip)
        p.end()
