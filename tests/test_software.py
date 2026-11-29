"""PR7-SW on a made-up PC: Debian's catalogue (a DEP-11 file as Debian writes them), Flathub's (AppStream XML), dpkg /
flatpak / apt stand-ins; installs, removals and updates are checked by the exact commands they run, and by what the
window shows once the PC says they're done."""
import gzip
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "pr7os/static"
for d in ("software", "ui", "updater", "."):
    sys.path.insert(0, str(STATIC / d))
DATA = ROOT / "tests/data/swcatalog"

FLATHUB = """<?xml version="1.0" encoding="UTF-8"?>
<components version="0.8" origin="flathub">
  <component type="desktop-application">
    <id>org.keepassxc.KeePassXC</id>
    <name>KeePassXC</name>
    <name xml:lang="de">KeePassXC</name>
    <summary>Community-driven port of KeePass</summary>
    <description><p>Secure passwords.</p></description>
    <icon type="cached" width="128" height="128">org.keepassxc.KeePassXC.png</icon>
    <categories><category>Utility</category></categories>
    <bundle type="flatpak">app/org.keepassxc.KeePassXC/x86_64/stable</bundle>
    <releases><release version="2.7.10" timestamp="1"/></releases>
  </component>
  <component type="desktop-application">
    <id>com.valvesoftware.Steam</id>
    <name>Steam</name>
    <summary>Launcher for the Steam software distribution service</summary>
    <developer id="com.valvesoftware"><name>Valve Corporation</name></developer>
    <project_license>LicenseRef-proprietary</project_license>
    <categories><category>Game</category></categories>
    <url type="homepage">https://store.steampowered.com/</url>
    <screenshots><screenshot type="default"><image type="source">https://example.invalid/steam.png</image></screenshot>
    </screenshots>
    <bundle type="flatpak">app/com.valvesoftware.Steam/x86_64/stable</bundle>
    <releases><release version="1.0.0.82" timestamp="1"/></releases>
  </component>
  <component type="runtime"><id>org.freedesktop.Platform</id><name>Freedesktop Platform</name></component>
</components>
"""


class Tools:
    def __init__(self):
        self.calls = []
        self.debs = {"bash": "5.2", "vim-tiny": "9.1"}
        self.flatpaks = {}

    def __call__(self, args, **kw):
        a = list(args)
        self.calls.append(a)
        text = ""
        if a[0] == "dpkg-query":
            text = "".join(f"{p}\t{v}\tii \n" for p, v in self.debs.items()) + "removed\t1\trc \n"
        elif a[:3] == ["flatpak", "list", "--app"]:
            text = "".join(f"{i}\t{v}\n" for i, v in self.flatpaks.items())
        elif a[:2] == ["flatpak", "remote-ls"]:
            text = "com.valvesoftware.Steam\t1.0.0.83\t12.1 MB\n"
        elif a[:3] == ["apt", "list", "--upgradable"]:
            text = ("Listing...\nlibreoffice-core/stable-security 4:25.2.5-1 amd64 [upgradable from: 4:25.2.4-1]\n"
                    "vim-tiny/stable-security 2:9.1.1231-1 amd64 [upgradable from: 2:9.1.1230-1]\n")
        elif a[:2] == ["apt-cache", "policy"]:
            text = f"{a[2]}:\n  Installed: (none)\n  Candidate: 2.7.10+dfsg.1-1\n"
        elif a[:2] == ["apt-cache", "show"]:
            text = "Package: keepassxc\nInstalled-Size: 8601\n"
        return subprocess.CompletedProcess(a, 0, text, "")


@pytest.fixture
def catalogue(tmp_path, monkeypatch):
    fp = tmp_path / "flatpak" / "flathub" / "x86_64" / "active"
    (fp / "icons" / "128x128").mkdir(parents=True)
    with gzip.open(fp / "appstream.xml.gz", "wt", encoding="utf-8") as fh:
        fh.write(FLATHUB)
    from PySide6.QtGui import QColor, QImage
    img = QImage(128, 128, QImage.Format.Format_ARGB32)
    img.fill(QColor("#2A6FDB"))
    img.save(str(fp / "icons" / "128x128" / "org.keepassxc.KeePassXC.png"))
    monkeypatch.setenv("PR7OS_SWCATALOG", str(DATA))
    monkeypatch.setenv("PR7OS_FLATPAK_APPSTREAM", str(tmp_path / "flatpak"))
    monkeypatch.setenv("PR7OS_SW_CACHE", str(tmp_path / "cache"))
    import importlib
    import sw_core
    importlib.reload(sw_core)
    return sw_core


