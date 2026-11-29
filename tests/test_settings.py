"""PR7-SS on a made-up PC: stand-in tools answer as kscreen-doctor, pactl, nmcli, bluetoothctl, powerprofilesctl,
kreadconfig6 and rfkill do; every click is checked by the exact command it runs."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

STATIC = Path(__file__).resolve().parents[1] / "pr7os/static"
for d in ("settings", "ui", "welcome", "updater"):
    sys.path.insert(0, str(STATIC / d))

KSCREEN = {"outputs": [
    {"name": "DP-1", "connected": True, "enabled": True, "pos": {"x": 0, "y": 0}, "scale": 1.5, "rotation": 1,
     "priority": 1, "currentModeId": "1", "hdr": False, "wcg": False,
     "modes": [{"id": "1", "size": {"width": 3840, "height": 2160}, "refreshRate": 60.0},
               {"id": "2", "size": {"width": 3840, "height": 2160}, "refreshRate": 143.97},
               {"id": "3", "size": {"width": 2560, "height": 1440}, "refreshRate": 60.0}]},
    {"name": "eDP-1", "connected": True, "enabled": True, "pos": {"x": 2560, "y": 360}, "scale": 1.0, "rotation": 1,
     "priority": 2, "currentModeId": "5",
     "modes": [{"id": "5", "size": {"width": 1920, "height": 1080}, "refreshRate": 60.0}]},
    {"name": "HDMI-A-1", "connected": False, "enabled": False}]}
SINKS = [{"name": "alsa_output.analog", "description": "Speakers", "mute": False, "active_port": "analog-output",
          "volume": {"front-left": {"value_percent": "62%"}}},
         {"name": "alsa_output.hdmi", "description": "DELL U2723QE", "mute": False,
          "volume": {"front-left": {"value_percent": "80%"}}}]
SOURCES = [{"name": "alsa_input.usb", "description": "Webcam C920", "mute": False, "monitor_of_sink": "n/a",
            "volume": {"mono": {"value_percent": "70%"}}},
           {"name": "alsa_output.analog.monitor", "description": "Monitor of Speakers", "monitor_of_sink": "1",
            "volume": {"mono": {"value_percent": "100%"}}}]
WIFI = ("*:ELSEWORLD MAX:92:WPA2:5180 MHz\n"
        " :ELSEWORLD:70:WPA2:2437 MHz\n"
        " :CAFE\\: GUEST:30::2412 MHz\n"
        " :NEIGHBOURS-5G:40:WPA3:5500 MHz\n"
        " :NEIGHBOURS-5G:20:WPA3:5500 MHz\n")


class Tools:
    """subprocess.run's shape; answers by the tool's words; every call kept."""

    def __init__(self):
        self.calls = []
        self.config = {}

    def __call__(self, args, **kw):
        self.calls.append(list(args))
        a = list(args)
        text, code = "", 0
        if a[0] == "kscreen-doctor":
            text = json.dumps(KSCREEN) if a[1:] == ["-j"] else ""
        elif a[0] == "pactl":
            text = {("-f", "json", "list", "sinks"): json.dumps(SINKS),
                    ("-f", "json", "list", "sources"): json.dumps(SOURCES),
                    ("get-default-sink",): "alsa_output.analog", ("get-default-source",): "alsa_input.usb"
                    }.get(tuple(a[1:]), "")
        elif a[0] == "nmcli":
            if a[1:3] == ["radio", "wifi"] and len(a) == 3:
                text = "enabled"
            elif "wifi" in a and "list" in a:
                text = WIFI
            elif a[1:6] == ["-t", "-f", "NAME,TYPE", "con", "show"]:
                text = "ELSEWORLD:802-11-wireless\nWired connection 1:802-3-ethernet\n"
            elif a[1:5] == ["-t", "-f", "DEVICE,TYPE,STATE,CONNECTION"]:
                text = "wlp3s0:wifi:connected:ELSEWORLD MAX\nenp4s0:ethernet:unavailable:\nlo:loopback:connected:lo\n"
            elif "IP4.ADDRESS" in a:
                text = "IP4.ADDRESS[1]:192.168.1.42/24\n"
        elif a[0] == "bluetoothctl":
            if a[1:] == ["show"]:
                text = "Controller 00:11:22:33:44:55 (public)\n\tPowered: yes\n"
            elif a[1:] == ["devices"]:
                text = "Device AA:BB:CC:DD:EE:01 WH-1000XM5\nDevice AA:BB:CC:DD:EE:02 JBL Flip 6\n"
            elif a[1:2] == ["info"] and a[2].endswith("01"):
                text = "\tPaired: yes\n\tConnected: yes\n\tIcon: audio-headphones\n\tBattery Percentage: 0x50 (80)\n"
            elif a[1:2] == ["info"]:
                text = "\tPaired: no\n\tConnected: no\n"
        elif a[0] == "powerprofilesctl" and a[1:] == ["list"]:
            text = "  performance:\n    Driver: amd\n\n* balanced:\n    Driver: amd\n\n  power-saver:\n"
        elif a[0] == "kreadconfig6":
            key = a[a.index("--key") + 1]
            text = self.config.get(key, a[a.index("--default") + 1])
        elif a[0] == "rfkill":
            text = json.dumps({"": [{"type": "wlan", "soft": "unblocked"}]})
        elif a[0] == "flatpak":
            text = "org.mozilla.firefox\n"
        elif a[0] == "systemctl":
            text = "enabled"
        return subprocess.CompletedProcess(a, code, text, "")

    def said(self, tool):
        return [c for c in self.calls if c[0] == tool]


@pytest.fixture
def ss(qapp, tmp_path, monkeypatch):
    import paragon_ui as ui
    ui.SYNC = True
    monkeypatch.setenv("PR7OS_ROOT", str(tmp_path / "root"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("PARAGON_FAMILY_FILE", str(tmp_path / "family"))
    monkeypatch.setenv("PR7OS_DRM", str(tmp_path / "drm"))
    monkeypatch.setenv("PR7OS_SSH_HELPER", "true")
    monkeypatch.setenv("PR7OS_REMOTE_HELPER", "true")
    monkeypatch.setenv("PR7OS_ANYWHERE_HELPER", "false")
    passwd = tmp_path / "passwd"
    passwd.write_text("root:x:0:0:root:/root:/bin/bash\naryez:x:1000:1000:Aryez,,,:/home/aryez:/bin/bash\n"
                      "aryez-remote:x:1001:1001::/home/aryez-remote:/bin/bash\n"
                      "nobody:x:65534:65534::/nonexistent:/usr/sbin/nologin\n")
    group = tmp_path / "group"
    group.write_text("sudo:x:27:aryez\n")
    monkeypatch.setenv("PR7OS_PASSWD", str(passwd))
    monkeypatch.setenv("PR7OS_GROUP", str(group))
    monkeypatch.setenv("USER", "aryez")
    import settings
    import ss_core
    for name, tool in (("KSCREEN", "kscreen-doctor"), ("PACTL", "pactl"), ("NMCLI", "nmcli"),
                       ("BLUETOOTHCTL", "bluetoothctl"), ("POWERPROFILES", "powerprofilesctl")):
        monkeypatch.setattr(ss_core, name, tool)
    tools = Tools()
    w = settings.Window(query=tools, configure=tools)
    started = []
    w.started.connect(started.append)
    monkeypatch.setattr(w, "start", lambda cmd: started.append(cmd))
    w.show()
    yield w, tools, started
    w.close()


def test_display_applies_reverts_and_arranges(ss):
    w, tools, _ = ss
    w.choose("display")
    page = w.pages["display"]
    assert [s.name for s in page.screens] == ["DP-1", "eDP-1"]                # unplugged HDMI not listed
    assert page.res.currentData() == "3840x2160" and "SHARPEST" in page.res.currentText()
    assert [page.rate.itemText(i) for i in range(page.rate.count())] == ["144 HZ  (HIGHEST)", "60 HZ"]
    page.rate.setCurrentIndex(0)                                               # 144 Hz
    page.scale.setCurrentIndex(page.scale.findData(1.25))
    page.apply()
    assert ["kscreen-doctor", "output.DP-1.mode.2", "output.DP-1.scale.1.25"] in tools.calls
    assert page.keep_bar.isVisibleTo(page) and "15 S" in page.keep_text.text()
    page.revert_now()                                                          # the 15 s ran out / REVERT
    back = next(c for c in reversed(tools.calls) if c[0] == "kscreen-doctor" and "output.DP-1.mode.1" in c)
    assert "output.DP-1.scale.1.5" in back and "output.eDP-1.position.2560,360" in back
    page.choose("eDP-1")
    page.place("eDP-1", -1300, 10)                                             # dragged to the left of the big one
    page.apply()
    moved = tools.said("kscreen-doctor")[-1]
    assert "output.eDP-1.position.0,0" in moved and "output.DP-1.position.1920,0" in moved   # 1920 wide at 100 %


def test_night_light_writes_plasmas_keys(ss):
    w, tools, _ = ss
    page = w.pages["display"]
    page.night_on.set_on(True, quiet=False)
    keys = {c[c.index("--key") + 1]: c[-1] for c in tools.said("kwriteconfig6")}
    assert keys["Active"] == "true" and keys["Mode"] == "Automatic" and 2500 <= int(keys["NightTemperature"]) <= 5500
    assert ["qdbus6", "org.kde.KWin", "/KWin", "reconfigure"] in tools.calls


def test_sound_picks_output_and_volume(ss):
    w, tools, _ = ss
    w.choose("sound")
    page = w.pages["sound"]
    rows = [page.outputs.lay.itemAt(i).widget() for i in range(1, page.outputs.lay.count())]
    assert len(rows) == 2
    import paragon_ui as ui
    dots = [r.findChild(ui.Dot) for r in rows]
    assert dots[0].on and not dots[1].on
    dots[1].clicked.emit()
    assert ["pactl", "set-default-sink", "alsa_output.hdmi"] in tools.calls
    slider = rows[0].findChild(ui.Slider)
    slider.released.emit(.4)
    assert ["pactl", "set-sink-volume", "alsa_output.analog", "40%"] in tools.calls


def test_network_lists_joins_and_switches(ss):
    w, tools, _ = ss
    import ss_core
    nets = ss_core.wifi_list(tools)
    assert [n.ssid for n in nets] == ["ELSEWORLD MAX", "ELSEWORLD", "NEIGHBOURS-5G", "CAFE: GUEST"]  # \\: kept, one each
    assert nets[0].active and nets[0].band == "5 GHZ" and nets[1].known and nets[2].signal == 40
    w.choose("network")
    page = w.pages["network"]
    w.answers["password"] = "hunter22"
    page.join(nets[2])                                                         # secured, new: asks the password
    assert ["nmcli", "dev", "wifi", "connect", "NEIGHBOURS-5G", "password", "hunter22"] in tools.calls
    page.join(nets[1])                                                         # saved: comes up by its profile
    assert ["nmcli", "con", "up", "id", "ELSEWORLD"] in tools.calls
    page.wifi_switch.set_on(False, quiet=False)
    assert ["nmcli", "radio", "wifi", "off"] in tools.calls


def test_bluetooth_pairs_trusts_connects(ss):
    w, tools, _ = ss
    w.choose("bluetooth")
    import ss_core
    devs = ss_core.bt_devices(tools)
    assert devs[0].name == "WH-1000XM5" and devs[0].battery == 80 and devs[0].connected
    w.pages["bluetooth"].pair(devs[1])
    tail = [c[1:] for c in tools.said("bluetoothctl") if c[1] in ("pair", "trust", "connect")]
    assert tail[-3:] == [["pair", devs[1].mac], ["trust", devs[1].mac], ["connect", devs[1].mac]]


def test_power_and_users(ss):
    w, tools, started = ss
    w.choose("power")
    page = w.pages["power"]
    page._apply(screen_off=300)
    assert ["kwriteconfig6", "--file", "powerdevilrc", "--group", "AC", "--group", "Display", "--key",
            "TurnOffDisplayIdleTimeoutSec", "300"] in tools.calls
    assert tools.calls[-1][-1] == "org.kde.Solid.PowerManagement.refreshStatus"
    w.choose("users")
    import ss_core
    accts = ss_core.accounts()
    assert [(a.user, a.admin, a.remote) for a in accts] == [("aryez", True, False), ("aryez-remote", False, True)]
    for c in ss_core.lock_commands(10):
        tools(c)
    assert ["kwriteconfig6", "--file", "kscreenlockerrc", "--group", "Daemon", "--key", "Timeout", "10"] in tools.calls


def test_sidebar_search_and_plasma_pages(ss):
    w, tools, started = ss
    w.search.setText("wifi")
    assert w.current == "network" and not w.items["sound"].isVisible() and w.items["network"].isVisible()
    w.search.setText("")
    w.choose("keyboard")                                                       # Plasma's own page, started
    assert started[-1] == ["kcmshell6", "kcm_keyboard"]
    for key in w.pages:                                                        # every page builds against the PC
        w.choose(key)


def test_core_pieces(tmp_path):
    import ss_core
    assert ss_core.split_terse(r"*:A\:B\\C:90") == ["*", "A:B\\C", "90"]
    assert ss_core.peak(b"\x00\x00" * 10) == 0 and ss_core.peak((32767).to_bytes(2, "little", signed=True)) > .99
    edid = bytearray(128)
    edid[72:90] = b"\0\0\0\xfc\0DELL U2723QE\n  "
    (tmp_path / "card1-DP-1").mkdir()
    (tmp_path / "card1-DP-1" / "edid").write_bytes(bytes(edid))
    assert ss_core.edid_model("DP-1", str(tmp_path)) == "DELL U2723QE"
    big = ss_core.Screen("DP-1", "", True, 0, 0, 3840, 2160, 1.5, 1, 1)
    small = ss_core.Screen("eDP-1", "", True, 0, 0, 1920, 1080, 1.0, 1, 2)
    assert ss_core.snap_beside(small, [big], 2600, 40) == (2560, 0)          # touching its right edge, tops lined up
    assert ss_core.snap_beside(small, [big], 100, 1500) == (0, 1440)          # below it


def test_default_apps_reads_and_writes_what_plasma_reads(ss, tmp_path, monkeypatch):
    """Each kind of file shows the apps that open it (the family's first, KDE's hidden ones still choosable) and the
    current choice (yours over PR7-OS's); a choice lands in your mimeapps.list only, the rest of it kept."""
    w, tools, _ = ss
    apps = tmp_path / "apps"
    apps.mkdir()
    def entry(name, text):
        (apps / name).write_text("[Desktop Entry]\nType=Application\n" + text)
    entry("pr7-e.desktop", "Name=PR7-E Files\nExec=pr7-e %F\nMimeType=inode/directory;\nX-KDE-Paragon=true\n")
    entry("org.kde.dolphin.desktop", "Name=Dolphin\nExec=dolphin %u\nMimeType=inode/directory;\nNoDisplay=true\n"
          "X-Paragon-Instead=PR7-E\n")
    entry("okularApplication_pdf.desktop", "Name=Okular\nMimeType=application/pdf;\nNoDisplay=true\n")  # a helper
    entry("pr7-r.desktop", "Name=PR7-R PDF\nExec=pr7-r %F\nMimeType=application/pdf;\nX-KDE-Paragon=true\n")
    entry("firefox-esr.desktop", "Name=Firefox ESR\nExec=firefox-esr %u\nMimeType=text/html;x-scheme-handler/https;\n")
    entry("pr7-tm.desktop", "Name=PR7-TM Terminal\nExec=pr7-tm\nCategories=System;TerminalEmulator;\nX-KDE-Paragon=true\n")
    entry("org.kde.konsole.desktop", "Name=Konsole\nExec=konsole\nCategories=System;TerminalEmulator;\n")
    xdg = tmp_path / "xdg"
    xdg.mkdir()
    (xdg / "mimeapps.list").write_text("[Default Applications]\ninode/directory=pr7-e.desktop\n"
                                       "application/pdf=pr7-r.desktop\nx-scheme-handler/https=firefox-esr.desktop\n")
    monkeypatch.setenv("PR7OS_APPS_DIRS", str(apps))
    monkeypatch.setenv("XDG_CONFIG_DIRS", str(xdg))
    mine = tmp_path / "config" / "mimeapps.list"
    mine.parent.mkdir(parents=True, exist_ok=True)
    mine.write_text("[Added Associations]\ntext/plain=pr7-w.desktop;\n\n[Default Applications]\nimage/png=x.desktop\n")
    w.choose("defaults")
    page = w.pages["defaults"]
    files = page.boxes["FILES AND FOLDERS"]
    assert [files.itemData(i) for i in range(files.count())] == ["pr7-e.desktop", "org.kde.dolphin.desktop"]
    assert files.currentData() == "pr7-e.desktop"                               # PR7-OS's choice
    assert [page.boxes["PDF"].itemData(i) for i in range(page.boxes["PDF"].count())] == ["pr7-r.desktop"]
    files.setCurrentIndex(1)                                                    # you'd rather have Dolphin
    text = mine.read_text()
    assert "inode/directory=org.kde.dolphin.desktop" in text and "image/png=x.desktop" in text
    assert "[Added Associations]\ntext/plain=pr7-w.desktop;" in text           # the rest kept
    assert ["kbuildsycoca6"] in tools.calls
    import ss_core
    assert ss_core.default_for("inode/directory") == "org.kde.dolphin.desktop"  # yours now wins over PR7-OS's
    web = page.boxes["WEB BROWSER"]
    web.setCurrentIndex(web.findData("firefox-esr.desktop"))
    page.choose("WEB BROWSER", ss_core.DEFAULT_GROUPS[0][1], "firefox-esr.desktop")
    assert ["kwriteconfig6", "--file", "kdeglobals", "--group", "General", "--key", "BrowserApplication",
            "firefox-esr.desktop"] in tools.calls
    term = page.boxes["TERMINAL"]
    term.setCurrentIndex(term.findData("org.kde.konsole.desktop"))
    assert ["kwriteconfig6", "--file", "kdeglobals", "--group", "General", "--key", "TerminalService",
            "org.kde.konsole.desktop"] in tools.calls
    assert ["kwriteconfig6", "--file", "kdeglobals", "--group", "General", "--key", "TerminalApplication",
            "konsole"] in tools.calls


def test_security_phone_drives_and_anywhere_moved_from_welcome(ss, tmp_path, monkeypatch):
    """Welcome's SECURITY, PHONE, DRIVES and REMOTE FROM ANYWHERE cards live in PR7-SS now (0.14.9): the same
    functions, PR7-SS's cards."""
    import json as _json
    w, tools, started = ss
    root = tmp_path / "root"
    (root / "etc/ufw").mkdir(parents=True)
    (root / "etc/ufw/ufw.conf").write_text("ENABLED=yes\n")
    (root / "run").mkdir()
    (root / "run/reboot-required").write_text("")
    import welcome as wl
    monkeypatch.setattr(wl, "phones", lambda run=None: ["Pixel 9"])
    w.choose("updates")
    page = w.pages["updates"]
    assert page.security_text.text().startswith("FIREWALL ON") and page.restart_key.isVisibleTo(page)
    page.restart_key.click()
    assert started[-1] == ["qdbus6", "org.kde.Shutdown", "/Shutdown", "logoutAndReboot"]
    w.choose("bluetooth")
    bt = w.pages["bluetooth"]
    assert bt.phone_text.text().startswith("CONNECTED: PIXEL 9")
    from PySide6.QtWidgets import QPushButton
    [pair] = [b for b in bt.findChildren(QPushButton) if b.text() == "PAIR A PHONE"]
    pair.click()
    assert started[-1] == ["kdeconnect-app"]
    report = tmp_path / "disk-health.json"
    report.write_text(_json.dumps({"checked": "2026-11-30T03:10:00", "drives": [
        {"model": "WD Blue", "state": "worn", "why": ["8 bad sectors moved aside"]}]}))
    monkeypatch.setenv("PR7OS_DISK_HEALTH", str(report))
    w.choose("backups")
    bk = w.pages["backups"]
    assert bk.dr_text.text().startswith("WD BLUE IS WEARING OUT") and bk.dr_text.property("role") == "warn"
    w.choose("remote")
    rp = w.pages["remote"]
    sent = []
    monkeypatch.setattr(rp.helper, "run", lambda cmd, var, word, text, done, stdin="": sent.append(word))
    rp.any_key.setText("SET UP")
    rp.anywhere()
    assert sent == ["install"]
    ts = tmp_path / "tailscale"
    ts.write_text('#!/bin/sh\necho "To authenticate, visit:"\necho\necho "  https://login.tailscale.com/a/abc123"\n')
    ts.chmod(0o755)
    monkeypatch.setattr(wl, "TAILSCALE", str(ts))
    rp.any_key.setText("SIGN IN")
    rp.anywhere()
    rp.ts.waitForFinished(10000)
    assert started[-1] == ["xdg-open", "https://login.tailscale.com/a/abc123"]
    rp.any_key.setText("TURN OFF")
    rp.anywhere()
    assert [str(ts), "down"] in tools.calls                                 # then it reads the state again
