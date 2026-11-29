"""Paragon Welcome: what a new PR7-OS desktop needs, in one window (PySide6 from the apps' environment).

    FONT        Bebas Neue (PR7-OS's) or Inter, for your account: Plasma's fonts (kwriteconfig6) and the Paragon apps
                (their launcher reads ~/.config/paragon/font); the login screen and boot stay Bebas Neue (everyone's)
    FINISH      OBSIDIAN or AURORA: the family's choice (~/.config/paragon/family-finish); every Paragon app follows,
                and finish_sync.py takes Plasma's global theme along
    KEYS        Print (PR7-Q), Alt+Space (PR7-LN), Ctrl+Alt+Space (PR7-IS)
    SSH         on / off through pr7os-ssh-helper (pkexec: your password once); shows how to reach this PC
    REMOTE      xrdp on / off through pr7os-remote-helper (pkexec): Windows' Remote Desktop Connection logs in with
                your PR7-OS user name and password into a Plasma session of its own; KRdp (Plasma's, whose stream
                Windows refused) is stopped for this account first; the firewall lets home networks in;
                REMOTE ACCOUNT makes <you>-remote; COPY MY SETTINGS gives it your finish, font and Welcome choice
    DRIVERS     pr7os-drivers-helper: firmware for any PC, the NVIDIA driver for an NVIDIA card (and Secure Boot's key)
    PRINTERS    Plasma's printer settings
    STEAM       pr7os-steam (Discover on Steam's Flathub page, or Steam itself); BIG PICTURE AT SIGN-IN: Steam's TV
                mode at sign-in (~/.config/autostart/paragon-steam-bigpicture.desktop; nothing if Steam isn't there)
    BACKUPS     PR7-BK's ready-made home backup (`pr7-bk --new-home-backup`: home, daily 03:00, caches out)
    UPDATES     PR7-OS Update

`pr7os-welcome --first-run` (the autostart entry) opens it only while "Show at sign-in" is on; `--press KEY` clicks a
key once the window shows (the ISO's boot test)
(~/.config/paragon/welcome.json). Tests replace `Window.start` (what would be started) and set PR7OS_SSH_HELPER /
PR7OS_DRIVERS_HELPER.
"""
from __future__ import annotations

import json
import os
import shlex
import socket
import subprocess
import sys

from PySide6.QtCore import QProcess, Qt, QTimer
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFrame, QGridLayout, QHBoxLayout, QInputDialog,
                               QLabel, QLineEdit, QPushButton, QScrollArea, QVBoxLayout, QWidget)

GRADIENT = "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #FF0743, stop:0.5 #FA3632, stop:1 #F2781E)"
STYLE = f"""
QWidget {{ background: #0C0A0D; color: #E8E8EA; font-family: "@FONT@"; font-size: @SIZE@px; letter-spacing: 0.5px; }}
QLabel#title {{ font-size: 15px; font-weight: 600; letter-spacing: 2px; color: #8A8A92; }}
QLabel#heading {{ font-size: 25px; font-weight: 600; }}
QLabel#label {{ font-size: 15px; font-weight: 600; letter-spacing: 2px; color: #B9B5B8; }}
QLabel#dim {{ color: #8A8A92; }}
QLabel#warn {{ color: #FF7A1A; }}
QFrame#card {{ background: #141116; border: 1px solid #27222A; border-radius: 10px; }}
QFrame#card QLabel, QFrame#card QCheckBox {{ background: transparent; }}
QPushButton {{ background: #1C1C20; border: 1px solid #3A3238; border-radius: 8px; padding: 8px 16px;
              font-weight: 600; letter-spacing: 1px; }}
QPushButton:hover {{ background: #303034; }}
QPushButton:checked, QPushButton#primary {{ background: {GRADIENT}; border: none; color: #FFFFFF; }}
QPushButton:disabled {{ color: #5E5A60; }}
QComboBox {{ background: #1C1C20; border: 1px solid #3A3238; border-radius: 8px; padding: 7px 12px; }}
QComboBox:disabled {{ color: #5E5A60; }}
QComboBox QAbstractItemView {{ background: #141116; border: 1px solid #3A3238; selection-background-color: #DE0639;
                               selection-color: #FFFFFF; }}
QScrollArea {{ border: none; }}
QScrollBar:vertical {{ background: #0C0A0D; width: 10px; margin: 0; }}
QScrollBar::handle:vertical {{ background: #3A3238; border-radius: 5px; min-height: 40px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
"""
KEYS = [("PRINT", "Screenshot of a region (PR7-Q); Shift / Alt / Ctrl+Print: last region, window, full screen"),
        ("ALT+SPACE", "The launcher (PR7-LN): programs, files, sums, web searches"),
        ("CTRL+ALT+SPACE", "Search every file (PR7-IS)"),
        ("META+L", "Lock the screen")]


def config_home() -> str:
    return os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")


def family_file() -> str:
    return os.environ.get("PARAGON_FAMILY_FILE") or os.path.join(config_home(), "paragon", "family-finish")


FONTS = {   # Plasma's font settings for each choice (Bebas Neue a size up: a tall, condensed face)
    "bebas": {"font": "Bebas Neue,12,-1,5,400,0,0,0,0,0,0,0,0,0,0,1",
              "small": "Bebas Neue,10,-1,5,400,0,0,0,0,0,0,0,0,0,0,1",
              "title": "Bebas Neue,12,-1,5,400,0,0,0,0,0,0,0,0,0,0,1"},
    "inter": {"font": "Inter,10,-1,5,400,0,0,0,0,0,0,0,0,0,0,1",
              "small": "Inter,8,-1,5,400,0,0,0,0,0,0,0,0,0,0,1",
              "title": "Inter,10,-1,5,600,0,0,0,0,0,0,0,0,0,0,1"},
}


def font_file() -> str:
    return os.path.join(config_home(), "paragon", "font")


def font() -> str:
    try:
        with open(font_file(), encoding="utf-8") as fh:
            v = fh.read().strip().lower()
    except OSError:
        v = ""
    return v if v in FONTS else "bebas"


def font_commands(name: str) -> list[list[str]]:
    """Plasma's own way to change your fonts (System Settings > Fonts writes the same keys)."""
    f = FONTS[name]
    out = []
    for key, value in (("font", f["font"]), ("menuFont", f["font"]), ("toolBarFont", f["font"]),
                       ("smallestReadableFont", f["small"])):
        out.append(["kwriteconfig6", "--file", "kdeglobals", "--group", "General", "--key", key, value])
    out.append(["kwriteconfig6", "--file", "kdeglobals", "--group", "WM", "--key", "activeFont", f["title"]])
    return out


def style() -> str:
    return STYLE.replace("@FONT@", "Bebas Neue" if font() == "bebas" else "Inter").replace(
        "@SIZE@", "16" if font() == "bebas" else "13")


