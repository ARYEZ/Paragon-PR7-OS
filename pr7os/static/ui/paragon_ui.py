"""The family's window for PR7-OS's own apps (PR7-SS Settings, PR7-SW Software): PR7-OS's theme (OBSIDIAN / AURORA, the
family's finish followed every 2 s), Bebas Neue unless you chose Inter, and the parts the mock-ups showed: a sidebar
with sections and a search, cards, painted switches / sliders / level meters / signal bars, chips, pictures.

Installed next to theme.py (pr7os/theme.py) in /usr/share/paragon/ui; in the repository it finds pr7os.theme."""
from __future__ import annotations

import os
import sys
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen
from PySide6.QtWidgets import (QApplication, QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea,
                               QStackedWidget, QVBoxLayout, QWidget)

try:
    import theme                                     # /usr/share/paragon/ui/theme.py
except ImportError:                                  # the repository: pr7os/theme.py
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
    from pr7os import theme


def config_home() -> str:
    return os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")


def family_finish() -> str:
    """The family's finish (the file every Paragon app on Linux reads and writes)."""
    path = os.environ.get("PARAGON_FAMILY_FILE") or os.path.join(config_home(), "paragon", "family-finish")
    try:
        with open(path, encoding="utf-8") as fh:
            v = fh.read().strip().lower()
    except OSError:
        v = ""
    return v if v in ("obsidian", "aurora") else "obsidian"


def font_name() -> str:
    try:
        with open(os.path.join(config_home(), "paragon", "font"), encoding="utf-8") as fh:
            return "Inter" if fh.read().strip().lower() == "inter" else "Bebas Neue"
    except OSError:
        return "Bebas Neue"


FONT = font_name()
BIG = FONT == "Bebas Neue"                           # Bebas Neue is drawn a size up (tall and condensed)


def px(n: int) -> int:
    return n if BIG else max(9, round(n * 0.82))


def stylesheet() -> str:
    t = theme
    return t.stylesheet() + f"""
        QWidget {{ font-family: '{FONT}'; font-size: {px(15)}px; letter-spacing: 0.5px; }}
        QLabel[role="page"] {{ font-size: {px(34)}px; color: {t.TEXT}; letter-spacing: 1px; }}
        QLabel[role="section"] {{ font-size: {px(14)}px; color: {t.TEXT_DIM}; letter-spacing: 2px; }}
        QLabel[role="dim"] {{ color: {t.TEXT_DIM}; }}
        QLabel[role="warn"] {{ color: {t.LED_ORANGE}; }}
        QLabel[role="big"] {{ font-size: {px(19)}px; color: {t.TEXT}; }}
        QFrame[role="card"] {{ background: {t.WIDGET}; border: 1px solid {t.PANEL_EDGE}; border-radius: 12px; }}
        QFrame[role="card"] QLabel {{ background: transparent; border: none; }}
        QFrame[role="side"] {{ background: {t.DOCK_TOP}; border-right: 1px solid {t.PANEL_EDGE}; }}
        QPushButton {{ padding: 7px 18px; border-radius: 8px; font-size: {px(15)}px; }}
        QPushButton[kind="primary"] {{ background: {t.qss_gradient()}; color: white; border: none; }}
        QPushButton:disabled {{ color: {t.TEXT_DIM}; }}
        QComboBox {{ min-width: 150px; padding: 5px 10px; font-size: {px(15)}px; }}
        QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: none; }}
    """


def apply_finish(app: QApplication, finish: str) -> None:
    theme.set_finish(finish)
    app.setPalette(theme.palette())
    app.setStyleSheet(stylesheet())
    for w in app.allWidgets():
        w.update()


def start_app(argv: list[str], name: str) -> QApplication:
    app = QApplication.instance() or QApplication(argv[:1])
    app.setApplicationName(name)
    app.setOrganizationName("Paragon")
    app.setDesktopFileName(name.lower())
    theme.load_fonts()
    app.setFont(QFont(FONT, px(13)))
    apply_finish(app, family_finish())
    follow = QTimer(app)                             # one finish for the family: another app's switch, followed
    follow.timeout.connect(lambda: theme.FINISH != family_finish() and apply_finish(app, family_finish()))
    follow.start(2000)
    app._paragon_follow = follow
    return app


