"""Paragon PR7-SS: the family's settings for PR7-OS (PySide6 from the apps' environment), as the approved mock-up shows.

    THIS PC     DEFAULT APPS (what opens what), DISPLAY (screens as they sit, resolution / refresh / size / rotation / HDR / main screen, kept only when
                you say so within 15 s; NIGHT LIGHT), SOUND (outputs and inputs with volume and live level bars),
                NETWORK (Wi-Fi, cable, hotspot, airplane mode, the firewall, Tailscale), BLUETOOTH, POWER, USERS, UPDATES
    PARAGON     APPEARANCE (the family's finish, the font), REMOTE ACCESS (SSH, remote desktop, its account, anywhere),
                BACKUPS AND DRIVES
    MORE        Plasma's own pages (kcmshell6), and all of Plasma's settings

    pr7-ss [PAGE]        opens on a page (display, sound, network, bluetooth, power, users, updates, appearance, remote,
                         backups); a second start brings the open window forward on that page
    pr7-ss --selftest OUT.json   every page built offscreen from this PC's real answers (CI)

Reads go through `Window.query` and changes through `Window.configure` (both subprocess.run's shape); tests replace them,
`Window.start` (what's started) and `Window.ask` (questions)."""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
for extra in (HERE, HERE.parent / "ui", HERE.parent / "welcome", HERE.parent / "update", HERE.parent / "updater",
              Path("/usr/share/paragon/ui"), Path("/usr/share/paragon/welcome"), Path("/usr/share/paragon/update")):
    if extra.is_dir() and str(extra) not in sys.path:
        sys.path.append(str(extra))

import paragon_ui as ui  # noqa: E402
import ss_core as core  # noqa: E402
import welcome as wl  # noqa: E402

from PySide6.QtCore import QPointF, QProcess, QRectF, Qt, QTimer  # noqa: E402
from PySide6.QtGui import QColor, QFont, QPainter, QPen  # noqa: E402
from PySide6.QtWidgets import (QComboBox, QGridLayout, QHBoxLayout, QInputDialog, QLabel, QLineEdit,  # noqa: E402
                               QPushButton, QVBoxLayout, QWidget)

theme = ui.theme
PLASMA = [("keyboard", "KEYBOARD", ["kcmshell6", "kcm_keyboard"], "layout keys typing"),
          ("mouse", "MOUSE AND TOUCHPAD", ["kcmshell6", "kcm_mouse"], "pointer speed touchpad"),
          ("shortcuts", "SHORTCUTS", ["kcmshell6", "kcm_keys"], "keys shortcuts"),
          ("region", "REGION AND LANGUAGE", ["kcmshell6", "kcm_regionandlang"], "language country formats"),
          ("clock", "DATE AND TIME", ["kcmshell6", "kcm_clock"], "time zone clock"),
          ("printers", "PRINTERS", ["kcmshell6", "kcm_printer_manager"], "printer print"),
          ("access", "ACCESSIBILITY", ["kcmshell6", "kcm_access"], "zoom bell sticky keys"),
          ("plasma", "ALL PLASMA SETTINGS", ["systemsettings"], "kde plasma system settings")]


def combo(items: list[tuple[str, object]], current=None) -> QComboBox:
    b = QComboBox()
    for text, data in items:
        b.addItem(text, data)
    if current is not None:
        i = b.findData(current)
        b.setCurrentIndex(i if i >= 0 else 0)
    return b


def nearest(items, value) -> object:
    """The choice nearest a number already set (a timeout set elsewhere may be between ours)."""
    return min((d for _, d in items), key=lambda d: (abs((d or 10 ** 9) - (value or 10 ** 9))))


def humans(n: int) -> str:
    return f"{n} MB" if n < 1024 else f"{n / 1024:.1f} GB"


class Helper:
    """A root helper through pkexec (straight when a PR7OS_*_HELPER variable says so: tests), its STEP / ERROR lines
    shown on a label; done(code, last line) at the end. A password goes through its stdin, never its command line."""

    def __init__(self, win: "Window"):
        self.win = win
        self.proc = None
        self.last = ""

    def busy(self) -> bool:
        return self.proc is not None and self.proc.state() != QProcess.ProcessState.NotRunning

    def run(self, cmd: list[str], test_var: str, word: str, text: QLabel, done, stdin: str = "") -> None:
        cmd = cmd if os.environ.get(test_var) else ["pkexec"] + cmd
        self.last = ""
        self.proc = QProcess(self.win)
        self.proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)

        def read():
            for line in bytes(self.proc.readAllStandardOutput()).decode(errors="replace").splitlines():
                w, _, rest = line.partition(" ")
                if w in ("STEP", "ERROR"):
                    text.setText(rest)
                self.last = line
        self.proc.readyReadStandardOutput.connect(read)
        self.proc.finished.connect(lambda code, _s=None: (read(), done(code, self.last)))
        self.proc.start(cmd[0], cmd[1:] + [word])
        if stdin:
            self.proc.waitForStarted(10000)
            self.proc.write(stdin.encode())
            self.proc.closeWriteChannel()
        if ui.SYNC:
            self.proc.waitForFinished(600000)


# ================================================================== DISPLAY
class Arrangement(QWidget):
    """The screens as they sit, scaled to fit; click one to set it up, drag it to where it sits (it lands touching its
    nearest neighbour)."""

    def __init__(self, page: "DisplayPage"):
        super().__init__()
        self.page = page
        self.setFixedHeight(220)
        self.drag = None
        self.offset = QPointF()

    def _fit(self):
        shown = [s for s in self.page.screens if s.enabled]
        if not shown:
            return 1, 0, 0, []
        x0 = min(s.x for s in shown)
        y0 = min(s.y for s in shown)
        x1 = max(s.x + s.logical[0] for s in shown)
        y1 = max(s.y + s.logical[1] for s in shown)
        k = min((self.width() - 60) / max(1, x1 - x0), (self.height() - 40) / max(1, y1 - y0))
        ox = (self.width() - (x1 - x0) * k) / 2 - x0 * k
        oy = (self.height() - (y1 - y0) * k) / 2 - y0 * k
        return k, ox, oy, shown

    def rect_of(self, s, k, ox, oy) -> QRectF:
        pos = self.page.moved.get(s.name, (s.x, s.y))
        w, h = s.logical
        return QRectF(ox + pos[0] * k, oy + pos[1] * k, w * k, h * k).adjusted(3, 3, -3, -3)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(theme.BACKGROUND))
        k, ox, oy, shown = self._fit()
        for i, s in enumerate(self.page.screens):
            if not s.enabled:
                continue
            r = self.rect_of(s, k, ox, oy)
            if self.drag is s:
                r.translate(self.offset)
            chosen = s.name == self.page.chosen
            if chosen:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(theme.family_gradient(r.left(), 0, r.right(), 0))
                p.drawRoundedRect(r.adjusted(-4, -4, 4, 4), 12, 12)
            p.setPen(QPen(QColor(theme.PANEL_EDGE), 1))
            p.setBrush(QColor("#141116"))
            p.drawRoundedRect(r, 9, 9)
            p.setPen(QColor(theme.ON_DARK))
            p.setFont(QFont(ui.FONT, ui.px(40 if chosen else 30)))
            p.drawText(r.adjusted(0, -14, 0, 0), Qt.AlignmentFlag.AlignCenter, str(i + 1))
            p.setFont(QFont(ui.FONT, ui.px(12)))
            p.setPen(QColor("#B9B5B8"))
            p.drawText(r.adjusted(4, 0, -4, -10), Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom,
                       s.model)

    def screen_at(self, pt):
        k, ox, oy, shown = self._fit()
        return next((s for s in shown if self.rect_of(s, k, ox, oy).contains(pt)), None), k

    def mousePressEvent(self, e):
        s, _ = self.screen_at(e.position())
        if s is not None:
            self.page.choose(s.name)
            self.drag, self.start_pt, self.offset = s, e.position(), QPointF()

    def mouseMoveEvent(self, e):
        if self.drag is not None:
            self.offset = e.position() - self.start_pt
            self.update()

    def mouseReleaseEvent(self, e):
        s, self.drag = self.drag, None
        if s is None or (abs(self.offset.x()) + abs(self.offset.y())) < 6:
            self.offset = QPointF()
            self.update()
            return
        k, *_ = self._fit()
        pos = self.page.moved.get(s.name, (s.x, s.y))
        self.page.place(s.name, pos[0] + self.offset.x() / k, pos[1] + self.offset.y() / k)
        self.offset = QPointF()
        self.update()


