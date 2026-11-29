"""PR7-OS's "What's new" (PySide6, from the apps' environment): the changelog's sections newer than the version you last
saw, in the updater window's look. Closing it (GOT IT, or the window's own close) marks them seen.

    whats_new.py            the news since you last looked (pr7os-update --whats-new starts it only when there is some)
    whats_new.py --all      the newest release's notes, whatever you've seen (the update window's WHAT'S NEW key)
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pr7os_update as u  # noqa: E402
from window import STYLE  # noqa: E402  (the updater window's look: one style for both)

from PySide6.QtWidgets import QApplication, QHBoxLayout, QLabel, QPushButton, QTextBrowser, QVBoxLayout, QWidget  # noqa: E402,E501


def changelog() -> str:
    try:
        with open(u.CHANGELOG, encoding="utf-8") as fh:
            return fh.read()
    except OSError:
        return ""


def markdown(sections: list[tuple[str, str]]) -> str:
    return "\n\n".join(f"## {v}\n\n{body}" for v, body in sections)


class Window(QWidget):
    def __init__(self, sections: list[tuple[str, str]], newest: str):
        super().__init__()
        self.newest = newest
        self.setWindowTitle("What's new in PR7-OS")
        self.setStyleSheet(STYLE)
        self.resize(720, 560)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 24, 28, 24)
        lay.setSpacing(12)
        title = QLabel("PARAGON PR7-OS  ·  WHAT'S NEW")
        title.setObjectName("title")
        heading = QLabel(f"Paragon PR7-OS {newest}" if len(sections) == 1 else
                         f"Paragon PR7-OS {sections[-1][0]} to {newest}")
        heading.setObjectName("heading")
        self.notes = QTextBrowser()
        self.notes.setOpenExternalLinks(True)
        self.notes.setMarkdown(markdown(sections))
        ok = QPushButton("GOT IT")
        ok.setObjectName("primary")
        ok.clicked.connect(self.close)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(ok)
        for w in (title, heading, self.notes):
            lay.addWidget(w)
        lay.addLayout(row)

    def closeEvent(self, event):                   # however it's closed: these notes are seen
        u.set_seen(self.newest)
        super().closeEvent(event)


def main(argv: list[str]) -> int:
    text = changelog()
    every = u.notes(text)
    if not every:
        return 0
    newest = every[0][0]
    sections = every[:1] if "--all" in argv else u.news(text, u.seen())
    if not sections:
        if not u.seen():                           # the first time: from now on, only what's new
            u.set_seen(newest)
        return 0
    app = QApplication.instance() or QApplication(sys.argv)
    w = Window(sections, newest)
    w.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
