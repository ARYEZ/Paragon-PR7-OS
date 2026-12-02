"""Every app the menu shows that isn't a family app, on the family key (style B): the app's own icon as a glyph in
pearl and onyx greys, its coloured parts in the family red -> orange, on the piano-black key with the gradient rim
(the empty key is drawn by assets.py from the family's theme: usr/share/paragon/key-frame.png).

    key_icons.py THEME_DIR [THEME_DIR ...]     (the apps' Python: PySide6 reads SVG; run by setup_look.py)

Writes <theme>/apps/paragon-keys/<icon>.png (a scalable folder, added to the theme's index.theme) and removes the
same name from the theme's other folders, so the key wins at every size. Breeze itself is never touched (the Paragon
themes are ours). Only icons that are new or whose source changed are drawn again (.stamp).
PR7OS_APPS_DIRS, PR7OS_ICON_DIRS, PR7OS_KEY_FRAME point elsewhere in tests."""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

KEYS = "apps/paragon-keys"
RECIPE = "style-b-1"
SIZE, GLYPH = 256, 150                       # the mock-up's 112 on 192
APPS_DIRS = [Path(p) for p in os.environ.get(
    "PR7OS_APPS_DIRS", "/usr/share/applications:/var/lib/flatpak/exports/share/applications").split(":")]
ICON_DIRS = [Path(p) for p in os.environ.get(
    "PR7OS_ICON_DIRS", "/usr/share/icons:/var/lib/flatpak/exports/share/icons").split(":")]
PIXMAPS = Path(os.environ.get("PR7OS_PIXMAPS", "/usr/share/pixmaps"))
FRAME = Path(os.environ.get("PR7OS_KEY_FRAME", "/usr/share/paragon/key-frame.png"))
# the family's own icons are already keys
OURS = re.compile(r"^(paragon-|pr7os|io\.github\.aryez\.)")   # the family's own (Paragon Photo's too)
ONYX, PEARL = (0x3A, 0x32, 0x38), (0xE8, 0xE8, 0xEA)
RED, ORANGE = (0xDE, 0x06, 0x39), (0xF2, 0x78, 0x1E)


def entry_icon(text: str) -> str | None:
    """The Icon of a .desktop file's main group when the menu shows it (an application, not NoDisplay / Hidden)."""
    main, keys = False, {}
    for line in text.splitlines():
        if line.startswith("["):
            main = line.strip() == "[Desktop Entry]"
            continue
        if main and "=" in line:
            k, v = line.split("=", 1)
            keys.setdefault(k.strip(), v.strip())
    if keys.get("Type", "Application") != "Application":
        return None
    if keys.get("NoDisplay", "").lower() == "true" or keys.get("Hidden", "").lower() == "true":
        return None
    only = keys.get("OnlyShowIn", "")
    if only and "KDE" not in only.split(";"):
        return None
    if "KDE" in keys.get("NotShowIn", "").split(";"):
        return None
    icon = keys.get("Icon", "")
    if not icon or "/" in icon or OURS.match(icon):
        return None
    return icon


def shown_icons() -> list[str]:
    names = set()
    for folder in APPS_DIRS:
        if not folder.is_dir():
            continue
        for f in folder.rglob("*.desktop"):
            try:
                icon = entry_icon(f.read_text(encoding="utf-8", errors="replace"))
            except OSError:
                continue
            if icon:
                names.add(icon)
    return sorted(names)


def source(name: str) -> Path | None:
    """Where the app's own icon is: Breeze's apps (an SVG), else hicolor's biggest, else pixmaps."""
    for base in ICON_DIRS:
        for rel in ("breeze/apps/48", "breeze/apps/64", "breeze/apps/32", "hicolor/scalable/apps"):
            for ext in (".svg", ".svgz"):
                p = base / rel / f"{name}{ext}"
                if p.exists():
                    return p.resolve()
    for base in ICON_DIRS:
        for size in (512, 256, 192, 128, 96, 64, 48, 32):
            p = base / f"hicolor/{size}x{size}/apps/{name}.png"
            if p.exists():
                return p.resolve()
    for ext in (".svg", ".png"):
        p = PIXMAPS / f"{name}{ext}"
        if p.exists():
            return p.resolve()
    return None


def _mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t + .5) for i in range(3))