class DisplayPage(ui.Page):
    KEEP_SECONDS = 15

    def __init__(self, win: "Window"):
        super().__init__("DISPLAY", "CHANGES ASK BEFORE THEY STAY: THE OLD ONES COME BACK BY THEMSELVES IN 15 S.")
        self.win = win
        self.screens: list[core.Screen] = []
        self.before: list[core.Screen] = []
        self.chosen = ""
        self.moved: dict[str, tuple[int, int]] = {}
        self.pending: dict[str, dict] = {}
        box = ui.Card()
        self.arrange = Arrangement(self)
        box.add(self.arrange)
        hint = ui.label("DRAG THE SCREENS TO WHERE THEY SIT ON YOUR DESK.  CLICK ONE TO SET IT UP.", "dim")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        box.add(hint)
        self.add(box)
        self.screen_card = ui.Card("SCREEN")
        self.night_card = ui.Card("NIGHT LIGHT", self._night_switch())
        self.add(ui.pair(self.screen_card, self.night_card))
        self.keep_bar = ui.Card()
        row = QHBoxLayout()
        self.keep_text = ui.label("", "big")
        row.addWidget(self.keep_text, 1)
        row.addWidget(ui.button("REVERT", slot=self.revert_now))
        row.addWidget(ui.button("KEEP", True, slot=self.keep))
        self.keep_bar.add(row)
        self.keep_bar.hide()
        self.add(self.keep_bar)
        self.revert_key = ui.button("REVERT", slot=self.discard)
        self.apply_key = ui.button("APPLY", True, slot=self.apply)
        self.finish([self.revert_key, self.apply_key])
        self.countdown = QTimer(self)
        self.countdown.timeout.connect(self._tick)
        self.left = 0
        self._build_night()

    # ---- night light (Plasma's own: kwinrc [NightColor])
    def _night_switch(self):
        self.night_on = ui.Switch(False)
        self.night_on.toggled.connect(lambda _on: self.night_apply())
        return self.night_on

    def _build_night(self):
        on, start = wl.night_light(self.win.query)
        self.night_on.set_on(on)
        self.night_when = combo([(t, v) for t, v in wl.NIGHT_STARTS], start)
        self.night_when.currentIndexChanged.connect(lambda _i: self.night_apply())
        temp = int(core._read(self.win.query, "kwinrc", ["NightColor"], "NightTemperature",
                              str(wl.NIGHT_TEMPERATURE)) or wl.NIGHT_TEMPERATURE)
        self.warmth = ui.Slider((5500 - temp) / 3000)
        self.warmth.released.connect(lambda _v: self.night_apply())
        self.night_card.row("WHEN", self.night_when)
        self.night_card.row("WARMTH", self.warmth)
        self.night_text = self.night_card.row("NOW", "")[0]
        self._night_words()

    def _night_words(self):
        if not self.night_on.on:
            self.night_text.setText("OFF")
        else:
            self.night_text.setText("FROM SUNSET TO SUNRISE" if not self.night_when.currentData()
                                    else f"FROM {self.night_when.currentText()[5:]} TO 06:30")

    def night_temperature(self) -> int:
        return int(round((5500 - self.warmth.value * 3000) / 100) * 100)

    def night_apply(self):
        cmds = wl.night_commands(self.night_on.on, self.night_when.currentData() or "")
        for c in cmds:
            if "NightTemperature" in c:
                c[-1] = str(self.night_temperature())
        for c in cmds:
            self.win.configure(c)
        self._night_words()

    # ---- screens
    def refresh(self):
        if self.countdown.isActive():
            return
        self.screens = core.screens(self.win.query)
        self.before = [core.Screen(**vars(s)) for s in self.screens]
        self.moved, self.pending = {}, {}
        n = len([s for s in self.screens if s.enabled])
        self.sub.setText(("ONE SCREEN." if n == 1 else f"{n} SCREENS." if n else "NO SCREEN FOUND.") +
                         "  CHANGES ASK BEFORE THEY STAY: THE OLD ONES COME BACK BY THEMSELVES IN 15 S.")
        if self.screens and self.chosen not in [s.name for s in self.screens]:
            self.chosen = self.screens[0].name
        self.choose(self.chosen)

    def screen(self, name: str) -> core.Screen | None:
        return next((s for s in self.screens if s.name == name), None)

    def choose(self, name: str):
        self.chosen = name
        self.arrange.update()
        c = self.screen_card
        c.clear()
        s = self.screen(name)
        if s is None:
            c.title.setText("SCREEN")
            return
        i = self.screens.index(s) + 1
        c.title.setText(f"SCREEN {i}  ·  {s.model}")
        want = self.pending.get(name, {})
        cur = core.current(s) or {"w": s.w, "h": s.h, "hz": 60, "id": s.mode}
        sizes = core.resolutions(s)
        best = sizes[0] if sizes else None
        self.res = combo([(f"{w} × {h}" + ("  (SHARPEST)" if (w, h) == best else ""), f"{w}x{h}") for w, h in sizes],
                         want.get("res", f"{cur['w']}x{cur['h']}"))
        self.res.currentIndexChanged.connect(lambda _i: self._res_changed())
        self.rate = QComboBox()
        self._fill_rates(want.get("mode", s.mode))
        self.rate.currentIndexChanged.connect(lambda _i: self.stage(mode=self.rate.currentData()))
        self.scale = combo([(f"{p} %", p / 100) for p in wl.SCALES], want.get("scale", s.scale))
        self.scale.currentIndexChanged.connect(lambda _i: self.stage(scale=self.scale.currentData()))
        self.rot = combo([("NORMAL", 1), ("TURNED LEFT", 2), ("UPSIDE DOWN", 4), ("TURNED RIGHT", 8)],
                         want.get("rotation", s.rotation))
        self.rot.currentIndexChanged.connect(lambda _i: self.stage(rotation=self.rot.currentData()))
        c.row("RESOLUTION", self.res)
        c.row("REFRESH RATE", self.rate)
        c.row("TEXT AND APPS SIZE", self.scale)
        c.row("ROTATION", self.rot)
        if s.hdr is not None:
            hdr = ui.Switch(want.get("hdr", bool(s.hdr)))
            hdr.toggled.connect(lambda on: self.stage(hdr=on))
            c.row("HDR", hdr)
        if len(self.screens) > 1:
            main = ui.Switch(want.get("primary", s.priority == 1))
            main.toggled.connect(lambda on: self.stage(primary=on))
            c.row("MAIN SCREEN", main)
            use = ui.Switch(want.get("enabled", s.enabled))
            use.toggled.connect(lambda on: self.stage(enabled=on))
            c.row("IN USE", use)

    def _fill_rates(self, mode_id: str):
        s = self.screen(self.chosen)
        w, h = (int(x) for x in self.res.currentData().split("x")) if self.res.count() else (s.w, s.h)
        self.rate.blockSignals(True)
        self.rate.clear()
        for i, m in enumerate(core.rates(s, w, h)):
            self.rate.addItem(f"{round(m['hz'])} HZ" + ("  (HIGHEST)" if i == 0 else ""), m["id"])
        j = self.rate.findData(mode_id)
        self.rate.setCurrentIndex(j if j >= 0 else 0)
        self.rate.blockSignals(False)

    def _res_changed(self):
        self._fill_rates("")
        self.stage(res=self.res.currentData(), mode=self.rate.currentData())

    def stage(self, **change):
        self.pending.setdefault(self.chosen, {}).update(change)

    def place(self, name: str, x: float, y: float):
        """A screen dragged: it lands beside its nearest neighbour; the layout starts at 0,0 again."""
        s = self.screen(name)
        others = [core.Screen(**{**vars(o), "x": self.moved.get(o.name, (o.x, o.y))[0],
                                 "y": self.moved.get(o.name, (o.x, o.y))[1]})
                  for o in self.screens if o.name != name and o.enabled]
        pos = core.snap_beside(s, others, x, y) if others else (0, 0)
        layout = {o.name: (o.x, o.y) for o in others}
        layout[name] = pos
        self.moved = core.normalise(layout)
        for n in self.moved:
            self.pending.setdefault(n, {})["pos"] = self.moved[n]

    def change_args(self) -> list[str]:
        args = []
        for name, want in self.pending.items():
            s = self.screen(name)
            if s is None:
                continue
            args += core.display_args(
                s, enabled=want.get("enabled"), mode=want.get("mode") if want.get("mode") != s.mode else None,
                scale=want.get("scale") if want.get("scale") not in (None, s.scale) else None,
                rotation=want.get("rotation") if want.get("rotation") not in (None, s.rotation) else None,
                pos=want.get("pos") if want.get("pos") not in (None, (s.x, s.y)) else None,
                primary=bool(want.get("primary")) and s.priority != 1,
                hdr=want.get("hdr") if want.get("hdr") not in (None, s.hdr) else None)
        return args

    def apply(self):
        args = self.change_args()
        if not args:
            return
        self.win.configure([core.KSCREEN] + args)
        self.left = self.KEEP_SECONDS
        self.keep_bar.show()
        self.apply_key.setEnabled(False)
        self.revert_key.setEnabled(False)
        self._words()
        self.countdown.start(1000)

    def _words(self):
        self.keep_text.setText(f"KEEP THESE CHANGES?  THE OLD ONES COME BACK IN {self.left} S.")

    def _tick(self):
        self.left -= 1
        if self.left <= 0:
            self.revert_now()
        else:
            self._words()

    def keep(self):
        self.countdown.stop()
        self.keep_bar.hide()
        self.apply_key.setEnabled(True)
        self.revert_key.setEnabled(True)
        self.refresh()

    def revert_now(self):
        self.countdown.stop()
        args = core.restore_args(self.before)
        if args:
            self.win.configure([core.KSCREEN] + args)
        self.keep_bar.hide()
        self.apply_key.setEnabled(True)
        self.revert_key.setEnabled(True)
        self.refresh()

    def discard(self):
        self.moved, self.pending = {}, {}
        self.choose(self.chosen)


