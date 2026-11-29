"""Paragon PR7-SW: the family's software centre for PR7-OS (PySide6 from the apps' environment), as the approved
mock-up shows: Debian's packages and Flathub's apps in one list, every icon on the family key.

    EXPLORE      search, the family's banner, categories, popular apps
    INSTALLED    what's installed from either
    UPDATES      PR7-OS, Debian and Flathub in one list; UPDATE ALL (a Timeshift snapshot first)
    an app       where it can come from (Debian 13 or Flathub, what each gives), INSTALL / REMOVE / OPEN, screenshots,
                 and the family app that does the same job

    pr7-sw [updates | installed | APP_ID]     opens there; a second start brings the open window forward
    pr7-sw --selftest OUT.json                the real catalogue read and shown offscreen (CI)

Tests replace `Window.query` (tools that read), `Window.start` (programs started), `Window.fetch` (screenshots) and
`Window.runner` (how a job's command runs)."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
for extra in (HERE, HERE.parent / "ui", HERE.parent / "updater", HERE.parent,
              Path("/usr/share/paragon/ui"), Path("/usr/share/paragon/update"), Path("/usr/share/paragon")):
    if extra.is_dir() and str(extra) not in sys.path:
        sys.path.append(str(extra))

import paragon_ui as ui  # noqa: E402
import sw_core as core  # noqa: E402

from PySide6.QtCore import QProcess, QRectF, Qt, QTimer  # noqa: E402
from PySide6.QtGui import QColor, QFont, QIcon, QImage, QPainter, QPen  # noqa: E402
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLineEdit, QVBoxLayout, QWidget  # noqa: E402

theme = ui.theme
FRAME = os.environ.get("PR7OS_KEY_FRAME", "/usr/share/paragon/key-frame.png")
SHOW = 40                                            # tiles a list shows before MORE


# ------------------------------------------------------------------ icons on the family key
class Keys:
    """Each app's icon on the family key (key_icons.py's drawing, the same as the menu's), made once."""

    def __init__(self):
        self.cache: dict[str, QImage] = {}
        self.frame = QImage(FRAME)
        try:
            import key_icons
            self.ki = key_icons
        except ImportError:
            self.ki = None

    def of(self, app: core.App) -> QImage:
        if app.id in self.cache:
            return self.cache[app.id]
        img = QImage()
        if app.sources and app.sources[0].kind == "pr7os":
            img = ui.icon(app.stock_icon)                         # the family's own keys
        elif self.ki is not None and not self.frame.isNull():
            src = Path(app.icon) if app.icon else None
            if src is None and app.stock_icon:
                src = self.ki.source(app.stock_icon)
            if src is not None and src.exists():
                img = self.ki.key_icon(src, self.frame.scaled(256, 256)) or QImage()
        if img.isNull() and app.icon:
            img = QImage(app.icon)
        if img.isNull() and app.stock_icon:
            img = QIcon.fromTheme(app.stock_icon).pixmap(128, 128).toImage()
        self.cache[app.id] = img
        return img


# ------------------------------------------------------------------ jobs: one install / removal / update at a time
class Job:
    def __init__(self, title: str, cmd: list[str], after=None):
        self.title, self.cmd, self.after = title, cmd, after
        self.code: int | None = None
        self.last = ""


class Jobs:
    def __init__(self, win: "Window"):
        self.win = win
        self.queue: list[Job] = []
        self.current: Job | None = None
        self.proc: QProcess | None = None
        self.listeners = []

    def add(self, job: Job) -> None:
        self.queue.append(job)
        self._next()

    def busy_with(self, title: str) -> bool:
        return any(j.title == title for j in self.queue + ([self.current] if self.current else []))

    def _say(self, text: str) -> None:
        for cb in self.listeners:
            cb(self.current, text)

    def _next(self) -> None:
        if self.current is not None or not self.queue:
            return
        self.current = job = self.queue.pop(0)
        self._say(f"{job.title}…")
        if self.win.runner is not None:                     # tests: the command runs as told
            job.code, job.last = self.win.runner(job.cmd)
            self._finish()
            return
        self.proc = QProcess(self.win)
        self.proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.proc.readyReadStandardOutput.connect(self._read)
        self.proc.finished.connect(lambda code, _s=None: self._done(code))
        self.proc.start(job.cmd[0], job.cmd[1:])

    def _read(self) -> None:
        for line in bytes(self.proc.readAllStandardOutput()).decode(errors="replace").replace("\r", "\n").splitlines():
            line = line.strip()
            if not line:
                continue
            word, _, rest = line.partition(" ")
            shown = rest if word in ("STEP", "ERROR", "DONE", "LOG") else line
            if word != "LOG" and shown:
                self._say(shown[:120])
            self.current.last = line

    def _done(self, code: int) -> None:
        self._read()
        self.current.code = code
        self._finish()

    def _finish(self) -> None:
        job, self.current = self.current, None
        ok = job.code == 0
        self._say("" if ok else ("NOTHING WAS CHANGED (NO PASSWORD GIVEN)." if job.code in (126, 127) else
                                 (job.last.partition(" ")[2] or job.last or "IT DIDN'T WORK.").upper()[:160]))
        if job.after:
            job.after(ok)
        self.win.installed_changed()
        self._next()