def test_both_catalogues_become_one_list(catalogue, qapp):
    apps = catalogue.load()
    kp = apps["org.keepassxc.keepassxc"]
    assert [s.kind for s in kp.sources] == ["debian", "flathub"]           # one app, two places to get it
    assert kp.sources[0].ref == "keepassxc" and kp.sources[1].version == "2.7.10"
    assert kp.description.startswith("KeePassXC is an application") and "• Auto-Type" in kp.description
    assert kp.screenshots[0] == "https://appstream.debian.org/media/pool/org/keepassxc/KeePassXC/a/image-1_orig.png"
    assert "application/x-keepass2" in kp.mediatypes and kp.icon.endswith("keepassxc_keepassxc.png")
    steam = apps["com.valvesoftware.steam"]
    assert [s.kind for s in steam.sources] == ["flathub"] and steam.developer == "Valve Corporation"
    assert apps["vim"].summary == "Edit text files: the programmer's editor"   # quotes and the colon inside kept
    assert "org.gimp.gimp.plugin" not in apps and "org.freedesktop.platform" not in apps   # add-ons, runtimes out
    assert [a.name for a in catalogue.search(apps, "password")] == ["KeePassXC"]
    assert catalogue.search(apps, "steam")[0].name == "Steam"
    assert [a.name for a in catalogue.in_category(apps, ("Game",))] == ["Steam"]
    # the second read comes from the cache while the files are unchanged
    catalogue.dep11_apps = lambda *a: (_ for _ in ()).throw(AssertionError("read again"))
    assert set(catalogue.load()) == set(apps)


def test_family_and_updates_and_history(catalogue, tmp_path):
    apps = catalogue.load()
    assert catalogue.family_for(apps["org.keepassxc.keepassxc"]) == "PM"
    assert catalogue.family_for(apps["vim"]) == "W"                           # a text editor: PR7-W's job
    assert catalogue.family_for(apps["com.valvesoftware.steam"]) == ""
    ups = catalogue.apt_upgradable(Tools())
    assert [(u.name, u.old, u.new) for u in ups] == [("libreoffice-core", "4:25.2.4-1", "4:25.2.5-1"),
                                                     ("vim-tiny", "2:9.1.1230-1", "2:9.1.1231-1")]
    assert catalogue.flatpak_updates(Tools())[0].size == "12.1 MB"
    log = tmp_path / "history.log"
    log.write_text("\nStart-Date: 2026-11-28  06:10:01\nCommandline: /usr/bin/unattended-upgrade\n"
                   "Upgrade: firefox-esr:amd64 (140.4-1, 140.5-1)\nEnd-Date: 2026-11-28  06:10:30\n\n"
                   "Start-Date: 2026-11-29  09:00:00\nInstall: keepassxc:amd64 (2.7.10-1), libbotan:amd64 (3.6-1)\n"
                   "End-Date: 2026-11-29  09:00:20\n")
    assert catalogue.history(str(log)) == [("2026-11-29  09:00:00", "INSTALL: keepassxc, libbotan"),
                                           ("2026-11-28  06:10:01", "UPGRADE: firefox-esr")]