# ================================================================== SOUND
class Level:
    """Live level bars: parec on a device, each chunk's peak to a meter (stopped when the page hides)."""

    def __init__(self, win, meter: ui.Meter):
        self.win, self.meter, self.proc = win, meter, None

    def start(self, kind: str, name: str):
        self.stop()
        cmd = core.level_command(kind, name)
        self.proc = QProcess(self.win)
        self.proc.readyReadStandardOutput.connect(
            lambda: self.meter.set_level(core.peak(bytes(self.proc.readAllStandardOutput()))))
        self.proc.start(cmd[0], cmd[1:])

    def stop(self):
        if self.proc is not None:
            self.proc.kill()
            self.proc.waitForFinished(1000)
            self.proc = None
        self.meter.set_level(0)


class SoundPage(ui.Page):
    def __init__(self, win: "Window"):
        super().__init__("SOUND", "THE CHOSEN OUTPUT PLAYS EVERYTHING; THE BARS MOVE WITH WHAT YOU HEAR.")
        self.win = win
        self.outputs = ui.Card("OUTPUT", ui.label("CLICK THE ROUND MARK TO PLAY THROUGH IT", "dim"))
        self.inputs = ui.Card("INPUT")
        self.more = ui.Card("MORE")
        self.add(self.outputs)
        self.add(ui.pair(self.inputs, self.more))
        self.finish()
        self.levels: list[Level] = []
        self.limit = ui.Switch(False)
        self.limit.toggled.connect(lambda on: self.win.configure(core.raise_limit_args(on)))
        self.more.row("VOLUME ABOVE 100 %", self.limit)
        self.more.row("REMOTE DESKTOP", "PLAYS ON THE COMPUTER YOU CONNECT FROM")

    def hideEvent(self, e):
        for lv in self.levels:
            lv.stop()
        super().hideEvent(e)

    def refresh(self):
        for lv in self.levels:
            lv.stop()
        self.levels = []
        top = 1.5 if core.raise_limit(self.win.query) else 1.0
        self.limit.set_on(top > 1)
        self.outputs.clear()
        sinks = core.devices("sinks", self.win.query)
        if not sinks:
            self.outputs.add(ui.label("NO SOUND OUTPUT FOUND.", "dim"))
        for d in sinks:
            self.outputs.add(self._row("sinks", d, top))
        self.inputs.clear()
        sources = core.devices("sources", self.win.query)
        if not sources:
            self.inputs.add(ui.label("NO MICROPHONE FOUND.", "dim"))
            return
        mic = next((d for d in sources if d.default), sources[0])
        pick = combo([(d.description.upper(), d.name) for d in sources], mic.name)
        pick.currentIndexChanged.connect(lambda _i: (self.win.configure(core.default_args("sources", pick.currentData())),
                                                     self.refresh()))
        self.inputs.row("MICROPHONE", pick)
        vol = ui.Slider(min(1.0, mic.volume))
        vol.released.connect(lambda v: self.win.configure(core.volume_args("sources", mic.name, v)))
        self.inputs.row("LEVEL", vol)
        meter = ui.Meter(0, 260)
        self.inputs.row("HEARING", meter)
        lv = Level(self.win, meter)
        lv.start("sources", mic.name)
        self.levels.append(lv)

    def _row(self, kind: str, d: core.Device, top: float) -> QWidget:
        f = QWidget()
        g = QGridLayout(f)
        g.setContentsMargins(0, 4, 0, 4)
        g.setHorizontalSpacing(16)
        dot = ui.Dot(d.default)
        dot.clicked.connect(lambda: (self.win.configure(core.default_args(kind, d.name)), self.refresh()))
        g.addWidget(dot, 0, 0, 2, 1)
        g.addWidget(ui.label(d.description.upper()), 0, 1)
        g.addWidget(ui.label((d.port or d.name).replace("-", " ").upper()[:60], "dim"), 1, 1)
        vol = ui.Slider(min(1.0, d.volume / top), 240)
        vol.released.connect(lambda v: self.win.configure(core.volume_args(kind, d.name, v * top)))
        g.addWidget(vol, 0, 2)
        meter = ui.Meter(0, 220)
        g.addWidget(meter, 1, 2, Qt.AlignmentFlag.AlignHCenter)
        g.setColumnStretch(1, 1)
        if d.default:
            lv = Level(self.win, meter)
            lv.start(kind, d.name)
            self.levels.append(lv)
        return f