# ------------------------------------------------------------------ tiles
class Tile(QFrame):
    def __init__(self, win: "Window", app: core.App):
        super().__init__()
        self.win, self.app = win, app
        self.setProperty("role", "card")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 14, 14, 14)
        lay.setSpacing(14)
        lay.addWidget(ui.Pic(win.keys.of(app), 64))
        v = QVBoxLayout()
        v.setSpacing(4)
        v.addWidget(ui.shrinkable(ui.label(app.name.upper(), "big")))
        family = core.family_for(app)
        what = app.summary.upper()[:70]
        if family and app.sources[0].kind != "pr7os":
            what = (what[:40] + "  ·  " if what else "") + f"PR7-{family} DOES THIS"
        v.addWidget(ui.shrinkable(ui.label(what, "dim")))
        avg, n = core.rating_for(app, win.ratings)
        if n:
            v.addWidget(stars_label(avg, n))
        chips = QHBoxLayout()
        chips.setSpacing(6)
        for s in app.sources:
            chips.addWidget(ui.Chip({"debian": "DEBIAN", "pr7os": "PR7-OS"}.get(s.kind, s.kind.upper()),
                                    s.kind == "pr7os"))
        chips.addStretch(1)
        v.addLayout(chips)
        lay.addLayout(v, 1)
        self.key = ui.button("", slot=self.act)
        lay.addWidget(self.key, 0, Qt.AlignmentFlag.AlignVCenter)
        self.update_key()

    def update_key(self) -> None:
        state = self.win.state_of(self.app)
        self.key.setText(state)
        self.key.setProperty("kind", "primary" if state == "INSTALL" else "")
        self.key.style().unpolish(self.key)
        self.key.style().polish(self.key)
        self.key.setEnabled(state not in ("WORKING…",))

    def act(self) -> None:
        state = self.win.state_of(self.app)
        if state == "INSTALL":
            self.win.install(self.app, self.app.sources[0])
        elif state == "OPEN" or state == "INSTALLED":
            self.win.open_app_program(self.app)
        self.update_key()

    def mousePressEvent(self, e):
        self.win.show_app(self.app)


def stars_label(avg: float, n: int, big: bool = False):
    """★★★★☆ 4.6 · 128 REVIEWS, the stars in the family's orange."""
    full = int(round(avg))
    lab = ui.label(f"<span style='color:{theme.LED_ORANGE}'>{'★' * full}</span>"
                   f"<span style='color:{theme.PANEL_EDGE}'>{'★' * (5 - full)}</span>"
                   f"  {avg:.1f}  ·  {n} REVIEW{'S' if n != 1 else ''}", "dim")
    lab.setTextFormat(Qt.TextFormat.RichText)
    if big:
        lab.setStyleSheet(f"font-size: {ui.px(18)}px;")
    return lab