# ------------------------------------------------------------------ painted parts
class Switch(QWidget):
    toggled = Signal(bool)

    def __init__(self, on: bool = False):
        super().__init__()
        self.on = on
        self.setFixedSize(48, 26)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_on(self, on: bool, quiet: bool = True) -> None:
        self.on = bool(on)
        self.update()
        if not quiet:
            self.toggled.emit(self.on)

    def mousePressEvent(self, e):
        if self.isEnabled():
            self.set_on(not self.on, quiet=False)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not self.isEnabled():
            p.setOpacity(.45)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(theme.family_gradient(0, 0, 48, 0) if self.on else QColor(theme.PANEL_EDGE))
        p.drawRoundedRect(QRectF(1, 1, 46, 24), 12, 12)
        p.setBrush(QColor(theme.ON_DARK))
        p.drawEllipse(QPointF(35 if self.on else 13, 13), 9, 9)


class Slider(QWidget):
    """0..1; `moved` while dragging, `released` at the end (when a change is worth applying)."""
    moved = Signal(float)
    released = Signal(float)

    def __init__(self, value: float = .5, width: int = 260):
        super().__init__()
        self.value = value
        self.setFixedSize(width, 22)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_value(self, v: float) -> None:
        self.value = min(1.0, max(0.0, v))
        self.update()

    def _at(self, x: float) -> float:
        return min(1.0, max(0.0, (x - 10) / max(1, self.width() - 20)))

    def mousePressEvent(self, e):
        self.set_value(self._at(e.position().x()))
        self.moved.emit(self.value)

    def mouseMoveEvent(self, e):
        self.mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        self.released.emit(self.value)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w = self.width() - 20
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(theme.PANEL_EDGE))
        p.drawRoundedRect(QRectF(10, 9, w, 4), 2, 2)
        p.setBrush(theme.family_gradient(10, 0, 10 + w, 0))
        p.drawRoundedRect(QRectF(10, 9, w * self.value, 4), 2, 2)
        p.setBrush(QColor(theme.ON_DARK))
        p.setPen(QPen(QColor(theme.ACCENT), 2))
        p.drawEllipse(QPointF(10 + w * self.value, 11), 8, 8)


class Meter(QWidget):
    def __init__(self, level: float = 0, width: int = 260):
        super().__init__()
        self.level = level
        self.setFixedSize(width, 8)

    def set_level(self, v: float) -> None:
        self.level = min(1.0, max(0.0, v))
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        n, gap = 32, 2
        seg = (self.width() - gap * (n - 1)) / n
        for i in range(n):
            lit = i / n < self.level
            col = QColor(theme.LED_ORANGE if i > n * .8 else theme.ACCENT) if lit else QColor(theme.PANEL_EDGE)
            p.fillRect(QRectF(i * (seg + gap), 0, seg, 8), col)


class SignalBars(QWidget):
    def __init__(self, bars: int = 3, lock: bool = True, light: bool = False):
        super().__init__()
        self.bars, self.lock, self.light = bars, lock, light
        self.setFixedSize(40, 20)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        on = QColor("white") if self.light else QColor(theme.TEXT)
        for i in range(4):
            h = 5 + i * 4
            p.fillRect(QRectF(i * 6, 20 - h, 4, h), on if i < self.bars else QColor(theme.PANEL_EDGE))
        if self.lock:
            p.setPen(QPen(QColor(theme.TEXT_DIM), 1.6))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawArc(QRectF(29, 4, 8, 9), 0, 180 * 16)
            p.fillRect(QRectF(28, 9, 10, 9), QColor(theme.TEXT_DIM))


