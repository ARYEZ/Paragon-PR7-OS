"""Every other app's icon on the family key (style B), drawn by key_icons.py from real Breeze icons."""
import colorsys
import importlib.util
import os
from pathlib import Path

from PySide6.QtGui import QColor, QImage

HERE = Path(__file__).resolve().parent
STATIC = HERE.parents[0] / "pr7os/static"
BREEZE = HERE / "data/breeze"


def family(c) -> bool:
    r, g, b = c.redF(), c.greenF(), c.blueF()
    if max(r, g, b) - min(r, g, b) < .12:
        return True
    h = colorsys.rgb_to_hls(r, g, b)[0] * 360
    return h >= 315 or h <= 45


def setup(tmp_path, monkeypatch, qapp):
    from pr7os import assets
    icons, apps = tmp_path / "icons", tmp_path / "apps"
    for t in ("breeze", "Paragon", "Paragon-Dark"):
        (icons / t / "apps/48").mkdir(parents=True)
        (icons / t / "index.theme").write_text(f"[Icon Theme]\nName={t}\nDirectories=apps/48\n\n[apps/48]\nSize=48\n"
                                                "Type=Fixed\nContext=Applications\n")
    for name in ("plasmadiscover", "konqueror"):
        (icons / "breeze/apps/48" / f"{name}.svg").write_bytes((BREEZE / f"{name}.svg").read_bytes())
        (icons / "Paragon/apps/48" / f"{name}.svg").symlink_to(icons / "breeze/apps/48" / f"{name}.svg")
    png = icons / "hicolor/128x128/apps/firefox-esr.png"              # a hicolor-only picture (Firefox's kind)
    png.parent.mkdir(parents=True)
    pic = QImage(128, 128, QImage.Format.Format_ARGB32)
    pic.fill(0xFF2A6FDB)                                               # blue: it has to come out red / orange
    pic.save(str(png))
    apps.mkdir()
    (apps / "org.kde.discover.desktop").write_text("[Desktop Entry]\nType=Application\nName=Discover\n"
                                                   "Icon=plasmadiscover\nExec=plasma-discover\n")
    (apps / "firefox-esr.desktop").write_text("[Desktop Entry]\nName=Firefox\nIcon=firefox-esr\nExec=firefox\n")
    (apps / "org.kde.konqueror.desktop").write_text("[Desktop Entry]\nName=Konqueror\nIcon=konqueror\n"
                                                    "NoDisplay=true\n")              # hidden: no key
    (apps / "pr7-e.desktop").write_text("[Desktop Entry]\nName=PR7-E\nIcon=paragon-pr7-e\n")   # already a key
    (apps / "photo.desktop").write_text("[Desktop Entry]\nName=Paragon Photo\nIcon=io.github.aryez.paragonphoto\n")
    svg = icons / "hicolor/scalable/apps/io.github.aryez.paragonphoto.svg"   # a family app: keeps its own icon
    svg.parent.mkdir(parents=True)
    svg.write_bytes((BREEZE / "plasmadiscover.svg").read_bytes())
    (apps / "gnome-only.desktop").write_text("[Desktop Entry]\nName=G\nIcon=konqueror\nOnlyShowIn=GNOME;\n")
    frame = tmp_path / "key-frame.png"
    assets.key_frame(512).save(str(frame))
    monkeypatch.setenv("PR7OS_APPS_DIRS", str(apps))
    monkeypatch.setenv("PR7OS_ICON_DIRS", str(icons))
    monkeypatch.setenv("PR7OS_PIXMAPS", str(tmp_path / "pixmaps"))
    monkeypatch.setenv("PR7OS_KEY_FRAME", str(frame))
    spec = importlib.util.spec_from_file_location("key_icons_t", STATIC / "key_icons.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod, icons, apps


def test_shown_apps_get_the_family_key(tmp_path, monkeypatch, qapp):
    mod, icons, apps = setup(tmp_path, monkeypatch, qapp)
    themes = [icons / "Paragon", icons / "Paragon-Dark"]
    assert sorted(mod.build(themes)) == ["firefox-esr", "plasmadiscover"]
    keys = icons / "Paragon/apps/paragon-keys"
    assert sorted(p.name for p in keys.glob("*.png")) == ["firefox-esr.png", "plasmadiscover.png"]
    for name in ("firefox-esr", "plasmadiscover"):
        img = QImage(str(keys / f"{name}.png"))
        assert img.width() == img.height() == 256
        colours = {img.pixelColor(x, y).rgba() for x in range(0, 256, 3) for y in range(0, 256, 3)
                   if img.pixelColor(x, y).alpha() > 200}
        bad = [c for c in colours if not family(QColor.fromRgba(c))]
        assert not bad, (name, [hex(c) for c in bad[:5]])
        assert img.pixelColor(128, 30).alpha() == 255 and img.pixelColor(2, 2).alpha() == 0   # the key, round corners
    centre = QImage(str(keys / "firefox-esr.png")).pixelColor(128, 128)
    assert centre.red() > 200 and centre.blue() < 90                                          # blue became the red
    index = (icons / "Paragon/index.theme").read_text()
    assert "Directories=apps/paragon-keys,apps/48" in index and "[apps/paragon-keys]\nSize=256\nMinSize=8" in index
    assert not (icons / "Paragon/apps/48/plasmadiscover.svg").exists()        # Breeze's copy in our theme: gone
    assert (icons / "Paragon/apps/48/konqueror.svg").exists()                 # hidden app: left as it was
    assert (icons / "breeze/apps/48/plasmadiscover.svg").exists()            # Breeze itself untouched
    dark = icons / "Paragon-Dark/apps/paragon-keys/plasmadiscover.png"
    assert dark.is_symlink() and dark.resolve() == (keys / "plasmadiscover.png").resolve()
    assert mod.build(themes) == []                                           # nothing changed: nothing drawn
    (apps / "firefox-esr.desktop").unlink()                                  # Firefox removed: its key goes
    mod.build(themes)
    assert not (keys / "firefox-esr.png").exists() and not (icons / "Paragon-Dark/apps/paragon-keys/firefox-esr.png"
                                                             ).exists()
    assert (icons / "Paragon/index.theme").read_text().count("[apps/paragon-keys]") == 1


def test_the_key_frame_ships(built):
    root, _ = built
    frame = QImage(str(root / "usr/share/paragon/key-frame.png"))
    assert frame.width() == 512 and frame.pixelColor(256, 256).alpha() == 255
    assert (root / "usr/share/paragon/key_icons.py").exists()