def grid(tiles: list[QWidget]) -> QGridLayout:
    g = QGridLayout()
    g.setSpacing(14)
    for i, t in enumerate(tiles):
        g.addWidget(t, i // 2, i % 2)
    return g


# ------------------------------------------------------------------ pages
class ExplorePage(ui.Page):
    def __init__(self, win: "Window"):
        super().__init__("EXPLORE", "DEBIAN'S PACKAGES AND FLATHUB'S APPS IN ONE LIST; EVERY ICON ON THE FAMILY KEY.")
        self.win = win
        self.find = QLineEdit()
        self.find.setPlaceholderText("SEARCH DEBIAN AND FLATHUB  ·  NAMES, WHAT IT DOES, FILE TYPES")
        self.find.setMinimumHeight(40)
        self.find.returnPressed.connect(lambda: self.win.search_for(self.find.text()))
        self.add(self.find)
        self.banner = self.add(self._banner())
        cats = QHBoxLayout()
        for key, text, _ in core.CATEGORIES[:6]:
            b = ui.button(text.split(" AND ")[0] if len(text) > 16 else text, slot=lambda k=key: self.win.choose(k))
            b.setMinimumHeight(38)
            cats.addWidget(ui.shrinkable(b))
        self.add(cats)
        self.add(ui.label("POPULAR", "section"))
        self.grid_box = QWidget()
        self.grid_lay = QVBoxLayout(self.grid_box)
        self.grid_lay.setContentsMargins(0, 0, 0, 0)
        self.add(self.grid_box)
        self.finish()

    def _banner(self) -> QFrame:
        f = QFrame()
        f.setStyleSheet(f"QFrame {{ border-radius: 14px; background: {theme.qss_gradient(theme.DIM)}; }}"
                        " QLabel { background: transparent; color: white; }")
        f.setCursor(Qt.CursorShape.PointingHandCursor)
        f.mousePressEvent = lambda e: self.win.choose("family")
        h = QHBoxLayout(f)
        h.setContentsMargins(24, 18, 24, 18)
        v = QVBoxLayout()
        t = ui.label("THE PARAGON FAMILY")
        t.setStyleSheet(f"font-size: {ui.px(26)}px; letter-spacing: 1px;")
        v.addWidget(t)
        fam = core.family_apps()
        v.addWidget(ui.label(f"{len(fam)} APPS  ·  ALL INSTALLED  ·  KEPT UP TO DATE BY PR7-OS UPDATE"))
        h.addLayout(v)
        h.addStretch(1)
        for a in fam[:8]:
            h.addWidget(ui.Pic(ui.icon(a.stock_icon), 52))
        return f

    def refresh(self):
        while self.grid_lay.count():
            ui._drop(self.grid_lay.takeAt(0))
        if self.win.apps is None:
            self.grid_lay.addWidget(ui.label("READING THE CATALOGUE…", "dim"))
            return
        if not self.win.apps:
            self.grid_lay.addWidget(ui.label("NO CATALOGUE YET: DEBIAN'S AND FLATHUB'S LISTS ARRIVE WITH THEIR FIRST "
                                             "UPDATE (UPDATES > CHECK NOW).", "dim", wrap=True))
            return
        self.grid_lay.addLayout(grid([Tile(self.win, a) for a in core.popular(self.win.apps)]))


class ListPage(ui.Page):
    """A list of apps (a category, a source, installed, search results), SHOW at a time."""

    def __init__(self, win: "Window", title: str, sub: str, fill):
        super().__init__(title, sub)
        self.win, self.fill_with, self.shown = win, fill, SHOW
        self.box = QWidget()
        self.box_lay = QVBoxLayout(self.box)
        self.box_lay.setContentsMargins(0, 0, 0, 0)
        self.add(self.box)
        self.more = ui.button("MORE", slot=self._more)
        self.finish([self.more])

    def _more(self):
        self.shown += SHOW
        self.refresh(keep=True)

    def refresh(self, keep: bool = False):
        if not keep:
            self.shown = SHOW
        while self.box_lay.count():
            ui._drop(self.box_lay.takeAt(0))
        if self.win.apps is None:
            self.box_lay.addWidget(ui.label("READING THE CATALOGUE…", "dim"))
            self.more.hide()
            return
        apps = self.fill_with()
        if not apps:
            self.box_lay.addWidget(ui.label("NOTHING HERE YET.", "dim"))
        self.box_lay.addLayout(grid([Tile(self.win, a) for a in apps[:self.shown]]))
        self.more.setVisible(len(apps) > self.shown)
        self.count = len(apps)


class Shot(QWidget):
    """A screenshot (downloaded once into the cache), or its place while it comes."""

    def __init__(self, title: str):
        super().__init__()
        self.title, self.img = title, QImage()
        self.setFixedSize(300, 180)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        p.setPen(QPen(QColor(theme.PANEL_EDGE), 1))
        p.setBrush(QColor("#141116"))
        p.drawRoundedRect(r, 10, 10)
        if not self.img.isNull():
            img = self.img.scaled(int(r.width()) - 8, int(r.height()) - 8, Qt.AspectRatioMode.KeepAspectRatio,
                                  Qt.TransformationMode.SmoothTransformation)
            p.drawImage(int(r.center().x() - img.width() / 2), int(r.center().y() - img.height() / 2), img)
            return
        p.setPen(QColor(theme.TEXT_DIM))
        p.setFont(QFont(ui.FONT, ui.px(11)))
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, self.title)