class Pic(QWidget):
    def __init__(self, img: QImage | None, size: int):
        super().__init__()
        self.img = img
        self.setFixedSize(size, size)

    def set_image(self, img: QImage | None) -> None:
        self.img = img
        self.update()

    def paintEvent(self, e):
        if self.img is None or self.img.isNull():
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.drawImage(QRectF(self.rect()), self.img)


class Chip(QLabel):
    def __init__(self, text: str, warm: bool = False):
        super().__init__(text)
        self.setStyleSheet(f"padding: 2px 8px; border-radius: 6px; font-size: {px(12)}px; letter-spacing: 1px;"
                           f"color: {'white' if warm else theme.TEXT_DIM};"
                           f"background: {theme.qss_gradient(theme.DIM) if warm else 'transparent'};"
                           f"border: 1px solid {theme.ACCENT if warm else theme.PANEL_EDGE};")
        self.setFixedHeight(22)


class Dot(QWidget):
    """The round choice mark (a radio row's)."""
    clicked = Signal()

    def __init__(self, on: bool = False):
        super().__init__()
        self.on = on
        self.setFixedSize(20, 20)

    def mousePressEvent(self, e):
        self.clicked.emit()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor(theme.ACCENT if self.on else theme.PANEL_EDGE), 2))
        p.setBrush(theme.family_gradient(0, 0, 20, 0) if self.on else Qt.BrushStyle.NoBrush)
        p.drawEllipse(QRectF(2, 2, 16, 16))


# ------------------------------------------------------------------ text and cards
def label(text: str, role: str | None = None, wrap: bool = False) -> QLabel:
    lab = QLabel(text)
    if role:
        lab.setProperty("role", role)
    lab.setWordWrap(wrap)
    return lab


def shrinkable(w: QWidget) -> QWidget:
    """A widget that takes the width it's given instead of asking for its whole text's (tiles side by side)."""
    from PySide6.QtWidgets import QSizePolicy
    w.setSizePolicy(QSizePolicy.Policy.Ignored, w.sizePolicy().verticalPolicy())
    w.setMinimumWidth(40)
    return w


def button(text: str, primary: bool = False, slot=None) -> QPushButton:
    b = QPushButton(text)
    if primary:
        b.setProperty("kind", "primary")
    if slot is not None:
        b.clicked.connect(lambda _=False: slot())
    return b


class Card(QFrame):
    """A card: a title row (with something on its right), then rows of a label and widgets / text."""

    def __init__(self, title: str | None = None, right: QWidget | None = None):
        super().__init__()
        self.setProperty("role", "card")
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(20, 16, 20, 16)
        self.lay.setSpacing(12)
        self.title = None
        if title:
            head = QHBoxLayout()
            self.title = label(title, "big")
            head.addWidget(self.title)
            head.addStretch(1)
            if right is not None:
                head.addWidget(right)
            self.lay.addLayout(head)

    def row(self, name: str, *widgets) -> list[QWidget]:
        h = QHBoxLayout()
        lab = label(name)
        lab.setMinimumWidth(150)
        h.addWidget(lab)
        h.addStretch(1)
        made = []
        for w in widgets:
            w = label(w, "dim") if isinstance(w, str) else w
            h.addWidget(w)
            made.append(w)
        self.lay.addLayout(h)
        return made

    def add(self, w):
        if isinstance(w, QWidget):
            self.lay.addWidget(w)
        else:
            self.lay.addLayout(w)
        return w

    def clear(self) -> None:
        """Everything below the title row (cards that list things are refilled)."""
        start = 1 if self.title is not None else 0
        while self.lay.count() > start:
            item = self.lay.takeAt(start)
            _drop(item)


def _drop(item) -> None:
    w = item.widget()
    if w is not None:
        w.hide()
        w.setParent(None)
        w.deleteLater()
    elif item.layout() is not None:
        while item.layout().count():
            _drop(item.layout().takeAt(0))


def pair(a: QWidget, b: QWidget) -> QHBoxLayout:
    h = QHBoxLayout()
    h.setSpacing(14)
    h.addWidget(a, 1)
    h.addWidget(b, 1)
    return h