# ================================================================== NETWORK
class NetworkPage(ui.Page):
    def __init__(self, win: "Window"):
        super().__init__("NETWORK", "WI-FI, CABLE AND TAILSCALE IN ONE PLACE; THE FIREWALL SAYS WHAT IT LETS IN.")
        self.win = win
        self.wifi_switch = ui.Switch(False)
        self.wifi_switch.toggled.connect(lambda on: (self.win.configure(core.wifi_switch_args(on)), self.refresh()))
        self.wifi = ui.Card("WI-FI", self.wifi_switch)
        self.wired = ui.Card("WIRED AND MORE")
        self.safe = ui.Card("SAFETY AND ANYWHERE")
        self.add(self.wifi)
        self.add(ui.pair(self.wired, self.safe))
        self.status = ui.label("", "dim")
        self.add(self.status)
        self.finish()

    def refresh(self, rescan: bool = False):
        on = core.wifi_on(self.win.query)
        self.wifi_switch.set_on(on)
        self.wifi.clear()
        if on:
            self.wifi.add(ui.label("LOOKING FOR NETWORKS…", "dim"))
            ui.background(lambda: core.wifi_list(self.win.query, rescan), self._show_wifi)
        else:
            self.wifi.add(ui.label("WI-FI IS OFF.", "dim"))
        self._wired()
        self._safety()

    def _show_wifi(self, nets):
        self.wifi.clear()
        if isinstance(nets, Exception) or not nets:
            self.wifi.add(ui.label("NO WI-FI NETWORK IN REACH.", "dim"))
            return
        devs = core.net_devices(self.win.query)
        wdev = next((d.device for d in devs if d.type == "wifi"), "")
        for w in nets[:12]:
            self.wifi.add(self._connected(w, wdev) if w.active else self._row(w))
        self.wifi.add(ui.button("LOOK AGAIN", slot=lambda: self.refresh(rescan=True)))

    def _connected(self, w: core.WiFi, dev: str) -> QWidget:
        f = ui.QFrame()
        f.setStyleSheet(f"QFrame {{ border-radius: 10px; background: {theme.qss_gradient(theme.DIM)}; }}"
                        " QLabel { background: transparent; color: white; }")
        h = QHBoxLayout(f)
        h.setContentsMargins(16, 12, 16, 12)
        h.addWidget(ui.SignalBars(w.bars, bool(w.security), light=True))
        h.addSpacing(10)
        v = QVBoxLayout()
        v.addWidget(ui.label(f"{w.ssid.upper()}  ·  CONNECTED"))
        bits = [w.band, f"SIGNAL {w.signal} %", core.address(dev, self.win.query) if dev else ""]
        v.addWidget(ui.label("  ·  ".join(b for b in bits if b)))
        h.addLayout(v, 1)
        h.addWidget(ui.button("DISCONNECT", slot=lambda: (self.win.configure([core.NMCLI, "dev", "disconnect", dev]),
                                                          self.refresh())))
        return f

    def _row(self, w: core.WiFi) -> QWidget:
        f = QWidget()
        h = QHBoxLayout(f)
        h.setContentsMargins(0, 2, 0, 2)
        h.addWidget(ui.SignalBars(w.bars, bool(w.security)))
        h.addSpacing(10)
        h.addWidget(ui.label(w.ssid.upper()))
        h.addStretch(1)
        h.addWidget(ui.label(("SAVED  ·  " if w.known else "") + (w.band if w.security else "OPEN"), "dim"))
        h.addWidget(ui.button("CONNECT", slot=lambda: self.join(w)))
        return f

    def join(self, w: core.WiFi):
        password = None
        if w.security and not w.known:
            password = self.win.ask("password", f"THE PASSWORD FOR {w.ssid}:")
            if not password:
                return
        self.status.setText(f"CONNECTING TO {w.ssid.upper()}…")
        args = core.connect_args(w, password)

        def done(result):
            good, said = result if isinstance(result, tuple) else (False, str(result))
            self.status.setText(f"CONNECTED TO {w.ssid.upper()}." if good else
                                f"COULDN'T CONNECT: {said.splitlines()[-1] if said else 'NO ANSWER'}".upper())
            self.refresh()
        ui.background(lambda: core.ok(self.win.configure, args), done)

    def _wired(self):
        self.wired.clear()
        eth = [d for d in core.net_devices(self.win.query) if d.type == "ethernet"]
        if not eth:
            self.wired.row("ETHERNET", "NO NETWORK SOCKET")
        for d in eth:
            state = (f"CONNECTED  ·  {core.address(d.device, self.win.query)}" if d.state == "connected"
                     else "CABLE UNPLUGGED" if "unavailable" in d.state else d.state.upper())
            self.wired.row("ETHERNET", state)
        hs = ui.Switch(core.hotspot_on(self.win.query))
        hs.toggled.connect(lambda on: (self.win.configure(core.hotspot_args(on)), self.refresh()))
        self.wired.row("HOTSPOT", hs)
        air = ui.Switch(core.airplane_on(self.win.query))
        air.toggled.connect(lambda on: (self.win.configure(core.airplane_args(on)), self.refresh()))
        self.wired.row("AIRPLANE MODE", air)

    def _safety(self):
        self.safe.clear()
        self.safe.row("FIREWALL", "ON  ·  NOTHING COMES IN UNLESS LISTED" if wl.firewall_on() else "OFF")
        let = []
        if wl.ssh_state() == "on":
            let.append("SSH")
        if os.path.exists(wl.root_path("/var/lib/paragon/remote-desktop-allowed")):
            let.append("REMOTE DESKTOP (HOME)")
        if os.path.exists(wl.root_path("/var/lib/paragon/phone-link-home")):
            let.append("PHONE LINK (HOME)")
        self.safe.row("LET IN", "  ·  ".join(let) or "NOTHING")
        s = wl.anywhere_state(self.win.query)
        if s.get("running"):
            self.safe.row("TAILSCALE", f"{(s.get('name') or 'ON').upper()}  ·  {s.get('address', '')}")
        else:
            self.safe.row("TAILSCALE", "OFF" if s.get("installed") else "NOT SET UP",
                          ui.button("SET UP" if not s.get("installed") else "OPEN",
                                    slot=lambda: self.win.choose("remote")))