def settings_file() -> str:
    return os.path.join(config_home(), "paragon", "welcome.json")


def show_at_sign_in() -> bool:
    try:
        with open(settings_file(), encoding="utf-8") as fh:
            return bool(json.load(fh).get("show_at_sign_in", True))
    except (OSError, ValueError):
        return True


def set_show_at_sign_in(on: bool) -> None:
    os.makedirs(os.path.dirname(settings_file()), exist_ok=True)
    with open(settings_file(), "w", encoding="utf-8") as fh:
        json.dump({"show_at_sign_in": on}, fh)


def finish() -> str:
    try:
        with open(family_file(), encoding="utf-8") as fh:
            v = fh.read().strip().lower()
    except OSError:
        v = ""
    return v if v in ("obsidian", "aurora") else "obsidian"


def set_finish(name: str) -> None:
    path = family_file()
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(name)


def helper() -> list[str]:
    if os.environ.get("PR7OS_SSH_HELPER"):
        return shlex.split(os.environ["PR7OS_SSH_HELPER"])
    return ["/usr/libexec/paragon/pr7os-ssh-helper"]


def ssh_state() -> str:
    try:
        return subprocess.run(helper() + ["state"], capture_output=True, text=True, timeout=10).stdout.strip() or "off"
    except (OSError, subprocess.SubprocessError):
        return "off"


def remote_helper() -> list[str]:
    if os.environ.get("PR7OS_REMOTE_HELPER"):
        return shlex.split(os.environ["PR7OS_REMOTE_HELPER"])
    return ["/usr/libexec/paragon/pr7os-remote-helper"]


def remote_state() -> str:
    try:
        return subprocess.run(remote_helper() + ["state"], capture_output=True, text=True,
                              timeout=10).stdout.strip() or "off"
    except (OSError, subprocess.SubprocessError):
        return "off"


def network_for_everyone(run=subprocess.run) -> str:
    """Remote desktop needs the PC online at the login screen, and Plasma keeps a network for the account that set it
    up (its Wi-Fi password in that account's wallet): signed out, the PC drops off the network. Each active network
    becomes everyone's, and a Wi-Fi password kept in the wallet is stored for the system (root-only, NetworkManager's
    own file). Run in the session: only it can read the wallet. Returns what it did, for the card."""
    def nm(*args, secrets=False):
        try:
            return run(["nmcli", *(["-s"] if secrets else []), *args], capture_output=True, text=True,
                       timeout=30).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            return ""
    done = []
    for line in nm("-t", "-f", "UUID,TYPE,NAME", "connection", "show", "--active").splitlines():
        parts = line.split(":", 2)
        if len(parts) < 3 or parts[1] not in ("802-11-wireless", "802-3-ethernet"):
            continue
        uuid, kind, name = parts[0], parts[1], parts[2].replace("\\:", ":")
        changes = []
        if nm("-g", "connection.permissions", "connection", "show", uuid):
            changes += ["connection.permissions", ""]
        if kind == "802-11-wireless":
            flags = nm("-g", "802-11-wireless-security.psk-flags", "connection", "show", uuid)
            if flags and not flags.startswith("0"):
                psk = nm("-g", "802-11-wireless-security.psk", "connection", "show", uuid, secrets=True)
                if psk:
                    changes += ["802-11-wireless-security.psk-flags", "0", "802-11-wireless-security.psk", psk]
                else:
                    done.append(f"{name}: its Wi-Fi password couldn't be read (still only yours)")
        if changes:
            nm("connection", "modify", uuid, *changes)
            done.append(f"{name}: now the PC's, not only your account's")
    return "; ".join(done)


def krdp_off_commands(units: list[str]) -> list[list[str]]:
    """KRdp for this account: its server stopped, and its start-at-login unit(s) off (they hold port 3389, which xrdp
    takes). Unit names differ between Plasma versions, so they're found by name, not assumed."""
    out = [["systemctl", "--user", "disable", "--now", u] for u in units]
    autostart = os.path.join(config_home(), "autostart")
    try:                                         # Plasma can also start it from a desktop file at sign-in
        entries = [os.path.join(autostart, f) for f in sorted(os.listdir(autostart)) if "krdp" in f.lower()]
    except OSError:
        entries = []
    out += [["rm", "-f", e] for e in entries]
    return out + [["pkill", "-u", str(os.getuid()), "-x", "krdpserver"]]