class AppPage(ui.Page):
    def __init__(self, win: "Window"):
        super().__init__("", "")
        self.win = win
        self.app: core.App | None = None
        self.chosen = ""
        head = QHBoxLayout()
        head.setSpacing(20)
        self.pic = ui.Pic(None, 112)
        head.addWidget(self.pic)
        v = QVBoxLayout()
        self.name = ui.label("")
        self.name.setStyleSheet(f"font-size: {ui.px(34)}px;")
        self.meta = ui.label("", "dim", wrap=True)
        self.chips = QHBoxLayout()
        v.addWidget(self.name)
        v.addWidget(self.meta)
        v.addLayout(self.chips)
        head.addLayout(v, 1)
        self.remove_key = ui.button("REMOVE", slot=self.remove)
        self.key = ui.button("INSTALL", True, slot=self.act)
        self.key.setMinimumWidth(150)
        head.addWidget(self.remove_key, 0, Qt.AlignmentFlag.AlignVCenter)
        head.addWidget(self.key, 0, Qt.AlignmentFlag.AlignVCenter)
        self.lay.insertLayout(0, head)
        self.title.hide()
        self.status = self.add(ui.label("", "warn", wrap=True))
        self.note = self.add(QFrame())
        self.note.setStyleSheet(f"QFrame {{ border-radius: 10px; border: 1px solid {theme.ACCENT}; background: "
                                "transparent; } QLabel { border: none; }")
        nl = QHBoxLayout(self.note)
        nl.setContentsMargins(14, 10, 14, 10)
        self.note_pic = ui.Pic(None, 40)
        self.note_text = ui.label("")
        self.note_family = ""
        self.note_key = ui.button("OPEN", slot=lambda: self.win.start([f"pr7-{self.note_family.lower()}"]))
        nl.addWidget(self.note_pic)
        nl.addSpacing(8)
        nl.addWidget(self.note_text, 1)
        nl.addWidget(self.note_key)
        self.shots_row = QHBoxLayout()
        self.shots_row.setSpacing(14)
        self.add(self.shots_row)
        self.where = ui.Card("INSTALL FROM")
        self.about = ui.Card("ABOUT")
        self.add(ui.pair(self.where, self.about))
        self.desc = self.add(ui.label("", "dim", wrap=True))
        self.reviews = self.add(ui.Card("REVIEWS"))
        self.finish([ui.button("BACK", slot=self.win.back)])
        win.jobs.listeners.append(self._job_said)

    def _job_said(self, job, text):
        if job is not None and self.app is not None and self.app.name.upper() in job.title:
            self.status.setText(text)

    def show_app(self, app: core.App):
        self.app = app
        here = self.win.installed_kind(app)
        self.chosen = here or app.sources[0].kind
        self.pic.set_image(self.win.keys.of(app))
        self.name.setText(app.name.upper())
        bits = [app.summary.upper()[:80], app.developer.upper(), app.license.upper()[:30]]
        self.meta.setText("  ·  ".join(b for b in bits if b))
        while self.chips.count():
            ui._drop(self.chips.takeAt(0))
        for c in app.categories[:4]:
            self.chips.addWidget(ui.Chip(c.upper()))
        self.chips.addStretch(1)
        family = core.family_for(app)
        self.note.setVisible(bool(family) and app.sources[0].kind != "pr7os")
        if family:
            self.note_pic.set_image(ui.icon(f"paragon-pr7-{family.lower()}"))
            what = core.FAMILY_NAMES.get(family, "this")
            self.note_text.setText(f"IN THE FAMILY: PR7-{family} DOES {what.upper()} AND IS INSTALLED. INSTALL THIS "
                                   "TOO IF YOU LIKE.")
            self.note_family = family
            self.note_key.setText(f"OPEN PR7-{family}")
        while self.shots_row.count():
            ui._drop(self.shots_row.takeAt(0))
        self.shots = []
        for i, url in enumerate(app.screenshots[:3]):
            s = Shot(f"SCREENSHOT {i + 1}")
            self.shots.append(s)
            self.shots_row.addWidget(s)
            self.win.fetch_shot(url, s)
        self.shots_row.addStretch(1)
        self.desc.setText(app.description)
        self.status.setText("")
        self._reviews()
        self._sources()
        self._about()
        self.sync()

    def _reviews(self):
        """The average from the day's star table, then the app's best reviews (read anonymously)."""
        self.reviews.clear()
        avg, n = core.rating_for(self.app, self.win.ratings)
        self.reviews.add(stars_label(avg, n, big=True) if n else ui.label("NO REVIEWS YET.", "dim"))
        if not n or self.win.http is None:
            return
        app = self.app
        ui.background(lambda: core.reviews(app, self.win.http), lambda found: self.app is app and self._show(found))

    def _show(self, found):
        import time
        for r in found if isinstance(found, list) else []:
            box = QVBoxLayout()
            box.setSpacing(2)
            head = ui.label(f"<span style='color:{theme.LED_ORANGE}'>{'★' * r.stars}</span>"
                            f"<span style='color:{theme.PANEL_EDGE}'>{'★' * (5 - r.stars)}</span>  "
                            f"{r.summary.upper()}")
            head.setTextFormat(Qt.TextFormat.RichText)
            box.addWidget(head)
            box.addWidget(ui.label(r.text, "dim", wrap=True))
            when = time.strftime("%d %b %Y", time.localtime(r.when)).upper() if r.when else ""
            box.addWidget(ui.label("  ·  ".join(b for b in (r.who.upper(), when,
                                                             f"VERSION {r.version}" if r.version else "") if b), "dim"))
            self.reviews.add(box)

    def _sources(self):
        self.where.clear()
        self.rows = {}
        words = {"debian": "SECURITY UPDATES FROM DEBIAN  ·  USES THE SYSTEM'S LIBRARIES",
                 "pr7os": "PART OF PR7-OS  ·  UPDATED WITH IT"}
        for s in self.app.sources:
            f = QWidget()
            g = QGridLayout(f)
            g.setContentsMargins(0, 4, 0, 4)
            g.setHorizontalSpacing(14)
            dot = ui.Dot(s.kind == self.chosen)
            dot.clicked.connect(lambda k=s.kind: self._pick(k))
            g.addWidget(dot, 0, 0, 2, 1)
            g.addWidget(ui.label({"debian": "DEBIAN 13", "pr7os": "PR7-OS"}.get(s.kind, s.kind.upper())), 0, 1)
            g.addWidget(ui.label(words.get(s.kind, "THE NEWEST VERSION SOONER  ·  RUNS IN ITS OWN SANDBOX"), "dim"),
                        1, 1)
            version = ui.label(s.version, "dim")
            size = ui.label("", "dim")
            g.addWidget(version, 0, 2, Qt.AlignmentFlag.AlignRight)
            g.addWidget(size, 1, 2, Qt.AlignmentFlag.AlignRight)
            g.setColumnStretch(1, 1)
            self.rows[s.kind] = (dot, version, size)
            self.where.add(f)
            if s.kind == "debian":
                ui.background(lambda s=s: core.deb_info(s.ref, self.win.query),
                              lambda info, v=version, z=size: isinstance(info, dict) and (
                                  v.setText(info["candidate"]), z.setText(f"{info['size_mb']} MB" if info["size_mb"]
                                                                          else "")))

    def _pick(self, kind: str):
        if self.win.installed_kind(self.app):
            return                                       # installed from one already: remove it first
        self.chosen = kind
        for k, (dot, _, _) in self.rows.items():
            dot.on = k == kind
            dot.update()

    def _about(self):
        self.about.clear()
        a = self.app
        if a.homepage:
            self.about.row("WEBSITE", ui.button(a.homepage.split("//")[-1].strip("/").upper()[:36],
                                                slot=lambda: self.win.start(["xdg-open", a.homepage])))
        if a.mediatypes:
            self.about.row("OPENS", ", ".join(m.split("/")[-1].upper() for m in a.mediatypes[:4]))
        self.about.row("ID", a.id)

    def sync(self):
        """The keys as things stand (installed or not, a job under way)."""
        if self.app is None:
            return
        state = self.win.state_of(self.app)
        here = self.win.installed_kind(self.app)
        self.key.setText("OPEN" if here else state)
        self.key.setEnabled(state != "WORKING…")
        self.remove_key.setVisible(bool(here) and here != "pr7os")
        self.remove_key.setEnabled(state != "WORKING…")

    def act(self):
        if self.win.installed_kind(self.app):
            self.win.open_app_program(self.app)
        else:
            self.win.install(self.app, self.app.source(self.chosen))
        self.sync()

    def remove(self):
        here = self.win.installed_kind(self.app)
        if here and self.win.confirm(f"REMOVE {self.app.name.upper()}?"):
            self.win.remove(self.app, self.app.source(here))
        self.sync()