# ================================================================== BLUETOOTH
class BluetoothPage(ui.Page):
    def __init__(self, win: "Window"):
        super().__init__("BLUETOOTH", f"{socket.gethostname().upper()} CAN BE FOUND WHILE THIS PAGE LOOKS FOR DEVICES.")
        self.win = win
        self.power = ui.Switch(False)
        self.power.toggled.connect(lambda on: (self.win.configure(core.bt_args("power-on" if on else "power-off")),
                                               self.refresh()))
        self.mine = ui.Card("YOUR DEVICES", self.power)
        self.scan_key = ui.button("LOOK FOR DEVICES", slot=self.scan)
        self.near = ui.Card("NEARBY", self.scan_key)
        self.phone = ui.Card("PHONE", ui.button("PAIR A PHONE", slot=lambda: self.win.start(["kdeconnect-app"])))
        self.phone_text = self.phone.add(ui.label("", "dim", wrap=True))
        self.add(self.mine)
        self.add(self.near)
        self.add(self.phone)
        self.status = ui.label("", "dim")
        self.add(self.status)
        self.finish()

    def refresh(self):
        self.phone_text.setText(wl.phone_view(wl.phones(self.win.query)).upper())    # KDE Connect (over Wi-Fi too)
        powered = core.bt_powered(self.win.query)
        self.mine.clear()
        self.near.clear()
        if powered is None:
            self.power.setEnabled(False)
            self.scan_key.setEnabled(False)
            self.mine.add(ui.label("THIS PC HAS NO BLUETOOTH.", "dim"))
            return
        self.power.set_on(powered)
        self.scan_key.setEnabled(powered)
        devs = core.bt_devices(self.win.query)
        paired = [d for d in devs if d.paired]
        for d in paired:
            state = ("CONNECTED" if d.connected else "PAIRED") + (f"  ·  {d.battery} %" if d.battery is not None else "")
            word = "disconnect" if d.connected else "connect"
            self.mine.row(d.name.upper(), state, ui.button(word.upper(), slot=lambda d=d, w=word: self.act(w, d)),
                          ui.button("FORGET", slot=lambda d=d: self.act("remove", d)))
        if not paired:
            self.mine.add(ui.label("NOTHING PAIRED YET: LOOK FOR DEVICES BELOW.", "dim"))
        for d in [d for d in devs if not d.paired]:
            self.near.row(d.name.upper(), ui.button("PAIR", slot=lambda d=d: self.pair(d)))

    def act(self, word: str, d: core.BtDevice):
        self.status.setText(f"{word.upper()}: {d.name.upper()}…")
        ui.background(lambda: core.ok(self.win.configure, core.bt_args(word, d.mac), 30),
                      lambda r: (self.status.setText("" if r[0] else f"{d.name.upper()} DIDN'T ANSWER."),
                                 self.refresh()))

    def pair(self, d: core.BtDevice):
        self.status.setText(f"PAIRING WITH {d.name.upper()}…")

        def work():
            good, said = core.ok(self.win.configure, core.bt_args("pair", d.mac), 60)
            if good:
                core.ok(self.win.configure, core.bt_args("trust", d.mac), 20)
                core.ok(self.win.configure, core.bt_args("connect", d.mac), 30)
            return good
        ui.background(work, lambda good: (self.status.setText(
            f"PAIRED WITH {d.name.upper()}." if good is True else f"{d.name.upper()} DIDN'T PAIR: PUT IT IN PAIRING MODE."),
            self.refresh()))

    def scan(self):
        self.scan_key.setEnabled(False)
        self.near.clear()
        self.near.add(ui.label("LOOKING…", "dim"))
        ui.background(lambda: core.ok(self.win.configure, core.bt_scan_args(), 30),
                      lambda _r: (self.scan_key.setEnabled(True), self.refresh()))


# ================================================================== POWER
class PowerPage(ui.Page):
    def __init__(self, win: "Window"):
        super().__init__("POWER")
        self.win = win
        self.idle = ui.Card("WHEN IDLE")
        self.more = ui.Card("MORE")
        self.add(self.idle)
        self.add(self.more)
        self.finish()

    def refresh(self):
        bats = core.batteries()
        self.sub.setText("A DESKTOP PC: NO BATTERY." if not bats else
                         "  ·  ".join(f"BATTERY {p} %  ({st.upper()})" for _, p, st in bats))
        self.idle.clear()
        have, now = core.power_profiles(self.win.query)
        if have:
            prof = combo([(core.PROFILES[p], p) for p in have], now)
            prof.currentIndexChanged.connect(lambda _i: self.win.configure(core.profile_args(prof.currentData())))
            self.idle.row("POWER MODE", prof)
        s = core.idle_settings(self.win.query)
        off = combo(list(core.SCREEN_OFF), nearest(core.SCREEN_OFF, s["screen_off"]))
        off.currentIndexChanged.connect(lambda _i: self._apply(screen_off=off.currentData()))
        sleep = combo(list(core.SLEEP_AFTER), nearest(core.SLEEP_AFTER, s["sleep_after"]))
        sleep.currentIndexChanged.connect(lambda _i: self._apply(sleep_after=sleep.currentData()))
        button = combo(list(core.POWER_BUTTON), s["power_button"])
        button.currentIndexChanged.connect(lambda _i: self._apply(power_button=button.currentData()))
        self.idle.row("SCREEN OFF AFTER", off)
        self.idle.row("SLEEP AFTER", sleep)
        self.idle.row("POWER BUTTON", button)
        self.more.clear()
        self.more.row("WHILE CONNECTED FROM ANOTHER PC", "STAYS AWAKE (REMOTE DESKTOP, SSH)")
        self.more.row("REMOTE ACCOUNTS", "NEVER PUT THE PC TO SLEEP")

    def _apply(self, **change):
        for c in core.idle_commands(**change):
            self.win.configure(c)


# ================================================================== USERS
class UsersPage(ui.Page):
    def __init__(self, win: "Window"):
        super().__init__("USERS", f"WHO USES {socket.gethostname().upper()}.")
        self.win = win
        self.helper = Helper(win)
        self.list = ui.Card("ACCOUNTS", ui.button("ADD ACCOUNT", slot=lambda: self.win.start(["kcmshell6", "kcm_users"])))
        self.sign = ui.Card("SIGNING IN")
        self.add(self.list)
        self.add(self.sign)
        self.status = ui.label("", "dim")
        self.add(self.status)
        self.finish()

    def refresh(self):
        me = os.environ.get("USER") or ""
        self.list.clear()
        for a in core.accounts():
            bits = ["ADMINISTRATOR" if a.admin else "STANDARD"]
            if a.user == me:
                bits.append("SIGNED IN")
            if a.remote:
                bits = ["REMOTE DESKTOP ACCOUNT"]
            widgets = ["  ·  ".join(bits)]
            if a.user == me:
                widgets.append(ui.button("CHANGE PASSWORD", slot=lambda: self.win.start(["kcmshell6", "kcm_users"])))
            elif a.remote and a.user == f"{me}-remote":
                widgets.append(ui.button("COPY MY SETTINGS", slot=self.copy))
            self.list.row(f"{a.user.upper()}", *widgets)
        self.sign.clear()
        auto = core.autologin_user(os.environ.get("PR7OS_ROOT", "/"))
        self.sign.row("SIGN IN AUTOMATICALLY", auto.upper() if auto else "OFF",
                      ui.button("CHANGE", slot=lambda: self.win.start(["kcmshell6", "kcm_sddm"])))
        lock = combo(list(core.LOCK_AFTER), nearest(core.LOCK_AFTER, core.lock_after(self.win.query)))
        lock.currentIndexChanged.connect(lambda _i: [self.win.configure(c) for c in core.lock_commands(lock.currentData())])
        self.sign.row("LOCK THE SCREEN AFTER", lock)

    def copy(self):
        self.status.setText("YOUR PASSWORD LETS PR7-OS COPY THEM.")
        self.helper.run(wl.remote_helper(), "PR7OS_REMOTE_HELPER", "settings", self.status,
                        lambda code, last: self.status.setText(
                            "COPIED: ITS NEXT SIGN-IN HAS YOUR FINISH AND FONT." if code == 0 else
                            "NOTHING WAS COPIED." if code in (126, 127) else (last.partition(" ")[2] or "NOTHING WAS COPIED.").upper()))