class Page(QScrollArea):
    """A page: its title, a line under it, then whatever it adds; scrolls when the window is small."""

    def __init__(self, title: str, sub: str = ""):
        super().__init__()
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)   # pages fit the width, never scroll sideways
        inner = QWidget()
        self.setWidget(inner)
        self.lay = QVBoxLayout(inner)
        self.lay.setContentsMargins(36, 26, 36, 22)
        self.lay.setSpacing(14)
        self.title = label(title, "page")
        self.sub = label(sub, "dim", wrap=True)
        self.lay.addWidget(self.title)
        if sub:
            self.lay.addWidget(self.sub)
        self._end = None

    def add(self, w):
        if isinstance(w, QWidget):
            self.lay.addWidget(w)
        else:
            self.lay.addLayout(w)
        return w

    def finish(self, buttons: list[QPushButton] = ()) -> None:
        self.lay.addStretch(1)
        if buttons:
            row = QHBoxLayout()
            row.addStretch(1)
            for b in buttons:
                row.addWidget(b)
            self.lay.addLayout(row)

    def refresh(self) -> None:                       # pages read the system again when they're shown
        pass


# ------------------------------------------------------------------ the window: mark, sidebar, pages
class SideItem(QWidget):
    clicked = Signal(str)

    def __init__(self, key: str, text: str, outside: bool = False):
        super().__init__()
        self.key, self.text, self.outside, self.chosen = key, text, outside, False
        self.setFixedHeight(32)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_text(self, text: str) -> None:
        self.text = text
        self.update()

    def mousePressEvent(self, e):
        self.clicked.emit(self.key)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(10, 2, -10, -2)
        if self.chosen:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(theme.family_gradient(r.left(), 0, r.right(), 0, theme.NEON))
            p.drawRoundedRect(r, 7, 7)
        p.setPen(QColor("white" if self.chosen else theme.TEXT))
        p.setFont(QFont(FONT, px(12)))
        p.drawText(r.adjusted(14, 0, 0, 0), Qt.AlignmentFlag.AlignVCenter, self.text)
        if self.outside:                              # opens another program (Plasma's own page)
            p.setPen(QPen(QColor(theme.TEXT_DIM), 1.5))
            x, y = r.right() - 18, r.center().y()
            p.drawLine(QPointF(x, y + 5), QPointF(x + 9, y - 4))
            p.drawLine(QPointF(x + 3, y - 4), QPointF(x + 9, y - 4))
            p.drawLine(QPointF(x + 9, y - 4), QPointF(x + 9, y + 2))


class Mark(QWidget):
    def __init__(self, icon: QImage, name: str, what: str):
        super().__init__()
        self.icon, self.name, self.what = icon, name, what
        self.setFixedHeight(64)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        if not self.icon.isNull():
            p.drawImage(QRectF(18, 10, 44, 44), self.icon)
        p.setPen(QColor(theme.TEXT))
        p.setFont(QFont(FONT, px(20)))
        p.drawText(QRectF(72, 8, 200, 28), Qt.AlignmentFlag.AlignVCenter, self.name)
        p.setPen(QColor(theme.TEXT_DIM))
        p.setFont(QFont(FONT, px(11)))
        p.drawText(QRectF(72, 32, 200, 20), Qt.AlignmentFlag.AlignVCenter, self.what)


def icon(name: str) -> QImage:
    """An installed app icon (hicolor 256), else the repository's copy for tests."""
    for p in (f"/usr/share/icons/hicolor/256x256/apps/{name}.png",
              str(Path(__file__).resolve().parent / f"{name}.png")):
        if os.path.exists(p):
            return QImage(p)
    return QImage()