class UpdatesPage(ui.Page):
    def __init__(self, win: "Window"):
        super().__init__("UPDATES", "PR7-OS, DEBIAN AND FLATHUB IN ONE LIST: ONE KEY UPDATES THEM ALL.")
        self.win = win
        self.all_key = ui.button("UPDATE ALL", True, slot=self.update_all)
        self.list = ui.Card("CHECKING…", self.all_key)
        self.how = ui.Card("HOW UPDATES HAPPEN")
        self.last = ui.Card("RECENTLY")
        self.add(self.list)
        self.add(ui.pair(self.how, self.last))
        self.status = self.add(ui.label("", "warn", wrap=True))
        self.finish([ui.button("CHECK NOW", slot=lambda: self.refresh(fetch=True))])
        self.found: dict[str, list] = {}
        win.jobs.listeners.append(lambda job, text: job is not None and job.title.startswith("UPDATING")
                                  and self.status.setText(text))
        self.how.row("SNAPSHOT FIRST", "TIMESHIFT  ·  GO BACK IF SOMETHING BREAKS")
        self.how.row("SECURITY FIXES", "INSTALLED BY THEMSELVES EVERY DAY")
        self.how.row("PR7-OS", "CHECKED EVERY DAY")

    def refresh(self, fetch: bool = False):
        self.list.title.setText("CHECKING…")
        self.all_key.setEnabled(False)
        self.list.clear()

        def work():
            found = {"pr7os": [], "debian": core.apt_upgradable(self.win.query),
                     "flatpak": core.flatpak_updates(self.win.query)}
            try:
                import pr7os_update as u
                info = u.latest()
                have = u.installed()
                if have and not u.is_older(info, have) and u.pending(info["manifest"], have):
                    found["pr7os"] = [core.Update(f"PR7-OS {info['version']}", u.current_version(have),
                                                  info["version"], "PR7-OS")]
            except Exception:  # noqa: BLE001 - offline: the rest still shows
                pass
            return found
        if fetch:
            self.win.refresh_catalogues()
            self.win.jobs.add(Job("REFRESHING THE LISTS", ["pkexec", core.HELPER, "refresh"],
                                  lambda ok: ui.background(work, self._show)))
        else:
            ui.background(work, self._show)
        self.last.clear()
        for when, what in core.history():
            self.last.row(when[:16], what)

    def _show(self, found):
        if isinstance(found, Exception):
            found = {}
        self.found = found
        items = found.get("pr7os", []) + found.get("debian", []) + found.get("flatpak", [])
        self.list.title.setText(f"{len(items)} UPDATE{'S' if len(items) != 1 else ''}" if items else "UP TO DATE")
        self.all_key.setEnabled(bool(items))
        self.win.set_update_count(len(items))
        self.list.clear()
        for u in items[:30]:
            app = self.win.app_for(u)
            pic = ui.Pic(self.win.keys.of(app) if app else ui.icon("paragon-pr7-os" if u.where == "PR7-OS"
                                                                    else "paragon-pr7-sw"), 44)
            row = QHBoxLayout()
            row.setSpacing(14)
            row.addWidget(pic)
            v = QVBoxLayout()
            v.addWidget(ui.label((app.name if app else u.name).upper() +
                                 (f"  {u.old} → {u.new}" if u.old else f"  {u.new}")))
            note = core.release_notes(app) if u.where == "FLATHUB" else ""
            v.addWidget(ui.label("THE FAMILY'S APPS, LOOK AND SETTINGS  ·  WHAT'S NEW" if u.where == "PR7-OS"
                                 else note or u.name, "dim", wrap=bool(note)))
            row.addLayout(v, 1)
            row.addWidget(ui.Chip(u.where, u.where == "PR7-OS"))
            if u.size:
                row.addWidget(ui.label(u.size, "dim"))
            self.list.add(row)
        if len(items) > 30:
            self.list.add(ui.label(f"AND {len(items) - 30} MORE", "dim"))

    def update_all(self):
        """PR7-OS first (its helper takes the snapshot), then Debian's (another snapshot only if needed), then Flatpak."""
        self.all_key.setEnabled(False)
        if self.found.get("pr7os"):
            self.win.jobs.add(Job("UPDATING PR7-OS", ["pkexec", "/usr/libexec/paragon/pr7os-update-helper"]))
        if self.found.get("debian"):
            self.win.jobs.add(Job("UPDATING DEBIAN'S PACKAGES", ["pkexec", core.HELPER, "upgrade"]))
        if self.found.get("flatpak"):
            self.win.jobs.add(Job("UPDATING FLATPAK APPS", ["flatpak", "update", "-y", "--noninteractive"]))
        self.win.jobs.add(Job("UPDATING: DONE", ["true"], lambda ok: self.refresh()))