# ================================================================== UPDATES
class UpdatesPage(ui.Page):
    def __init__(self, win: "Window"):
        super().__init__("UPDATES", "PR7-OS, DEBIAN AND YOUR APPS.")
        self.win = win
        self.check_key = ui.button("CHECK NOW", slot=self.check)
        self.now = ui.Card("UPDATES", self.check_key)
        self.restart_key = ui.button("RESTART", slot=lambda: self.win.start(
            ["qdbus6", "org.kde.Shutdown", "/Shutdown", "logoutAndReboot"]))
        self.security = ui.Card("SECURITY", self.restart_key)
        self.security_text = self.security.add(ui.label("", "dim", wrap=True))
        self.back = ui.Card("IF SOMETHING BROKE")
        self.add(self.now)
        self.add(ui.pair(self.security, self.back))
        self.finish()
        self.newer = None

    def refresh(self):
        import pr7os_update as u
        have = u.installed()
        version = u.current_version(have) if have else ""
        self.now.clear()
        self.version_row = self.now.row(f"PR7-OS {version}".strip(), "INSTALLED",
                                        ui.button("WHAT'S NEW", slot=self.whats_new))[0]
        stamp = core.security_stamp(os.environ.get("PR7OS_ROOT", "/"))
        self.now.row("DEBIAN SECURITY UPDATES", "AUTOMATIC" + (
            f"  ·  LAST {wl.when_words(time.strftime('%Y-%m-%dT%H:%M:%S', time.localtime(stamp)))}".upper()
            if stamp else ""))
        self.flatpak_row = self.now.row("FLATPAK APPS", "…", ui.button("OPEN PR7-SW",
                                                                       slot=lambda: self.win.start(["pr7-sw", "updates"])))[0]
        ui.background(lambda: core.flatpak_updates(self.win.query),
                      lambda r: self.flatpak_row.setText("UP TO DATE" if not r or isinstance(r, Exception)
                                                         else f"{len(r)} WAITING"))
        self.now.row("SNAPSHOT BEFORE EACH UPDATE", "TIMESHIFT  ·  PR7-OS KEEPS THE 3 NEWEST")
        text, warn, restart = wl.security_view()
        self.security_text.setText(text.upper())
        self.security_text.setProperty("role", "warn" if warn else "dim")
        self.security_text.style().polish(self.security_text)
        self.restart_key.setVisible(restart)
        self.back.clear()
        self.back.row("GO BACK TO THE VERSION BEFORE", ui.button("GO BACK", slot=lambda: self.win.start(["pr7os-update"])))
        daily = ui.Switch(self._daily())
        daily.toggled.connect(lambda on: self.win.configure(
            ["systemctl", "--user", "enable" if on else "disable", "--now", "pr7os-update-check.timer"]))
        self.back.row("CHECK EVERY DAY", daily)

    def _daily(self) -> bool:
        return core.out(self.win.query, ["systemctl", "--user", "is-enabled", "pr7os-update-check.timer"]).strip() \
            in ("enabled", "static")

    def whats_new(self):
        self.win.start(["/opt/paragon/venv/bin/python", "/usr/share/paragon/update/whats_new.py", "--all"])

    def check(self):
        import pr7os_update as u
        self.check_key.setEnabled(False)
        self.now.title.setText("CHECKING…")

        def work():
            info = u.latest()
            return info if u.is_older(info, u.installed()) else None
        ui.background(work, self._checked)

    def _checked(self, info):
        self.check_key.setEnabled(True)
        if isinstance(info, Exception):
            self.now.title.setText("COULDN'T CHECK (IS THE PC ONLINE?)")
        elif info:
            self.newer = info
            self.now.title.setText(f"PR7-OS {info.get('version', '')} IS OUT")
            self.check_key.setText("UPDATE")
            self.check_key.clicked.disconnect()
            self.check_key.clicked.connect(lambda: self.win.start(["pr7os-update"]))
        else:
            self.now.title.setText("UP TO DATE")


# ================================================================== DEFAULT APPS
class DefaultAppsPage(ui.Page):
    """What opens what: each kind of file, every installed app that opens it (the family's first), written to your
    mimeapps.list as Plasma's own page would; the browser and the terminal also in Plasma's kdeglobals keys."""

    def __init__(self, win: "Window"):
        super().__init__("DEFAULT APPS", "WHAT OPENS WHEN YOU DOUBLE-CLICK A FILE OR A LINK. PR7-OS STARTS WITH THE "
                                         "FAMILY'S APPS; CHANGE ANY OF THEM HERE.")
        self.win = win
        self.card = ui.Card("OPENS WITH")
        self.add(self.card)
        self.status = self.add(ui.label("", "dim"))
        self.finish()

    def refresh(self):
        self.card.clear()
        entries = core.installed_entries()
        self.boxes = {}
        for title, mimes in core.DEFAULT_GROUPS:
            apps = core.apps_for(mimes, entries)
            if not apps:
                continue
            now = core.default_for(mimes[0], entries)
            box = combo([(a.name.upper() + ("" if a.family or not now else ""), a.id) for a in apps], now or None)
            if not now:
                box.insertItem(0, "NOTHING CHOSEN", "")
                box.setCurrentIndex(0)
            box.currentIndexChanged.connect(lambda _i, t=title, m=mimes, b=box: self.choose(t, m, b.currentData()))
            self.boxes[title] = box
            self.card.row(title, box)
        terms = core.terminals(entries)
        if terms:
            now = core._read(self.win.query, "kdeglobals", ["General"], "TerminalService", "")
            box = combo([(a.name.upper(), a.id) for a in terms], now or None)
            box.currentIndexChanged.connect(lambda _i, b=box: self.choose_terminal(b.currentData(), terms))
            self.boxes["TERMINAL"] = box
            self.card.row("TERMINAL", box)

    def choose(self, title: str, mimes: tuple[str, ...], app_id: str):
        if not app_id:
            return
        core.set_default(app_id, mimes)
        if title == "WEB BROWSER":
            entry = next(e for e, _ in core.installed_entries().values() if e.id == app_id)
            for c in core.kde_default_args("browser", entry):
                self.win.configure(c)
        self.win.configure(["kbuildsycoca6"])               # Plasma reads the new choice at once
        self.status.setText(f"{title}: SAVED.")

    def choose_terminal(self, app_id: str, terms):
        entry = next((e for e in terms if e.id == app_id), None)
        if entry is None:
            return
        for c in core.kde_default_args("terminal", entry):
            self.win.configure(c)
        self.status.setText("TERMINAL: SAVED.")