def krdp_units() -> list[str]:
    try:
        text = subprocess.run(["systemctl", "--user", "list-unit-files", "--plain", "--no-legend", "*krdp*"],
                              capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    return [line.split()[0] for line in text.splitlines() if line.split()]


def home_address() -> str:
    """This PC's address on the home network (what Windows can always connect to, .local or not)."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 9))            # no packet is sent: this only picks the outgoing address
            return s.getsockname()[0]
    except OSError:
        return ""


def remote_view(running: bool, host: str, address: str, state: str = "") -> str:
    if state == "starting":
        return "On: the remote desktop server is starting (the PC has just started)."
    if state == "failed":
        return "Switched on, but the remote desktop server didn't start: TURN ON again, or restart the PC."
    if not running:
        return "Off: other computers can't open a desktop on this one."
    where = (address if address and not address.startswith("127.") else f"{host}.local")
    return (f"On: in Windows' Remote Desktop Connection, computer {where}, your PR7-OS user name and password. "
            "Sign out here first: one account can't run two desktops at once.")


def bigpicture_file() -> str:
    return os.path.join(config_home(), "autostart", "paragon-steam-bigpicture.desktop")


def bigpicture_on() -> bool:
    return os.path.exists(bigpicture_file())


def set_bigpicture(on: bool) -> None:
    """Steam in Big Picture (its TV and controller mode) at sign-in, or not. An autostart entry of this account's."""
    path = bigpicture_file()
    if not on:
        try:
            os.remove(path)
        except FileNotFoundError:
            pass
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("[Desktop Entry]\nType=Application\nName=Steam Big Picture\n"
                 "Comment=Steam's TV mode at sign-in (Paragon Welcome)\n"
                 "Exec=pr7os-steam --if-installed -bigpicture\nX-KDE-autostart-phase=2\n")


def drivers_helper() -> list[str]:
    if os.environ.get("PR7OS_DRIVERS_HELPER"):
        return shlex.split(os.environ["PR7OS_DRIVERS_HELPER"])
    return ["/usr/libexec/paragon/pr7os-drivers-helper"]


def drivers_state() -> dict:
    try:
        text = subprocess.run(drivers_helper() + ["state"], capture_output=True, text=True, timeout=20).stdout
        return json.loads(text)
    except (OSError, subprocess.SubprocessError, ValueError):
        return {}


def drivers_view(s: dict) -> tuple[str, str]:
    """The DRIVERS card's words and key for what the helper found."""
    nvidia = next((g for g in s.get("gpus", []) if g.get("vendor") == "10de"), None)
    if not nvidia:
        return "Firmware for Wi-Fi, Bluetooth, sound and graphics, and your processor's security fixes.", \
            "INSTALL FIRMWARE"
    name = nvidia.get("name", "NVIDIA")
    if s.get("in_use"):
        return f"{name}: the NVIDIA driver is in use.", "INSTALL AGAIN"
    if s.get("installed"):
        if s.get("key_waiting"):
            return (f"{name}: installed. Restart; on the blue screen choose Enroll MOK, Continue, Yes, type the "
                    "password Welcome showed, then Reboot."), "INSTALL AGAIN"
        return f"{name}: the NVIDIA driver is installed: restart the PC to use it.", "INSTALL AGAIN"
    return (f"{name}: the open-source driver is in use (games run slowly). Debian's NVIDIA driver, with firmware "
            "for the rest of the PC."), "INSTALL NVIDIA DRIVER"


# ---------------------------------------------------------------- DISPLAY: Plasma's own display tool and sound outputs
SCALES = (100, 125, 150, 175, 200, 250, 300)
KSCREEN = os.environ.get("PR7OS_KSCREEN", "kscreen-doctor")
PACTL = os.environ.get("PR7OS_PACTL", "pactl")


def screens(run=subprocess.run) -> list[dict]:
    """The connected, switched-on screens from `kscreen-doctor -j` (what System Settings > Display shows), the main
    one first: name, modes, current mode id, scale, hdr / wcg (None when the screen or driver can't)."""
    try:
        out = run([KSCREEN, "-j"], capture_output=True, text=True, timeout=20).stdout
        data = json.loads(out[out.index("{"):]) if "{" in out else {}
    except (OSError, ValueError, subprocess.SubprocessError):
        return []
    found = []
    for o in data.get("outputs", []):
        if not (o.get("connected") and o.get("enabled")):
            continue
        modes = [{"id": str(m.get("id")), "w": int(m["size"]["width"]), "h": int(m["size"]["height"]),
                  "hz": float(m.get("refreshRate", 0))} for m in o.get("modes", []) if m.get("size")]
        found.append({"name": o.get("name", ""), "modes": modes, "mode": str(o.get("currentModeId", "")),
                      "scale": float(o.get("scale", 1)), "priority": int(o.get("priority", 99) or 99),
                      "hdr": o.get("hdr"), "wcg": o.get("wcg")})
    return sorted(found, key=lambda o: o["priority"])


def best_mode(screen: dict) -> dict | None:
    """The screen's sharpest picture at its fastest refresh for it (4K at 60 Hz rather than 4K at 30)."""
    if not screen["modes"]:
        return None
    return max(screen["modes"], key=lambda m: (m["w"] * m["h"], round(m["hz"])))


def current_mode(screen: dict) -> dict | None:
    return next((m for m in screen["modes"] if m["id"] == screen["mode"]), None)


def screen_view(screen: dict) -> str:
    m = current_mode(screen)
    shown = f"{m['w']} × {m['h']} at {round(m['hz'])} Hz" if m else "an unknown mode"
    text = f"{screen['name']}: {shown}, text at {round(screen['scale'] * 100)}%"
    if screen["hdr"] is not None:
        text += ", HDR " + ("on" if screen["hdr"] else "off")
    best = best_mode(screen)
    if best and m and (best["w"] * best["h"], round(best["hz"])) > (m["w"] * m["h"], round(m["hz"])):
        return text + f". It can do {best['w']} × {best['h']} at {round(best['hz'])} Hz."
    return text + "."


def screen_commands(name: str, mode: str | None = None, scale: int | None = None, hdr: bool | None = None,
                    wcg: bool | None = None) -> list[str]:
    """One kscreen-doctor call for the changes (Plasma keeps them, as if set in System Settings)."""
    args = [KSCREEN]
    if mode is not None:
        args.append(f"output.{name}.mode.{mode}")
    if scale is not None:
        args.append(f"output.{name}.scale.{scale / 100:g}")
    if hdr is not None:
        args.append(f"output.{name}.hdr.{'enable' if hdr else 'disable'}")
    if wcg is not None:                     # HDR's wide colours go with it (Plasma's Display page sets both)
        args.append(f"output.{name}.wcg.{'enable' if wcg else 'disable'}")
    return args


def sound_outputs(run=subprocess.run) -> tuple[list[tuple[str, str]], str]:
    """[(name, description)] of the sound outputs and the current one, from PipeWire through pactl."""
    try:
        sinks = json.loads(run([PACTL, "-f", "json", "list", "sinks"], capture_output=True, text=True,
                               timeout=10).stdout or "[]")
        default = run([PACTL, "get-default-sink"], capture_output=True, text=True, timeout=10).stdout.strip()
    except (OSError, ValueError, subprocess.SubprocessError):
        return [], ""
    return [(s.get("name", ""), s.get("description") or s.get("name", "")) for s in sinks if s.get("name")], default


# ---------------------------------------------------------------- BACKUPS: how PR7-BK's last runs went
STALE_DAYS = 3          # a nightly backup older than this: something's wrong (the drive unplugged, the PC off at 03:00)


def backups_file() -> str:
    base = os.environ.get("PR7BK_DATA") or os.path.join(os.path.expanduser("~"), ".local", "share", "Paragon", "PR7-BK")
    return os.path.join(base, "jobs.json")


def when_words(iso: str, now: "datetime.datetime | None" = None) -> str:
    """PR7-BK's own wording (jobs.when_text, Duplicati's): "today 03:00", "yesterday 03:00", "Sunday 03:00"."""
    import datetime
    t = datetime.datetime.fromisoformat(iso)
    now = now or datetime.datetime.now(t.tzinfo)
    days = (now.date() - t.date()).days
    hm = t.strftime("%H:%M")
    if days == 0:
        return f"today {hm}"
    if days == 1:
        return f"yesterday {hm}"
    if 1 < days < 7:
        return f"{t.strftime('%A')} {hm}"
    return f"{t.day} {t.strftime('%b')} {hm}" if t.year == now.year else t.strftime("%Y-%m-%d")


def backups_view(now=None) -> tuple[str, bool, bool]:
    """(what to say, whether it's a warning, whether there are backups at all) from PR7-BK's jobs.json."""
    import datetime
    try:
        with open(backups_file(), encoding="utf-8") as fh:
            jobs = json.load(fh).get("jobs", [])
    except (OSError, ValueError, AttributeError):
        jobs = []
    if not jobs:
        return "Your home folder every night at 03:00, to a drive you choose (PR7-BK).", False, False
    runs = []
    for j in jobs:
        last = j.get("last") or {}
        try:
            when = datetime.datetime.fromisoformat(last.get("when", ""))
        except (TypeError, ValueError):
            when = None
        runs.append((j.get("name") or "a backup", when, bool(last.get("ok", True)), str(last.get("message", ""))))
    failed = [r for r in runs if r[1] and not r[2]]
    if failed:
        name, when, _, message = max(failed, key=lambda r: r[1])
        why = f": {message.strip().rstrip('.')}" if message.strip() else ""
        return (f"The backup \"{name}\" failed {when_words(when.isoformat(), now)}{why}. Open PR7-BK to see why.",
                True, True)
    done = [r for r in runs if r[1]]
    if not done:
        return "A backup is set up but hasn't run yet (it runs at its time, or now from PR7-BK).", False, True
    name, when, _, _ = max(done, key=lambda r: r[1])
    current = now or datetime.datetime.now(when.tzinfo)
    age = (current - when).total_seconds() / 86400
    if age > STALE_DAYS:
        return (f"No backup for {int(age)} days (the last: \"{name}\", {when_words(when.isoformat(), now)}). "
                "Is the drive plugged in, and the PC on at backup time?", True, True)
    return f"Last backup {when_words(when.isoformat(), now)} (\"{name}\"): it worked.", False, True


# ---------------------------------------------------------------- NIGHT LIGHT: Plasma's own (kwinrc [NightColor])
NIGHT_STARTS = (("SUNSET", ""), ("FROM 19:00", "1900"), ("FROM 20:00", "2000"), ("FROM 21:00", "2100"),
                ("FROM 22:00", "2200"))
NIGHT_TEMPERATURE = 3500            # warm, not orange (Plasma's own default is 4500)
NIGHT_MORNING = "0630"


def night_light(run=subprocess.run) -> tuple[bool, str]:
    """(on, start): start is "" for sunset (Plasma's Automatic mode) or "HHMM" (its Times mode)."""
    def read(key: str, default: str) -> str:
        try:
            return run(["kreadconfig6", "--file", "kwinrc", "--group", "NightColor", "--key", key, "--default",
                        default], capture_output=True, text=True, timeout=10).stdout.strip() or default
        except (OSError, subprocess.SubprocessError):
            return default
    on = read("Active", "false") == "true"
    start = read("EveningBeginFixed", "1800") if read("Mode", "Automatic") == "Times" else ""
    return on, start


def night_commands(on: bool, start: str) -> list[list[str]]:
    """The keys System Settings' Night Light page writes, then KWin told to read them (on at once)."""
    def key(k: str, v: str) -> list[str]:
        return ["kwriteconfig6", "--notify", "--file", "kwinrc", "--group", "NightColor", "--key", k, v]
    out = [key("Active", "true" if on else "false")]
    if on:
        out.append(key("Mode", "Times" if start else "Automatic"))
        out.append(key("NightTemperature", str(NIGHT_TEMPERATURE)))
        if start:
            out += [key("EveningBeginFixed", start), key("MorningBeginFixed", NIGHT_MORNING)]
    out.append(["qdbus6", "org.kde.KWin", "/KWin", "reconfigure"])
    return out


# ---------------------------------------------------------------- DRIVES: pr7os-disk-health's daily summary
def drives_view(now=None) -> tuple[str, bool]:
    path = os.environ.get("PR7OS_DISK_HEALTH", "/var/lib/paragon/disk-health.json")
    try:
        with open(path, encoding="utf-8") as fh:
            summary = json.load(fh)
    except (OSError, ValueError):
        return "Checked once a day; no report yet.", False
    drives = summary.get("drives") or []
    bad = [d for d in drives if d.get("state") in ("worn", "failing")]
    if bad:
        lines = []
        for d in bad:
            word = "is failing" if d.get("state") == "failing" else "is wearing out"
            lines.append(f"{d.get('model')} {word}: {'; '.join(d.get('why') or [])}.")
        return " ".join(lines) + " Copy what matters off it, and plan a new drive.", True
    if not drives:
        return "Checked once a day; no drive here gives a health report.", False
    when = summary.get("checked", "")
    try:
        when = when_words(when, now)
    except ValueError:
        pass
    n = len(drives)
    which = "The drive is" if n == 1 else "Both drives are" if n == 2 else f"All {n} drives are"
    return f"{which} healthy (checked {when}).", False


# ---------------------------------------------------------------- SECURITY: what already runs, made visible
def root_path(path: str) -> str:
    return os.path.join(os.environ.get("PR7OS_ROOT", "/"), path.lstrip("/"))


def firewall_on() -> bool:
    try:
        with open(root_path("/etc/ufw/ufw.conf"), encoding="utf-8") as fh:
            return any(line.strip().lower() == "enabled=yes" for line in fh)
    except OSError:
        return False


def restart_waiting(release: str | None = None) -> bool:
    """A restart finishes an update: Debian's flag file, or a newer kernel installed than the one running."""
    if os.path.exists(root_path("/run/reboot-required")):
        return True
    import glob
    release = release or os.uname().release
    installed = [os.path.basename(k)[len("vmlinuz-"):] for k in glob.glob(root_path("/boot/vmlinuz-*"))]

    def key(v: str) -> tuple:
        import re
        return tuple(int(x) for x in re.findall(r"\d+", v))
    return bool(installed) and key(max(installed, key=key)) > key(release)


def security_view(now=None, release=None) -> tuple[str, bool, bool]:
    """(what to say, whether it's a warning, whether a restart is waiting)."""
    import datetime
    parts, warn = [], False
    if firewall_on():
        parts.append("Firewall on")
    else:
        parts.append("The firewall is OFF")
        warn = True
    stamp = root_path("/var/lib/apt/periodic/unattended-upgrades-stamp")
    if os.path.exists(stamp):
        when = datetime.datetime.fromtimestamp(os.path.getmtime(stamp)).astimezone()
        current = now or datetime.datetime.now(when.tzinfo)
        parts.append(f"security updates checked {when_words(when.isoformat(), current)}")
        if (current - when).days > STALE_DAYS:
            warn = True
    else:
        parts.append("security updates not checked yet")
    restart = restart_waiting(release)
    if restart:
        parts.append("a restart finishes an update")
    text = "; ".join(parts) + "."
    return text[0].upper() + text[1:], warn, restart


# ---------------------------------------------------------------- PHONE: KDE Connect (Plasma's own phone link)
def phones(run=subprocess.run) -> list[str]:
    """The paired phones reachable right now (kdeconnect-cli -a: available = paired and on this network)."""
    try:
        out = run(["kdeconnect-cli", "-a", "--name-only"], capture_output=True, text=True, timeout=15).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    return [line.strip() for line in out.splitlines() if line.strip()]


def phone_view(names: list[str]) -> str:
    if names:
        return (f"Connected: {', '.join(names)}. Send files, see its notifications here, or use it as a remote "
                "(media keys, volume, a touchpad).")
    return ("Install KDE Connect on your phone (Play Store, F-Droid or App Store), on the same home network, then "
            "PAIR A PHONE. Files both ways, its notifications here, and a remote for the TV.")


# ---------------------------------------------------------------- REMOTE FROM ANYWHERE: Tailscale
TAILSCALE = os.environ.get("PR7OS_TAILSCALE", "tailscale")


def anywhere_helper() -> list[str]:
    if os.environ.get("PR7OS_ANYWHERE_HELPER"):
        return shlex.split(os.environ["PR7OS_ANYWHERE_HELPER"])
    return ["/usr/libexec/paragon/pr7os-anywhere-helper"]


def anywhere_state(run=subprocess.run) -> dict:
    try:
        out = run(anywhere_helper() + ["state"], capture_output=True, text=True, timeout=20).stdout
        return json.loads(out or "{}")
    except (OSError, ValueError, subprocess.SubprocessError):
        return {}


def anywhere_view(s: dict) -> tuple[str, str]:
    """(what to say, the key's word) for the REMOTE FROM ANYWHERE card."""
    if not s.get("installed"):
        return ("Reach this PC from anywhere, not just at home: a private, encrypted link between your own computers "
                "(Tailscale, free for personal use). Nothing is opened to the internet.", "SET UP")
    if s.get("running"):
        where = s.get("name") or s.get("address") or "this PC"
        extra = f" ({s['address']})" if s.get("address") and s.get("name") else ""
        return (f"On: from anywhere, in Remote Desktop Connection: {where}{extra}. Windows needs Tailscale too, "
                "signed in with the same account.", "TURN OFF")
    if s.get("stopped"):
        return "Off: Tailscale is installed and signed in, but the link is switched off.", "TURN ON"
    return ("Tailscale is installed: sign in (your browser opens Tailscale's page), then sign in with the same "
            "account on Windows.", "SIGN IN")


def login_url(text: str) -> str:
    """The sign-in page `tailscale login` / `up` prints ("To authenticate, visit: https://login.tailscale.com/a/...")."""
    import re
    m = re.search(r"https://login\.tailscale\.com/\S+", text)
    return m.group(0) if m else ""


def card(label: str, text: str) -> tuple[QFrame, QHBoxLayout, QLabel]:
    box = QFrame()
    box.setObjectName("card")
    row = QHBoxLayout(box)
    row.setContentsMargins(16, 12, 16, 12)
    words = QVBoxLayout()
    title = QLabel(label)
    title.setObjectName("label")
    body = QLabel(text)
    body.setObjectName("dim")
    body.setWordWrap(True)
    words.addWidget(title)
    words.addWidget(body)
    row.addLayout(words, 1)
    return box, row, body


class Window(QWidget):
    def __init__(self, sync: bool = False):
        super().__init__()
        self.sync = sync
        self.started: list[list[str]] = []
        self.proc: QProcess | None = None
        self.setWindowTitle("Welcome to PR7-OS")
        self.setStyleSheet(style())
        self.configure = lambda args: subprocess.run(args, capture_output=True)   # tests record instead
        self.nm = subprocess.run                                     # nmcli (network_for_everyone); tests stand in
        self.query = subprocess.run                                  # kscreen-doctor -j / pactl reads; tests stand in
        self.ask_password = self._ask_password                       # tests answer instead
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)        # PR7-OS's updater window's lesson
        self.resize(760, 720)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 20)
        scroll = QScrollArea()                       # the cards scroll; CLOSE stays at the bottom
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inner = QWidget()
        scroll.setWidget(inner)
        outer.addWidget(scroll, 1)
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(28, 24, 28, 12)
        lay.setSpacing(12)
        title = QLabel("PARAGON PR7-OS  ·  WELCOME")
        title.setObjectName("title")
        heading = QLabel("Welcome to Paragon PR7-OS")
        heading.setObjectName("heading")
        lay.addWidget(title)
        lay.addWidget(heading)

        box, row, _ = card("FINISH", "Every Paragon app and the desktop itself, dark or light.")
        self.finish_keys = {}
        for name in ("obsidian", "aurora"):
            b = QPushButton(name.upper())
            b.setCheckable(True)
            b.setChecked(finish() == name)
            b.clicked.connect(lambda _=False, n=name: self.choose_finish(n))
            row.addWidget(b)
            self.finish_keys[name] = b
        lay.addWidget(box)

        box, row, self.font_text = card("FONT", "Bebas Neue (capitals only) or Inter, for your account and the Paragon "
                                                "apps. Sign out and back in to see it everywhere.")
        self.font_keys = {}
        for name, label in (("bebas", "BEBAS NEUE"), ("inter", "INTER")):
            b = QPushButton(label)
            b.setCheckable(True)
            b.setChecked(font() == name)
            b.clicked.connect(lambda _=False, n=name: self.choose_font(n))
            row.addWidget(b)
            self.font_keys[name] = b
        lay.addWidget(box)

        keys = QFrame()
        keys.setObjectName("card")
        grid = QGridLayout(keys)
        grid.setContentsMargins(16, 12, 16, 12)
        head = QLabel("KEYS")
        head.setObjectName("label")
        grid.addWidget(head, 0, 0, 1, 2)
        for r, (key, what) in enumerate(KEYS, 1):
            k, w = QLabel(key), QLabel(what)
            k.setObjectName("label")
            w.setObjectName("dim")
            grid.addWidget(k, r, 0)
            grid.addWidget(w, r, 1)
        lay.addWidget(keys)

        box, row, self.ssh_text = card("SSH", "")
        self.ssh_key = QPushButton("")
        self.ssh_key.clicked.connect(self.toggle_ssh)
        row.addWidget(self.ssh_key)
        lay.addWidget(box)
        self.ssh = ssh_state()
        self.show_ssh()

        box, row, self.remote_text = card("REMOTE DESKTOP", "")
        self.remote_key = QPushButton("")
        self.remote_key.clicked.connect(self.toggle_remote)
        row.addWidget(self.remote_key)
        self.account_key = QPushButton("REMOTE ACCOUNT")
        self.account_key.clicked.connect(self.remote_account)
        row.addWidget(self.account_key)
        self.copy_key = QPushButton("COPY MY SETTINGS")
        self.copy_key.clicked.connect(self.copy_settings)
        row.addWidget(self.copy_key)
        lay.addWidget(box)
        self.remote = remote_state()
        self.show_remote()
        self.remote_timer = QTimer(self)
        self.remote_timer.timeout.connect(self.recheck_remote)
        self.remote_timer.start(5000)

        box, row, self.anywhere_text = card("REMOTE FROM ANYWHERE", "")
        self.anywhere_key = QPushButton("")
        self.anywhere_key.clicked.connect(self.anywhere)
        row.addWidget(self.anywhere_key)
        lay.addWidget(box)
        self.ts_proc: QProcess | None = None
        self.show_anywhere()

        box, row, self.drivers_text = card("DRIVERS", "")
        self.drivers_key = QPushButton("")
        self.drivers_key.clicked.connect(self.install_drivers)
        row.addWidget(self.drivers_key)
        lay.addWidget(box)
        self.mok = ""
        self.show_drivers()

        box, row, self.display_text = card("DISPLAY", "")
        self.best_key = QPushButton("SHARPEST PICTURE")
        self.best_key.clicked.connect(self.best_picture)
        row.addWidget(self.best_key)
        self.scale_box = QComboBox()
        for pct in SCALES:
            self.scale_box.addItem(f"TEXT {pct}%", pct)
        self.scale_box.activated.connect(self.choose_scale)
        row.addWidget(self.scale_box)
        self.hdr_box = QCheckBox("HDR")
        self.hdr_box.toggled.connect(self.choose_hdr)
        row.addWidget(self.hdr_box)
        lay.addWidget(box)
        box, row, self.night_text = card("NIGHT LIGHT", "Warmer colours in the evening, easier on the eyes late at "
                                                        "night (Plasma's own night light).")
        self.night_box = QCheckBox("ON")
        self.night_box.toggled.connect(lambda _=False: self.choose_night())
        row.addWidget(self.night_box)
        self.night_start = QComboBox()
        for label, start in NIGHT_STARTS:
            self.night_start.addItem(label, start)
        self.night_start.activated.connect(lambda _=0: self.choose_night())
        row.addWidget(self.night_start)
        lay.addWidget(box)
        box, row, self.sound_text = card("SOUND", "Where sound plays: the TV's speakers, headphones, other speakers.")
        self.sound_box = QComboBox()
        self.sound_box.activated.connect(self.choose_sound)
        row.addWidget(self.sound_box)
        lay.addWidget(box)
        self.show_display()

        box, row, _ = card("STEAM", "Steam from Flathub, with its own libraries; controllers work with it.")
        self.bigpicture = QCheckBox("BIG PICTURE AT SIGN-IN")
        self.bigpicture.setChecked(bigpicture_on())
        self.bigpicture.toggled.connect(set_bigpicture)
        row.addWidget(self.bigpicture)
        b = QPushButton("GET STEAM")
        b.clicked.connect(lambda: self.start(["pr7os-steam"]))
        row.addWidget(b)
        lay.addWidget(box)

        box, row, self.backups_text = card("BACKUPS", "")
        self.backups_key = QPushButton("BACK UP TO A DRIVE")
        self.backups_key.clicked.connect(self.backups)
        row.addWidget(self.backups_key)
        lay.addWidget(box)
        self.show_backups()

        box, row, self.phone_text = card("PHONE", "")
        b = QPushButton("PAIR A PHONE")
        b.clicked.connect(lambda: self.start(["kdeconnect-app"]))
        row.addWidget(b)
        lay.addWidget(box)
        self.phone_text.setText(phone_view(phones(self.query)))

        box, row, self.drives_text = card("DRIVES", "")
        lay.addWidget(box)
        box, row, self.security_text = card("SECURITY", "")
        self.restart_key = QPushButton("RESTART")
        self.restart_key.clicked.connect(lambda: self.start(["qdbus6", "org.kde.Shutdown", "/Shutdown",
                                                             "logoutAndReboot"]))
        row.addWidget(self.restart_key)
        lay.addWidget(box)
        self.show_health()

        for label, text, key, command in (
                ("PRINTERS", "Network printers are found by themselves; add one here.", "ADD A PRINTER",
                 ["systemsettings", "kcm_printer_manager"]),
                ("UPDATES", "PR7-OS checks once a day; look now, or go back to the release before.", "CHECK FOR UPDATES",
                 ["pr7os-update"])):
            box, row, _ = card(label, text)
            b = QPushButton(key)
            b.clicked.connect(lambda _=False, c=command: self.start(c))
            row.addWidget(b)
            lay.addWidget(box)

        lay.addStretch(1)
        bottom = QHBoxLayout()
        bottom.setContentsMargins(28, 0, 28, 0)
        self.at_sign_in = QCheckBox("Show at sign-in")
        self.at_sign_in.setChecked(show_at_sign_in())
        self.at_sign_in.toggled.connect(set_show_at_sign_in)
        close = QPushButton("CLOSE")
        close.setObjectName("primary")
        close.clicked.connect(self.close)
        bottom.addWidget(self.at_sign_in)
        bottom.addStretch(1)
        bottom.addWidget(close)
        outer.addLayout(bottom)

    # ---------------------------------------------------------------- what the keys do
    def start(self, command: list[str]) -> None:
        self.started.append(command)
        QProcess.startDetached(command[0], command[1:])

    def choose_finish(self, name: str) -> None:
        set_finish(name)
        for n, b in self.finish_keys.items():
            b.setChecked(n == name)

    def choose_font(self, name: str) -> None:
        path = font_file()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(name)
        for args in font_commands(name):
            self.configure(args)
        for n, b in self.font_keys.items():
            b.setChecked(n == name)
        self.font_text.setText("Saved: sign out and back in to see it everywhere.")
        self.setStyleSheet(style())

    def show_ssh(self, note: str = "") -> None:
        host = socket.gethostname()
        user = os.environ.get("USER") or "you"
        if self.ssh == "on":
            self.ssh_text.setText(note or f"On: from another computer, ssh {user}@{host}.local")
            self.ssh_key.setText("TURN OFF")
        else:
            self.ssh_text.setText(note or "Off: other computers can't log in to this one.")
            self.ssh_key.setText("TURN ON")
        self.ssh_key.setEnabled(True)

    def toggle_ssh(self) -> None:
        word = "off" if self.ssh == "on" else "on"
        self.ssh_key.setEnabled(False)
        self.ssh_text.setText("Your password lets PR7-OS change this.")
        self._run(helper(), "PR7OS_SSH_HELPER", word, self.ssh_text, self._ssh_done)

    def _ask_password(self, prompt: str) -> str | None:
        text, ok = QInputDialog.getText(self, "REMOTE ACCOUNT", prompt, QLineEdit.EchoMode.Password)
        return text if ok else None

    def remote_account(self) -> None:
        """An account of its own for remote desktop (<you>-remote), so the PC can stay signed in."""
        name = f"{os.environ.get('USER') or 'you'}-remote"
        first = self.ask_password(f"A password for {name} (what you'll type in Windows):")
        if not first:
            return
        if self.ask_password("The same password again:") != first:
            self.show_remote("The two passwords weren't the same: nothing was changed.")
            return
        self.account_key.setEnabled(False)
        self.remote_text.setText("Your password lets PR7-OS make the account.")
        self._run(remote_helper(), "PR7OS_REMOTE_HELPER", "account", self.remote_text, self._account_done,
                  stdin=first + "\n")

    def _account_done(self, code: int) -> None:
        self._read()
        self.account_key.setEnabled(True)
        if code in (126, 127):
            self.show_remote("Nothing was changed (no password given).")
        elif code == 0:
            name = self.last_line.split()[-1] if self.last_line.startswith("DONE") else "the remote account"
            self.show_remote(f"In Windows, sign in as {name}: you can stay signed in here.")
        else:
            self.show_remote(self.last_line.partition(" ")[2] or "The account wasn't made.")

    def copy_settings(self) -> None:
        """Your finish, font and Welcome choice to <you>-remote, which starts with PR7-OS's defaults."""
        self.copy_key.setEnabled(False)
        self.remote_text.setText("Your password lets PR7-OS copy them.")
        self._run(remote_helper(), "PR7OS_REMOTE_HELPER", "settings", self.remote_text, self._copy_done)

    def _copy_done(self, code: int) -> None:
        self._read()
        self.copy_key.setEnabled(True)
        if code in (126, 127):
            self.show_remote("Nothing was copied (no password given).")
        elif code == 0:
            name = self.last_line.split()[-1] if self.last_line.startswith("DONE") else "the remote account"
            self.show_remote(f"Copied to {name}: its next sign-in has your finish and font.")
        else:
            self.show_remote(self.last_line.partition(" ")[2] or "Nothing was copied.")

    def show_backups(self) -> None:
        text, warn, any_jobs = backups_view()
        self.backups_text.setText(text)
        self.backups_text.setObjectName("warn" if warn else "dim")
        self.backups_text.style().unpolish(self.backups_text)               # the new name's colour applies now
        self.backups_text.style().polish(self.backups_text)
        self.backups_key.setText("OPEN PR7-BK" if any_jobs else "BACK UP TO A DRIVE")
        self.has_backups = any_jobs

    def _tone(self, label: QLabel, warn: bool) -> None:
        label.setObjectName("warn" if warn else "dim")
        label.style().unpolish(label)                                   # the new name's colour applies now
        label.style().polish(label)

    def show_health(self) -> None:
        text, warn = drives_view()
        self.drives_text.setText(text)
        self._tone(self.drives_text, warn)
        text, warn, restart = security_view()
        self.security_text.setText(text)
        self._tone(self.security_text, warn)
        self.restart_key.setVisible(restart)

    def backups(self) -> None:
        self.start(["pr7-bk"] if self.has_backups else ["pr7-bk", "--new-home-backup"])

    # DISPLAY / SOUND: the main screen (System Settings' first) and PipeWire's default output, changed as Plasma does
    def show_display(self, note: str = "") -> None:
        self.screen = next(iter(screens(self.query)), None)
        if self.screen is None:
            self.display_text.setText(note or "No screen found (Plasma's display tool didn't answer).")
            for w in (self.best_key, self.scale_box, self.hdr_box):
                w.setEnabled(False)
        else:
            self.display_text.setText(note or screen_view(self.screen))
            best, now = best_mode(self.screen), current_mode(self.screen)
            self.best_key.setEnabled(bool(best and now and best["id"] != now["id"]))
            self.scale_box.setEnabled(True)
            pct = round(self.screen["scale"] * 100)
            i = self.scale_box.findData(pct)
            if i < 0:
                self.scale_box.addItem(f"TEXT {pct}%", pct)
                i = self.scale_box.count() - 1
            self.scale_box.setCurrentIndex(i)
            self.hdr_box.blockSignals(True)
            self.hdr_box.setVisible(self.screen["hdr"] is not None)      # only when the screen and driver can
            self.hdr_box.setChecked(bool(self.screen["hdr"]))
            self.hdr_box.blockSignals(False)
        outputs, default = sound_outputs(self.query)
        self.sound_box.clear()
        for name, label in outputs:
            self.sound_box.addItem(label, name)
        self.sound_box.setCurrentIndex(max(0, self.sound_box.findData(default)))
        self.sound_box.setEnabled(bool(outputs))
        self.show_night()

    def _display(self, **change) -> None:
        if self.screen is None:
            return
        done = self.configure(screen_commands(self.screen["name"], **change))
        self.show_display("" if getattr(done, "returncode", 0) == 0 else "Plasma didn't take the change.")

    def best_picture(self) -> None:
        best = best_mode(self.screen) if self.screen else None
        if best:
            self._display(mode=best["id"])

    def choose_scale(self, index: int) -> None:
        self._display(scale=self.scale_box.itemData(index))

    def choose_hdr(self, on: bool) -> None:
        self._display(hdr=on, wcg=on if self.screen and self.screen["wcg"] is not None else None)

    def show_night(self) -> None:
        on, start = night_light(self.query)
        for w in (self.night_box, self.night_start):
            w.blockSignals(True)
        self.night_box.setChecked(on)
        self.night_start.setCurrentIndex(max(0, self.night_start.findData(start)))
        self.night_start.setEnabled(on)
        for w in (self.night_box, self.night_start):
            w.blockSignals(False)

    def choose_night(self) -> None:
        on, start = self.night_box.isChecked(), self.night_start.currentData() or ""
        for command in night_commands(on, start):
            self.configure(command)
        self.night_start.setEnabled(on)

    def choose_sound(self, index: int) -> None:
        name = self.sound_box.itemData(index)
        if name:
            self.configure([PACTL, "set-default-sink", name])
            self.show_display()

    def _run(self, cmd: list[str], test_var: str, word: str, text: QLabel, done, stdin: str = "") -> None:
        """A root helper through pkexec (straight in tests); its STEP / ERROR lines go to the card's text."""
        cmd = cmd if os.environ.get(test_var) else ["pkexec"] + cmd
        self.proc_text = text
        self.last_line = ""
        self.proc = QProcess(self)
        self.proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.proc.readyReadStandardOutput.connect(self._read)
        self.proc.finished.connect(lambda code, _s=None: done(code))
        self.proc.start(cmd[0], cmd[1:] + [word])
        if stdin:                                    # a password: through the pipe, never on a command line
            self.proc.waitForStarted(10000)
            self.proc.write(stdin.encode())
            self.proc.closeWriteChannel()
        if self.sync:
            self.proc.waitForFinished(1800000)

    def _read(self) -> None:
        if self.proc is None:
            return
        for line in bytes(self.proc.readAllStandardOutput()).decode(errors="replace").splitlines():
            word, _, rest = line.partition(" ")
            if word in ("STEP", "ERROR"):
                self.proc_text.setText(rest)
            if word == "MOK":
                self.mok = rest.strip()
            if word != "MOK":                        # the password is shown once, on the card; never kept elsewhere
                self.last_line = line

    def show_remote(self, note: str = "") -> None:
        self.remote_text.setText(note or remote_view(self.remote == "on", socket.gethostname(), home_address(),
                                                     self.remote))
        self.remote_key.setText("TURN OFF" if self.remote in ("on", "starting") else "TURN ON")
        self.remote_key.setEnabled(True)

    def show_anywhere(self, note: str = "") -> None:
        self.anywhere_now = anywhere_state(self.query)
        text, key = anywhere_view(self.anywhere_now)
        self.anywhere_text.setText(note or text)
        self.anywhere_key.setText(key)
        self.anywhere_key.setEnabled(True)

    def anywhere(self) -> None:
        key = self.anywhere_key.text()
        self.anywhere_key.setEnabled(False)
        if key == "SET UP":
            self.anywhere_text.setText("Your password lets PR7-OS install Tailscale.")
            self._run(anywhere_helper(), "PR7OS_ANYWHERE_HELPER", "install", self.anywhere_text, self._anywhere_done)
        elif key == "TURN OFF":
            self.configure([TAILSCALE, "down"])
            self.show_anywhere()
        else:                                          # SIGN IN / TURN ON: `tailscale up` prints the page to open
            self.tailscale_up()

    def _anywhere_done(self, code: int) -> None:
        self._read()
        if code in (126, 127):
            self.show_anywhere("Nothing was changed (no password given).")
        elif code == 0:
            self.show_anywhere()
            if self.anywhere_key.text() == "SIGN IN":
                self.tailscale_up()
        else:
            self.show_anywhere(self.last_line.partition(" ")[2] or "Tailscale wasn't installed.")

    def tailscale_up(self) -> None:
        """You're Tailscale's operator (set by SET UP): no password; the sign-in page opens in your browser."""
        self.anywhere_text.setText("Opening Tailscale's sign-in page in your browser…")
        self.ts_opened = False
        self.ts_proc = QProcess(self)
        self.ts_proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.ts_proc.readyReadStandardOutput.connect(self._tailscale_said)
        self.ts_proc.finished.connect(lambda code, _s=None: self.show_anywhere(
            "" if code == 0 else "Tailscale didn't connect; try again."))
        self.ts_proc.start(TAILSCALE, ["up", "--timeout=10m"])
        if self.sync:
            self.ts_proc.waitForFinished(60000)

    def _tailscale_said(self) -> None:
        text = bytes(self.ts_proc.readAllStandardOutput()).decode(errors="replace")
        url = login_url(text)
        if url and not self.ts_opened:
            self.ts_opened = True
            self.start(["xdg-open", url])
            self.anywhere_text.setText("Sign in on Tailscale's page in your browser; this card follows.")

    def recheck_remote(self) -> None:
        """Every few seconds while Welcome is open: the card follows xrdp (it's often still starting at sign-in)."""
        if self.proc is not None and self.proc.state() != QProcess.ProcessState.NotRunning:
            return                                     # a TURN ON / OFF is under way: its own lines are showing
        now = remote_state()
        if now != self.remote:
            self.remote = now
            self.show_remote()
        if self.ts_proc is None or self.ts_proc.state() == QProcess.ProcessState.NotRunning:
            if anywhere_state(self.query) != self.anywhere_now:      # signed in on the web page, or switched off
                self.show_anywhere()

    def toggle_remote(self) -> None:
        word = "off" if self.remote in ("on", "starting") else "on"
        self.remote_key.setEnabled(False)
        self.network_note = ""
        if word == "on":
            for args in krdp_off_commands(krdp_units()):
                self.configure(args)
            self.network_note = network_for_everyone(self.nm)
        self.remote_text.setText("Your password lets PR7-OS change this.")
        self._run(remote_helper(), "PR7OS_REMOTE_HELPER", word, self.remote_text, self._remote_done)

    def _remote_done(self, code: int) -> None:
        self._read()
        if code in (126, 127):
            self.show_remote("Nothing was changed (no password given).")
            return
        self.remote = remote_state()
        if code == 0 and self.remote == "on" and getattr(self, "network_note", ""):
            self.show_remote(remote_view(True, socket.gethostname(), home_address()) + " Network: "
                             + self.network_note + ".")
            return
        self.show_remote("" if code == 0 else self.last_line.partition(" ")[2])

    def show_drivers(self, note: str = "") -> None:
        text, key = drivers_view(drivers_state())
        self.drivers_text.setText(note or text)
        self.drivers_key.setText(key)
        self.drivers_key.setEnabled(True)

    def install_drivers(self) -> None:
        self.drivers_key.setEnabled(False)
        self.mok = ""
        self.drivers_text.setText("Your password lets PR7-OS install them.")
        self._run(drivers_helper(), "PR7OS_DRIVERS_HELPER", "install", self.drivers_text, self._drivers_done)

    def _drivers_done(self, code: int) -> None:
        self._read()
        if code in (126, 127):
            self.show_drivers("Nothing was installed (no password given).")
            return
        if code:
            self.show_drivers(self.last_line.partition(" ")[2] or "The install stopped.")
            return
        note = "Installed: restart the PC to use them."
        if self.mok:
            spaced = f"{self.mok[:4]} {self.mok[4:]}"
            note = (f"Installed. Secure Boot must trust the driver once: restart, and on the blue screen choose "
                    f"Enroll MOK, Continue, Yes, type {spaced}, then Reboot.")
        self.show_drivers(note)

    def _ssh_done(self, code: int) -> None:
        self._read()
        if code in (126, 127):                     # the password dialog was cancelled
            self.show_ssh("Nothing was changed (no password given).")
            return
        self.ssh = ssh_state()
        self.show_ssh("" if code == 0 else getattr(self, "last_line", "").partition(" ")[2])


def main(argv: list[str]) -> int:
    if "--first-run" in argv and not show_at_sign_in():
        return 0
    app = QApplication.instance() or QApplication(sys.argv[:1])
    w = Window()
    w.show()
    # --press KEY (repeatable): click that key a moment after the window shows, as a mouse would (the ISO's boot test)
    presses = [argv[i + 1] for i, a in enumerate(argv[:-1]) if a == "--press"]
    for n, label in enumerate(presses):
        QTimer.singleShot(1500 + 1000 * n, lambda label=label: press(w, label))
    return app.exec()


def press(w: "Window", label: str) -> bool:
    """Click the key with this label; "CARD/KEY" picks it on that card (SSH and REMOTE DESKTOP both say TURN ON)."""
    card_name, _, key = label.rpartition("/")
    for b in w.findChildren(QPushButton):
        if b.text() != key or not b.isEnabled():
            continue
        if card_name:
            box = b.parentWidget()
            titles = [lab.text() for lab in box.findChildren(QLabel)] if box else []
            if card_name not in titles:
                continue
        b.click()
        return True
    return False


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