# ------------------------------------------------------------------ the window
class Window(ui.AppWindow):
    def __init__(self, query=subprocess.run, load=core.load, http=core._http):
        super().__init__(ui.Mark(ui.icon("paragon-pr7-sw"), "PR7-SW", "SOFTWARE"), "SEARCH APPS")
        self.setWindowTitle("PR7-SW Software")
        self.query = query
        self.runner = None                              # tests: run a job's command themselves
        self.fetch = self._download                     # tests: no network
        self.http = http                                # reviews and stars (ODRS); tests stand in (or None)
        self.ratings: dict = {}
        self.answers: dict[str, object] = {}
        self.apps: dict[str, core.App] | None = None
        self.debs: dict[str, str] = {}
        self.flatpaks: dict[str, str] = {}
        self.keys = Keys()
        self.jobs = Jobs(self)
        self.history: list[str] = []
        self.explore = ExplorePage(self)
        self.installed_page = ListPage(self, "INSTALLED", "WHAT'S ON THIS PC, FROM DEBIAN OR FLATHUB.",
                                       lambda: core.installed_apps(self.apps, self.debs, self.flatpaks))
        self.updates = UpdatesPage(self)
        self.section("SOFTWARE", [("explore", "EXPLORE", self.explore), ("installed", "INSTALLED", self.installed_page),
                                  ("updates", "UPDATES", self.updates)])
        cats = [(k, t, ListPage(self, t, "", lambda c=c: core.in_category(self.apps, c))) for k, t, c in core.CATEGORIES]
        cats.append(("family", "THE PARAGON FAMILY", ListPage(
            self, "THE PARAGON FAMILY", "ALL INSTALLED WITH PR7-OS, AND KEPT UP TO DATE BY ITS UPDATES.",
            lambda: core.family_apps())))
        self.section("CATEGORIES", cats)
        self.section("WHERE FROM", [
            ("debian", "DEBIAN 13", ListPage(self, "DEBIAN 13", "PACKAGES FROM DEBIAN: SECURITY UPDATES FROM DEBIAN.",
                                             lambda: core.from_source(self.apps, "debian"))),
            ("flathub", "FLATHUB", ListPage(self, "FLATHUB", "APPS FROM FLATHUB: THE NEWEST VERSIONS, EACH IN ITS OWN "
                                            "SANDBOX.", lambda: core.from_source(self.apps, "flathub")))])
        self.results = ListPage(self, "SEARCH", "", lambda: core.search(self.apps, self.query_text))
        self.app_page = AppPage(self)
        self.stack.addWidget(self.results)
        self.stack.addWidget(self.app_page)
        self.query_text = ""
        self.search.textChanged.disconnect()
        self.debounce = QTimer(self)
        self.debounce.setSingleShot(True)
        self.debounce.timeout.connect(lambda: self.search_for(self.search.text()))
        self.search.textChanged.connect(lambda _t: self.debounce.start(250))
        self.search.returnPressed.connect(lambda: self.search_for(self.search.text()))
        self.loader = load
        self.read_installed()
        ui.background(self.loader, self._loaded)
        if core.flatpak_catalogue_stale():              # Flathub's catalogue, fetched again once a day (then re-read)
            self.refresh_catalogues()
        self.load_ratings()

    def load_ratings(self):
        if self.http is None:
            return
        ui.background(lambda: core.ratings(self.http), self._rated)

    def _rated(self, table):
        if isinstance(table, dict) and table:
            self.ratings = table
            page = self.stack.currentWidget()
            if page is not self.app_page and hasattr(page, "refresh"):
                page.refresh()

    def refresh_catalogues(self):
        ui.background(lambda: core.refresh_flatpak_catalogue(self.query),
                      lambda ok: ok is True and ui.background(self.loader, self._loaded))

    # ---- the catalogue and what's installed
    def _loaded(self, apps):
        self.apps = apps if isinstance(apps, dict) else {}
        page = self.stack.currentWidget()
        if hasattr(page, "refresh"):
            page.refresh()
        if self.pending_app:
            self.open_id(self.pending_app)

    pending_app = ""

    def read_installed(self):
        self.debs = core.installed_debs(self.query)
        self.flatpaks = core.installed_flatpaks(self.query)

    def installed_changed(self):
        self.read_installed()
        page = self.stack.currentWidget()
        if page is self.app_page:
            page.sync()
        else:
            for t in page.findChildren(Tile):
                t.update_key()

    def installed_kind(self, app: core.App) -> str:
        if app.sources and app.sources[0].kind == "pr7os":
            return "pr7os"
        return core.installed_from(app, self.debs, self.flatpaks)

    def state_of(self, app: core.App) -> str:
        if self.jobs.busy_with(f"INSTALLING {app.name.upper()}") or self.jobs.busy_with(f"REMOVING {app.name.upper()}"):
            return "WORKING…"
        return "OPEN" if self.installed_kind(app) else "INSTALL"

    def app_for(self, u: core.Update) -> core.App | None:
        if not self.apps:
            return None
        for a in self.apps.values():
            if any(s.ref == u.name for s in a.sources):
                return a
        return None

    # ---- actions
    def install(self, app: core.App, src: core.Source):
        self.jobs.add(Job(f"INSTALLING {app.name.upper()}", core.install_command(src)))

    def remove(self, app: core.App, src: core.Source):
        self.jobs.add(Job(f"REMOVING {app.name.upper()}", core.remove_command(src)))

    def open_app_program(self, app: core.App):
        here = self.installed_kind(app)
        self.start([app.id] if here == "pr7os" else core.open_command(app, here))

    def confirm(self, question: str) -> bool:
        if "confirm" in self.answers:
            return bool(self.answers["confirm"])
        from PySide6.QtWidgets import QMessageBox
        return QMessageBox.question(self, "PR7-SW", question) == QMessageBox.StandardButton.Yes

    def set_update_count(self, n: int):
        self.items["updates"].set_text(f"UPDATES  ·  {n}" if n else "UPDATES")

    # ---- moving around
    def show_app(self, app: core.App):
        self.history.append(self.current)
        for it in self.items.values():
            it.chosen = False
            it.update()
        self.app_page.show_app(app)
        self.stack.setCurrentWidget(self.app_page)

    def open_id(self, app_id: str):
        if self.apps is None:
            self.pending_app = app_id
            return
        self.pending_app = ""
        app = (self.apps or {}).get(core.key_of(app_id))
        if app is not None:
            self.show_app(app)
        else:
            self.search_for(app_id.split(".")[-1])

    def back(self):
        self.choose(self.history.pop() if self.history and self.history[-1] else "explore")

    def search_for(self, text: str):
        text = text.strip()
        if not text:
            return
        self.query_text = text
        self.results.title.setText(f"\"{text.upper()}\"")
        for it in self.items.values():
            it.chosen = False
            it.update()
        self.current = ""
        self.results.refresh()
        self.results.sub.setText(f"{getattr(self.results, 'count', 0)} APPS FOUND IN DEBIAN AND FLATHUB.")
        self.stack.setCurrentWidget(self.results)

    # ---- screenshots
    def fetch_shot(self, url: str, shot: Shot):
        if self.fetch is None:
            return
        ui.background(lambda: self.fetch(url), lambda path: isinstance(path, str) and path and
                      (setattr(shot, "img", QImage(path)), shot.update()))

    @staticmethod
    def _download(url: str) -> str:
        import urllib.request
        folder = os.path.join(core.CACHE, "shots")
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, hashlib.sha1(url.encode()).hexdigest() + ".png")
        if not os.path.exists(path):
            req = urllib.request.Request(url, headers={"User-Agent": "Paragon-PR7-SW"})
            with urllib.request.urlopen(req, timeout=30) as r, open(path + ".part", "wb") as fh:
                fh.write(r.read(20_000_000))
            os.replace(path + ".part", path)
        return path