# ================================================================== APPEARANCE
class AppearancePage(ui.Page):
    def __init__(self, win: "Window"):
        super().__init__("APPEARANCE", "ONE FINISH FOR PR7-OS AND EVERY PARAGON APP; YOUR FONT FOR THE DESKTOP AND THE APPS.")
        self.win = win
        self.look = ui.Card("FINISH")
        self.keys = {}
        row = QHBoxLayout()
        for name in ("obsidian", "aurora"):
            b = ui.button(name.upper(), slot=lambda n=name: self.set_finish(n))
            b.setCheckable(True)
            self.keys[name] = b
            row.addWidget(b)
        row.addStretch(1)
        self.look.add(ui.label("OBSIDIAN IS DARK, AURORA IS PEARL; MENUS, KEYS AND THE PANEL STAY DARK IN BOTH.", "dim"))
        self.look.add(row)
        self.font_card = ui.Card("FONT")
        self.font_keys = {}
        frow = QHBoxLayout()
        for name, text in (("bebas", "BEBAS NEUE"), ("inter", "INTER")):
            b = ui.button(text, slot=lambda n=name: self.set_font(n))
            b.setCheckable(True)
            self.font_keys[name] = b
            frow.addWidget(b)
        frow.addStretch(1)
        self.font_text = ui.label("THE LOGIN SCREEN AND THE START-UP STAY BEBAS NEUE (EVERYONE'S).", "dim")
        self.font_card.add(self.font_text)
        self.font_card.add(frow)
        self.welcome = ui.Card("PARAGON WELCOME")
        self.show_welcome = ui.Switch(wl.show_at_sign_in())
        self.show_welcome.toggled.connect(wl.set_show_at_sign_in)
        self.welcome.row("SHOW AT SIGN-IN", self.show_welcome)
        self.welcome.row("OPEN IT NOW", ui.button("OPEN", slot=lambda: self.win.start(["pr7os-welcome"])))
        self.add(self.look)
        self.add(ui.pair(self.font_card, self.welcome))
        self.finish()

    def refresh(self):
        for n, b in self.keys.items():
            b.setChecked(n == wl.finish())
        for n, b in self.font_keys.items():
            b.setChecked(n == wl.font())

    def set_finish(self, name: str):
        wl.set_finish(name)
        ui.apply_finish(ui.QApplication.instance(), name)
        self.refresh()

    def set_font(self, name: str):
        path = wl.font_file()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(name)
        for args in wl.font_commands(name):
            self.win.configure(args)
        self.font_text.setText("SAVED: SIGN OUT AND BACK IN TO SEE IT EVERYWHERE.")
        self.refresh()


# ================================================================== REMOTE ACCESS
class RemotePage(ui.Page):
    def __init__(self, win: "Window"):
        super().__init__("REMOTE ACCESS", "REACH THIS PC FROM YOUR OTHER COMPUTERS: AT HOME, OR ANYWHERE THROUGH TAILSCALE.")
        self.win = win
        self.helper = Helper(win)
        self.ssh_key = ui.button("TURN ON", slot=self.toggle_ssh)
        self.ssh = ui.Card("SSH", self.ssh_key)
        self.ssh_text = self.ssh.add(ui.label("", "dim", wrap=True))
        self.rdp_key = ui.button("TURN ON", slot=self.toggle_remote)
        self.rdp = ui.Card("REMOTE DESKTOP", self.rdp_key)
        self.rdp_text = self.rdp.add(ui.label("", "dim", wrap=True))
        row = QHBoxLayout()
        self.account_key = ui.button("REMOTE ACCOUNT", slot=self.account)
        self.copy_key = ui.button("COPY MY SETTINGS", slot=self.copy)
        row.addWidget(self.account_key)
        row.addWidget(self.copy_key)
        row.addStretch(1)
        self.rdp.add(row)
        self.any_key = ui.button("SET UP", slot=self.anywhere)
        self.any = ui.Card("FROM ANYWHERE", self.any_key)
        self.any_text = self.any.add(ui.label("", "dim", wrap=True))
        self.add(self.rdp)
        self.add(ui.pair(self.ssh, self.any))
        self.finish()
        self.ts = None
        self.ssh_now = self.rdp_now = "off"

    def refresh(self):
        if self.helper.busy():
            return
        self.ssh_now = wl.ssh_state()
        user, host = os.environ.get("USER") or "you", socket.gethostname()
        self.ssh_text.setText((f"ON: FROM ANOTHER COMPUTER, ssh {user}@{host}.local" if self.ssh_now == "on" else
                               "OFF: OTHER COMPUTERS CAN'T LOG IN TO THIS ONE.").upper())
        self.ssh_key.setText("TURN OFF" if self.ssh_now == "on" else "TURN ON")
        self.rdp_now = wl.remote_state()
        self.rdp_text.setText(wl.remote_view(self.rdp_now == "on", host, wl.home_address(), self.rdp_now).upper())
        self.rdp_key.setText("TURN OFF" if self.rdp_now in ("on", "starting") else "TURN ON")
        text, key = wl.anywhere_view(wl.anywhere_state(self.win.query))
        self.any_text.setText(text.upper())
        self.any_key.setText(key)
        for b in (self.ssh_key, self.rdp_key, self.any_key, self.account_key, self.copy_key):
            b.setEnabled(True)

    def _done(self, label: QLabel, fallback: str):
        def done(code, last):
            self.refresh()
            if code in (126, 127):
                label.setText("NOTHING WAS CHANGED (NO PASSWORD GIVEN).")
            elif code != 0:
                label.setText((last.partition(" ")[2] or fallback).upper())
        return done

    def toggle_ssh(self):
        self.ssh_key.setEnabled(False)
        self.ssh_text.setText("YOUR PASSWORD LETS PR7-OS CHANGE THIS.")
        self.helper.run(wl.helper(), "PR7OS_SSH_HELPER", "off" if self.ssh_now == "on" else "on", self.ssh_text,
                        self._done(self.ssh_text, "SSH WASN'T CHANGED."))

    def toggle_remote(self):
        """Welcome's TURN ON, step for step: KRdp off for this account, the network for every account, then xrdp."""
        word = "off" if self.rdp_now in ("on", "starting") else "on"
        self.rdp_key.setEnabled(False)
        if word == "on":
            for args in wl.krdp_off_commands(wl.krdp_units()):
                self.win.configure(args)
            wl.network_for_everyone(self.win.configure)
        self.rdp_text.setText("YOUR PASSWORD LETS PR7-OS CHANGE THIS.")
        self.helper.run(wl.remote_helper(), "PR7OS_REMOTE_HELPER", word, self.rdp_text,
                        self._done(self.rdp_text, "REMOTE DESKTOP WASN'T CHANGED."))

    def account(self):
        name = f"{os.environ.get('USER') or 'you'}-remote"
        first = self.win.ask("password", f"A PASSWORD FOR {name.upper()} (WHAT YOU'LL TYPE IN WINDOWS):")
        if not first:
            return
        if self.win.ask("password", "THE SAME PASSWORD AGAIN:") != first:
            self.rdp_text.setText("THE TWO PASSWORDS WEREN'T THE SAME: NOTHING WAS CHANGED.")
            return
        self.account_key.setEnabled(False)
        self.rdp_text.setText("YOUR PASSWORD LETS PR7-OS MAKE THE ACCOUNT.")

        def done(code, last):
            self.refresh()
            self.rdp_text.setText(f"IN WINDOWS, SIGN IN AS {name.upper()}: YOU CAN STAY SIGNED IN HERE." if code == 0
                                  else "NOTHING WAS CHANGED." if code in (126, 127)
                                  else (last.partition(" ")[2] or "THE ACCOUNT WASN'T MADE.").upper())
        self.helper.run(wl.remote_helper(), "PR7OS_REMOTE_HELPER", "account", self.rdp_text, done, stdin=first + "\n")

    def copy(self):
        self.copy_key.setEnabled(False)
        self.rdp_text.setText("YOUR PASSWORD LETS PR7-OS COPY THEM.")
        self.helper.run(wl.remote_helper(), "PR7OS_REMOTE_HELPER", "settings", self.rdp_text,
                        lambda code, last: (self.refresh(), self.rdp_text.setText(
                            "COPIED: THE REMOTE ACCOUNT'S NEXT SIGN-IN HAS YOUR FINISH AND FONT." if code == 0
                            else "NOTHING WAS COPIED.")))

    def anywhere(self):
        key = self.any_key.text()
        self.any_key.setEnabled(False)
        if key == "SET UP":
            self.any_text.setText("YOUR PASSWORD LETS PR7-OS INSTALL TAILSCALE.")
            self.helper.run(wl.anywhere_helper(), "PR7OS_ANYWHERE_HELPER", "install", self.any_text,
                            lambda code, last: (self.refresh(), self.any_key.text() == "SIGN IN" and code == 0
                                                and self.tailscale_up()))
        elif key == "TURN OFF":
            self.win.configure([wl.TAILSCALE, "down"])
            self.refresh()
        else:
            self.tailscale_up()

    def tailscale_up(self):
        self.any_text.setText("OPENING TAILSCALE'S SIGN-IN PAGE IN YOUR BROWSER…")
        self.ts = QProcess(self)
        self.ts.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        opened = []

        def said():
            url = wl.login_url(bytes(self.ts.readAllStandardOutput()).decode(errors="replace"))
            if url and not opened:
                opened.append(url)
                self.win.start(["xdg-open", url])
        self.ts.readyReadStandardOutput.connect(said)
        self.ts.finished.connect(lambda *_: self.refresh())
        self.ts.start(wl.TAILSCALE, ["up", "--timeout=10m"])