@pytest.fixture
def sw(catalogue, qapp, tmp_path, monkeypatch):
    import paragon_ui as ui
    ui.SYNC = True
    from pr7os import assets
    frame = tmp_path / "key-frame.png"
    assets.key_frame(512).save(str(frame))
    import importlib
    import software
    monkeypatch.setattr(software, "FRAME", str(frame))
    importlib.reload(software)
    monkeypatch.setattr(software, "FRAME", str(frame))
    import pr7os_update
    monkeypatch.setattr(pr7os_update, "latest", lambda: (_ for _ in ()).throw(OSError("offline")))
    tools = Tools()
    odrs = {"ratings": {"org.keepassxc.KeePassXC": {"total": 12, "star0": 0, "star1": 1, "star2": 0, "star3": 1,
                                                    "star4": 2, "star5": 8}},
            "fetch": [{"summary": "Solid and simple", "description": "Does what it says.", "rating": 100,
                       "user_display": "Sam", "date_created": 1764000000.0, "version": "2.7.9", "karma_up": 3},
                      {"summary": "Good", "description": "Fine.", "rating": 60, "user_display": None,
                       "date_created": 1763000000.0, "version": ""}]}
    asked = []

    def http(url, body=None, timeout=30):                # the review server's answers (as ODRS shapes them)
        asked.append((url, body))
        return json.dumps(odrs[url.rsplit("/", 1)[1]]).encode()
    w = software.Window(query=tools, http=http)
    w.asked = asked
    ran = []

    def runner(cmd):                                    # a job's command "runs": what the PC then says
        ran.append(cmd)
        if cmd[:3] == ["pkexec", catalogue.HELPER, "install"]:
            tools.debs[cmd[3]] = "1"
        if cmd[:3] == ["pkexec", catalogue.HELPER, "remove"]:
            tools.debs.pop(cmd[3], None)
        if cmd[:2] == ["flatpak", "install"]:
            tools.flatpaks[cmd[-1]] = "2.7.10"
        return 0, "DONE"
    w.runner = runner
    w.fetch = None
    started = []
    monkeypatch.setattr(w, "start", lambda cmd: started.append(cmd))
    w.answers["confirm"] = True
    w.show()
    yield w, tools, ran, started
    w.close()


def test_install_open_remove_from_debian(sw, catalogue):
    w, tools, ran, started = sw
    kp = w.apps["org.keepassxc.keepassxc"]
    w.show_app(kp)
    page = w.app_page
    assert page.key.text() == "INSTALL" and not page.remove_key.isVisibleTo(page)
    assert page.note.isVisibleTo(page) and "PR7-PM" in page.note_text.text()   # the family app that does this
    assert page.rows["debian"][1].text() == "2.7.10+dfsg.1-1" and page.rows["debian"][2].text() == "8.4 MB"
    page.act()
    assert ran[-1] == ["pkexec", catalogue.HELPER, "install", "keepassxc"]
    assert page.key.text() == "OPEN" and page.remove_key.isVisibleTo(page)     # the PC now says it's installed
    page.act()
    assert started[-1][0] == "kioclient"
    page.note_key.click()
    assert started[-1] == ["pr7-pm"]
    page.remove()
    assert ran[-1] == ["pkexec", catalogue.HELPER, "remove", "keepassxc"] and page.key.text() == "INSTALL"


def test_install_from_flathub_and_lists(sw):
    w, tools, ran, _ = sw
    kp = w.apps["org.keepassxc.keepassxc"]
    w.show_app(kp)
    w.app_page._pick("flathub")
    w.app_page.act()
    assert ran[-1] == ["flatpak", "install", "--system", "-y", "--noninteractive", "flathub", "org.keepassxc.KeePassXC"]
    w.choose("installed")
    assert w.installed_page.count == 1                                         # vim-tiny isn't vim-gtk3: not listed
    w.search_for("steam")
    assert w.stack.currentWidget() is w.results and w.results.count == 1
    w.choose("games")
    assert w.pages["games"].count == 1
    w.choose("family")                                                          # the family's own: from their entries


def test_update_all_runs_each_in_order(sw, catalogue):
    w, tools, ran, _ = sw
    w.choose("updates")
    page = w.updates
    assert page.list.title.text() == "3 UPDATES"                               # 2 from Debian, 1 from Flathub
    assert w.items["updates"].text == "UPDATES  ·  3"
    page.update_all()
    assert ran[-3:] == [["pkexec", catalogue.HELPER, "upgrade"], ["flatpak", "update", "-y", "--noninteractive"],
                        ["true"]]


HELPER = STATIC / "software" / "pr7os-software-helper"


def helper(tmp_path, *args, removes="", ):
    apt = tmp_path / "apt-get"
    apt.write_text("#!/bin/sh\necho \"apt-get $*\" >> " + str(tmp_path / "apt.log") + "\n"
                   f"case \"$*\" in *-s\\ remove*) printf '{removes}' ;; esac\n")
    apt.chmod(0o755)
    env = dict(os.environ, PR7OS_APT=str(apt))
    return subprocess.run([sys.executable, str(HELPER), *args], capture_output=True, text=True, env=env)