class AppWindow(QWidget):
    """Sidebar (sections of items; an item is a page here, or `outside` = something started) + the pages."""
    started = Signal(list)                           # what an outside item starts (tests watch it)

    def __init__(self, mark: Mark, search_hint: str):
        super().__init__()
        self.resize(1280, 820)
        self.setAutoFillBackground(True)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.side = QFrame()
        self.side.setProperty("role", "side")
        self.side.setFixedWidth(272)
        self.side_lay = QVBoxLayout(self.side)
        self.side_lay.setContentsMargins(0, 8, 0, 12)
        self.side_lay.setSpacing(0)
        self.side_lay.addWidget(mark)
        self.search = QLineEdit()
        self.search.setPlaceholderText(search_hint)
        box = QHBoxLayout()
        box.setContentsMargins(16, 4, 16, 10)
        box.addWidget(self.search)
        self.side_lay.addLayout(box)
        self.side_body = QVBoxLayout()
        self.side_body.setSpacing(0)
        self.side_lay.addLayout(self.side_body)
        self.side_lay.addStretch(1)
        lay.addWidget(self.side)
        self.stack = QStackedWidget()
        lay.addWidget(self.stack, 1)
        self.items: dict[str, SideItem] = {}
        self.pages: dict[str, QWidget] = {}
        self.outside: dict[str, list[str]] = {}
        self.words: dict[str, str] = {}
        self.sections: list[tuple[QLabel, list[str]]] = []
        self.current = ""
        self.search.textChanged.connect(self.filter)

    def section(self, title: str, entries: list[tuple]) -> None:
        """entries: (key, text, page or command list, search words)."""
        lab = label(title, "section")
        lab.setContentsMargins(24, 12, 0, 4)
        self.side_body.addWidget(lab)
        keys = []
        for key, text, target, *words in entries:
            item = SideItem(key, text, outside=isinstance(target, list))
            item.clicked.connect(self.choose)
            self.side_body.addWidget(item)
            self.items[key] = item
            self.words[key] = (text + " " + (words[0] if words else "")).casefold()
            if isinstance(target, list):
                self.outside[key] = target
            else:
                self.pages[key] = target
                self.stack.addWidget(target)
            keys.append(key)
        self.sections.append((lab, keys))

    def filter(self, text: str) -> None:
        """The sidebar keeps the items whose name or words have every typed word."""
        want = text.casefold().split()
        for lab, keys in self.sections:
            shown = 0
            for k in keys:
                ok = all(w in self.words[k] for w in want)
                self.items[k].setVisible(ok)
                shown += ok
            lab.setVisible(bool(shown))
        if want:
            first = next((k for _, keys in self.sections for k in keys
                          if self.items[k].isVisible() and k in self.pages), None)
            if first and first != self.current:
                self.choose(first)

    def choose(self, key: str) -> None:
        if key in self.outside:
            self.start(self.outside[key])
            return
        self.current = key
        for k, it in self.items.items():
            it.chosen = k == key
            it.update()
        page = self.pages[key]
        self.stack.setCurrentWidget(page)
        if hasattr(page, "refresh"):
            page.refresh()

    def start(self, cmd: list[str]) -> None:
        """Start a program on its own (tests replace it)."""
        self.started.emit(cmd)
        from PySide6.QtCore import QProcess
        QProcess.startDetached(cmd[0], cmd[1:])


# ------------------------------------------------------------------ slow work off the window's thread
from PySide6.QtCore import QObject  # noqa: E402

SYNC = False                                         # tests: run work inline


class _Bridge(QObject):
    done = Signal(object, object)                    # (callback, result) arrives on the window's thread

    def __init__(self):
        super().__init__()
        self.done.connect(lambda cb, result: cb(result), Qt.ConnectionType.QueuedConnection)


_bridge: _Bridge | None = None


def background(work, then=None) -> None:
    """Run work() on a thread; then(result) on the window's thread. An exception becomes the result."""
    global _bridge
    if SYNC:
        try:
            result = work()
        except Exception as e:  # noqa: BLE001 - shown by the page
            result = e
        if then is not None:
            then(result)
        return
    if _bridge is None:
        _bridge = _Bridge()
    import threading

    def go():
        try:
            result = work()
        except Exception as e:  # noqa: BLE001
            result = e
        if then is not None:
            _bridge.done.emit(then, result)
    threading.Thread(target=go, daemon=True).start()