# ================================================================== BACKUPS AND DRIVES
class BackupsPage(ui.Page):
    def __init__(self, win: "Window"):
        super().__init__("BACKUPS AND DRIVES", "YOUR BACKUPS (PR7-BK) AND YOUR DRIVES' OWN HEALTH REPORTS.")
        self.win = win
        self.backup_key = ui.button("OPEN PR7-BK", slot=self.backups)
        self.bk = ui.Card("BACKUPS", self.backup_key)
        self.bk_text = self.bk.add(ui.label("", "dim", wrap=True))
        self.drives = ui.Card("DRIVES", ui.button("SEE THE SPACE (PR7-DU)", slot=lambda: self.win.start(["pr7-du"])))
        self.dr_text = self.drives.add(ui.label("", "dim", wrap=True))
        self.add(self.bk)
        self.add(self.drives)
        self.finish()
        self.any = False

    def refresh(self):
        text, warn, self.any = wl.backups_view()
        self.bk_text.setText(text.upper())
        self.bk_text.setProperty("role", "warn" if warn else "dim")
        self.bk_text.style().polish(self.bk_text)
        self.backup_key.setText("OPEN PR7-BK" if self.any else "BACK UP TO A DRIVE")
        text, warn = wl.drives_view()
        self.dr_text.setText(text.upper())
        self.dr_text.setProperty("role", "warn" if warn else "dim")
        self.dr_text.style().polish(self.dr_text)

    def backups(self):
        self.win.start(["pr7-bk"] if self.any else ["pr7-bk", "--new-home-backup"])


# ================================================================== the window
PAGES = [("display", "DISPLAY", DisplayPage, "screen monitor resolution refresh scale hdr night light"),
         ("sound", "SOUND", SoundPage, "volume speakers headphones microphone audio"),
         ("network", "NETWORK", NetworkPage, "wifi wi-fi internet ethernet hotspot airplane firewall tailscale"),
         ("bluetooth", "BLUETOOTH", BluetoothPage, "headphones mouse pair"),
         ("power", "POWER", PowerPage, "sleep screen off battery power button"),
         ("users", "USERS", UsersPage, "accounts password lock sign in"),
         ("defaults", "DEFAULT APPS", DefaultAppsPage, "default apps open with browser terminal file types mime"),
         ("updates", "UPDATES", UpdatesPage, "update upgrade version go back")]
PARAGON = [("appearance", "APPEARANCE", AppearancePage, "finish obsidian aurora font dark light theme"),
           ("remote", "REMOTE ACCESS", RemotePage, "ssh remote desktop rdp tailscale anywhere"),
           ("backups", "BACKUPS AND DRIVES", BackupsPage, "backup drive disk health smart")]


class Window(ui.AppWindow):
    def __init__(self, query=subprocess.run, configure=subprocess.run):
        super().__init__(ui.Mark(ui.icon("paragon-pr7-ss"), "PR7-SS", "SETTINGS"), "SEARCH SETTINGS")
        self.setWindowTitle("PR7-SS Settings")
        self.query, self.configure = query, configure
        self.answers: dict[str, object] = {}
        for title, entries in (("THIS PC", PAGES), ("PARAGON", PARAGON)):
            self.section(title, [(k, t, cls(self), words) for k, t, cls, words in entries])
        self.section("MORE  ·  PLASMA'S OWN PAGES", [(k, t, cmd, words) for k, t, cmd, words in PLASMA])

    def ask(self, kind: str, prompt: str) -> str | None:
        """A question (a password); tests answer through `answers`."""
        if kind in self.answers:
            a = self.answers[kind]
            return a.pop(0) if isinstance(a, list) else a
        text, ok = QInputDialog.getText(self, "PR7-SS", prompt, QLineEdit.EchoMode.Password)
        return text if ok else None


def server_name() -> str:
    import getpass
    import hashlib
    return "Paragon-PR7-SS-" + hashlib.sha1(getpass.getuser().encode()).hexdigest()[:12]


def selftest(out: str) -> int:
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    result = {}
    try:
        app = ui.start_app(["pr7-ss"], "PR7-SS")
        ui.SYNC = True
        w = Window()
        w.show()
        for key in list(w.pages):
            w.choose(key)
            app.processEvents()
        result = {"pages": list(w.pages), "outside": list(w.outside),
                  "screens": [s.name for s in w.pages["display"].screens],
                  "accounts": [a.user for a in core.accounts()], "ok": True}
        w.close()
    except Exception as e:  # noqa: BLE001 - written down for CI
        result = {"ok": False, "error": f"{type(e).__name__}: {e}"}
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(result, fh)
    return 0 if result.get("ok") else 1


def main(argv: list[str]) -> int:
    if argv[:1] == ["--selftest"] and len(argv) == 2:
        return selftest(argv[1])
    page = argv[0] if argv and not argv[0].startswith("-") else "display"
    app = ui.start_app(sys.argv, "PR7-SS")
    from PySide6.QtNetwork import QLocalServer, QLocalSocket
    s = QLocalSocket()
    s.connectToServer(server_name())
    if s.waitForConnected(800):                      # one window: a second start brings it forward on its page
        s.write(page.encode() + b"\n")
        s.flush()
        s.waitForBytesWritten(800)
        return 0
    w = Window()
    w.choose(page if page in w.pages else "display")
    w.show()
    server = QLocalServer(w)
    QLocalServer.removeServer(server_name())
    server.listen(server_name())

    def came():
        c = server.nextPendingConnection()
        if c is None:
            return

        def read():
            asked = bytes(c.readAll()).decode(errors="replace").strip()
            if asked in w.pages:
                w.choose(asked)
            w.showNormal()
            w.raise_()
            w.activateWindow()
        c.readyRead.connect(read)
        if c.bytesAvailable():
            read()
    server.newConnection.connect(came)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