def test_the_root_helper(tmp_path):
    done = helper(tmp_path, "install", "keepassxc")
    assert done.returncode == 0 and "DONE install keepassxc" in done.stdout
    assert "install -y keepassxc" in (tmp_path / "apt.log").read_text()
    assert helper(tmp_path, "install", "foo;rm -rf /").returncode == 2           # not a package name
    assert helper(tmp_path, "purge", "x").returncode == 2                         # not one of its words
    bad = helper(tmp_path, "remove", "libkf6foo", removes="Remv libkf6foo [1]\\nRemv plasma-desktop [6]\\n")
    assert bad.returncode == 3 and "plasma-desktop" in bad.stdout                 # would take the desktop: refused
    assert "remove -y libkf6foo" not in (tmp_path / "apt.log").read_text()
    good = helper(tmp_path, "remove", "keepassxc", removes="Remv keepassxc [2.7]\\n")
    assert good.returncode == 0 and "remove -y keepassxc" in (tmp_path / "apt.log").read_text()


def test_flathub_catalogue_is_fetched_when_stale(catalogue, tmp_path):
    """Nobody else fetches Flathub's catalogue now that Discover is hidden: PR7-SW does, when it's over a day old."""
    import time
    files = [p for p, how in catalogue.catalogue_files() if how.startswith("flatpak:")]
    assert files and not catalogue.flatpak_catalogue_stale()
    assert catalogue.flatpak_catalogue_stale(time.time() + 2 * 86400)
    tools = Tools()
    catalogue.refresh_flatpak_catalogue(tools)
    assert tools.calls[-1] == ["flatpak", "update", "--appstream", "--noninteractive"]


def test_stars_reviews_and_whats_new(sw, catalogue):
    """The day's star table (ODRS, GNOME Software's server) gives tiles and the app page their stars; the app page reads
    its best reviews anonymously (no user_hash is ever sent); Flathub's release notes say what an update brings."""
    w, tools, ran, _ = sw
    kp = w.apps["org.keepassxc.keepassxc"]
    assert catalogue.rating_for(kp, w.ratings) == (52 / 12, 12)      # (1*1 + 3*1 + 4*2 + 5*8) / 12 = 4.33
    assert catalogue.stars({"star0": 3}) == (0.0, 0)                  # reviews without stars don't count
    w.choose("explore")
    from PySide6.QtWidgets import QLabel
    texts = [l.text() for l in w.explore.findChildren(QLabel)]
    assert any("4.3  ·  12 REVIEWS" in t for t in texts)
    w.show_app(kp)
    shown = [l.text() for l in w.app_page.reviews.findChildren(QLabel)]
    assert any("SOLID AND SIMPLE" in t for t in shown) and any("SOMEONE" in t for t in shown)   # no name: "someone"
    url, body = w.asked[-1]
    assert url.endswith("/fetch") and "user_hash" not in body and body["app_id"] == "org.keepassxc.KeePassXC"
    assert set(body) >= {"app_id", "locale", "distro", "version", "limit"}                   # what ODRS requires
    path = os.path.join(catalogue.CACHE, "ratings.json")
    assert os.path.exists(path)                                                             # one download a day
    assert catalogue.ratings(lambda *a, **k: (_ for _ in ()).throw(OSError())) == w.ratings  # offline: the cached


def test_stars_found_under_older_names(catalogue):
    """ODRS keeps some apps' stars under their first id (firefox.desktop for org.mozilla.firefox), in any case."""
    app = catalogue.App(id="org.mozilla.firefox", name="Firefox", sources=[catalogue.Source("debian", "firefox-esr")])
    table = {"Firefox.desktop": {"total": 4, "star5": 4}, "unrelated.desktop": {"total": 9, "star1": 9}}
    assert catalogue.rating_for(app, table) == (5.0, 4)
    assert catalogue.rating_for(app, {"firefox-esr.desktop": {"total": 2, "star4": 2}}) == (4.0, 2)
    assert catalogue.rating_for(app, {"org.mozilla.firefox.desktop": {"total": 1, "star3": 1},
                                      "firefox.desktop": {"total": 50, "star4": 50}}) == (4.0, 50)  # the most reviewed