def server_name() -> str:
    import getpass
    return "Paragon-PR7-SW-" + hashlib.sha1(getpass.getuser().encode()).hexdigest()[:12]


def selftest(out: str) -> int:
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    try:
        app = ui.start_app(["pr7-sw"], "PR7-SW")
        ui.SYNC = True
        w = Window()
        w.fetch = None
        w.show()
        for key in list(w.pages):
            if key != "updates":
                w.choose(key)
                app.processEvents()
        apps = w.apps or {}
        result = {"ok": True, "apps": len(apps), "ratings": len(w.ratings), "debian": len(core.from_source(apps, "debian")),
                  "flathub": len(core.from_source(apps, "flathub")),
                  "installed": len(core.installed_apps(apps, w.debs, w.flatpaks)),
                  "family": len(core.family_apps()), "files": [p for p, _ in core.catalogue_files()]}
        w.close()
    except Exception as e:  # noqa: BLE001 - written down for CI
        result = {"ok": False, "error": f"{type(e).__name__}: {e}"}
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(result, fh)
    return 0 if result.get("ok") else 1


def main(argv: list[str]) -> int:
    if argv[:1] == ["--selftest"] and len(argv) == 2:
        return selftest(argv[1])
    if argv[:1] == ["--app"] and len(argv) == 2:
        argv = [argv[1]]
    where = argv[0] if argv else "explore"
    app = ui.start_app(sys.argv, "PR7-SW")
    from PySide6.QtNetwork import QLocalServer, QLocalSocket
    s = QLocalSocket()
    s.connectToServer(server_name())
    if s.waitForConnected(800):
        s.write(where.encode() + b"\n")
        s.flush()
        s.waitForBytesWritten(800)
        return 0
    w = Window()

    def go(to: str):
        if to in w.pages:
            w.choose(to)
        else:
            w.choose("explore")
            w.open_id(to)
    go(where)
    w.show()
    server = QLocalServer(w)
    QLocalServer.removeServer(server_name())
    server.listen(server_name())

    def came():
        c = server.nextPendingConnection()
        if c is None:
            return

        def read():
            go(bytes(c.readAll()).decode(errors="replace").strip() or "explore")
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