def duotone(img):
    """Greys -> onyx .. pearl by their lightness, colours -> the family red .. orange by theirs; alpha kept."""
    from PySide6.QtGui import QImage
    img = img.convertToFormat(QImage.Format.Format_ARGB32)
    data = bytearray(img.constBits().tobytes())
    for i in range(0, len(data), 4):
        if not data[i + 3]:
            continue
        b, g, r = data[i], data[i + 1], data[i + 2]
        mx, mn = max(r, g, b), min(r, g, b)
        light = (mx + mn) / 510
        if (mx - mn) / 255 < .18:
            c = _mix(ONYX, PEARL, light)
        else:
            c = _mix(RED, ORANGE, min(1.0, max(0.0, (light - .25) / .6)))
        data[i], data[i + 1], data[i + 2] = c[2], c[1], c[0]
    out = QImage(bytes(data), img.width(), img.height(), img.bytesPerLine(), QImage.Format.Format_ARGB32)
    return out.copy()


def glyph(path: Path, size: int):
    """The icon drawn at `size` (SVGs at that size, pictures scaled smoothly), centred on a transparent square."""
    from PySide6.QtCore import QByteArray, QRectF, Qt
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer
    img = QImage(size, size, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    if path.suffix in (".svg", ".svgz"):
        r = QSvgRenderer(QByteArray(path.read_bytes()))
        if not r.isValid():
            p.end()
            return None
        r.render(p, QRectF(0, 0, size, size))
    else:
        pic = QImage(str(path))
        if pic.isNull():
            p.end()
            return None
        pic = pic.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        p.drawImage((size - pic.width()) // 2, (size - pic.height()) // 2, pic)
    p.end()
    return img


def key_icon(path: Path, frame):
    from PySide6.QtGui import QPainter
    g = glyph(path, GLYPH)
    if g is None:
        return None
    img = frame.copy()
    p = QPainter(img)
    p.drawImage((SIZE - GLYPH) // 2, (SIZE - GLYPH) // 2, duotone(g))
    p.end()
    return img


def add_folder(theme: Path) -> None:
    """The keys' folder in index.theme: scalable from 8 to 512, so one picture serves every size."""
    index = theme / "index.theme"
    text = index.read_text(encoding="utf-8")
    if f"[{KEYS}]" in text:
        return
    text = re.sub(r"(?m)^(Directories=)(.*)$", lambda m: f"{m.group(1)}{KEYS},{m.group(2)}", text, count=1)
    text = text.rstrip("\n") + (f"\n\n[{KEYS}]\nSize=256\nMinSize=8\nMaxSize=512\nType=Scalable\n"
                                "Context=Applications\n")
    index.write_text(text, encoding="utf-8")


def clear_others(theme: Path, name: str) -> None:
    """The theme's own copies of the name in other folders (Breeze's, linked or recoloured) out of the way."""
    for f in theme.glob(f"*/*/{name}.*"):
        if f.parent != theme / KEYS and f.stem == name:
            f.unlink()
    for f in theme.glob(f"*/{name}.*"):
        if f.parent != theme / KEYS and f.stem == name and (f.is_file() or f.is_symlink()):
            f.unlink()


def build(themes: list[Path]) -> list[str]:
    """Draw what's new; returns the names drawn this time."""
    from PySide6.QtGui import QGuiApplication, QImage
    QGuiApplication.instance() or QGuiApplication([])
    frame = QImage(str(FRAME))
    if frame.isNull():
        return []
    frame = frame.scaled(SIZE, SIZE).convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    themes = [t for t in themes if (t / "index.theme").exists()]
    if not themes:
        return []
    first = themes[0] / KEYS
    stamp_file = first / ".stamp"
    try:
        stamp = json.loads(stamp_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        stamp = {}
    if stamp.get("recipe") != RECIPE or not all((t / KEYS).is_dir() for t in themes):
        stamp = {}
    drawn, icons = [], {}
    for name in shown_icons():
        src = source(name)
        if src is None:
            continue
        st = src.stat()
        icons[name] = f"{src}:{int(st.st_mtime)}:{st.st_size}"
        if stamp.get("icons", {}).get(name) == icons[name] and (first / f"{name}.png").exists():
            continue
        img = key_icon(src, frame)
        if img is None:
            icons.pop(name)
            continue
        first.mkdir(parents=True, exist_ok=True)
        img.save(str(first / f"{name}.png"))
        drawn.append(name)
    for t in themes:
        (t / KEYS).mkdir(parents=True, exist_ok=True)
        add_folder(t)
        for name in icons:
            clear_others(t, name)
            if t != themes[0]:                     # the same picture in both finishes' themes
                link = t / KEYS / f"{name}.png"
                if not link.is_symlink():
                    link.unlink(missing_ok=True)
                    link.symlink_to(first / f"{name}.png")
        for old in (t / KEYS).glob("*.png"):       # an app that's gone: its key goes too
            if old.stem not in icons:
                old.unlink()
    stamp_file.write_text(json.dumps({"recipe": RECIPE, "icons": icons}, indent=1), encoding="utf-8")
    return drawn


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 2
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    drawn = build([Path(a) for a in argv])
    print(f"key icons: {len(drawn)} drawn")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
