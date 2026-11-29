"""PR7-SS's reading and changing of the system (no Qt), through the tools Plasma's own settings use:
kscreen-doctor (screens), pactl / parec (sound), nmcli and rfkill (network), bluetoothctl, powerprofilesctl and
PowerDevil's / the screen locker's config (kreadconfig6 / kwriteconfig6), /etc/passwd and /etc/group (accounts).

Every function that runs something takes `run=` (subprocess.run's shape), so tests answer for the tools; the
PR7OS_* variables point files elsewhere."""
from __future__ import annotations

import json
import os
import re
import subprocess
from dataclasses import dataclass, field

KSCREEN = os.environ.get("PR7OS_KSCREEN", "kscreen-doctor")
PACTL = os.environ.get("PR7OS_PACTL", "pactl")
NMCLI = os.environ.get("PR7OS_NMCLI", "nmcli")
BLUETOOTHCTL = os.environ.get("PR7OS_BLUETOOTHCTL", "bluetoothctl")
POWERPROFILES = os.environ.get("PR7OS_POWERPROFILES", "powerprofilesctl")
DRM = os.environ.get("PR7OS_DRM", "/sys/class/drm")
POWER_SUPPLY = os.environ.get("PR7OS_POWER_SUPPLY", "/sys/class/power_supply")


def out(run, args: list[str], timeout: float = 20) -> str:
    """A tool's output, "" when it isn't there or fails."""
    try:
        return run(args, capture_output=True, text=True, timeout=timeout).stdout or ""
    except (OSError, subprocess.SubprocessError):
        return ""


def ok(run, args: list[str], timeout: float = 60) -> tuple[bool, str]:
    try:
        done = run(args, capture_output=True, text=True, timeout=timeout)
        return done.returncode == 0, ((done.stdout or "") + (done.stderr or "")).strip()
    except (OSError, subprocess.SubprocessError) as e:
        return False, str(e)


# ================================================================== DISPLAY
@dataclass
class Screen:
    name: str                       # the connector (DP-1, HDMI-A-1, eDP-1)
    model: str                      # what the screen calls itself (its EDID), else the connector
    enabled: bool
    x: int
    y: int
    w: int                          # the current mode's size in pixels (the arrangement uses size / scale)
    h: int
    scale: float
    rotation: int                   # 1 normal, 2 left, 4 inverted, 8 right (KScreen's numbers)
    priority: int                   # 1 = the main screen
    modes: list[dict] = field(default_factory=list)
    mode: str = ""
    hdr: bool | None = None
    wcg: bool | None = None
    builtin: bool = False

    @property
    def logical(self) -> tuple[float, float]:
        w, h = (self.h, self.w) if self.rotation in (2, 8) else (self.w, self.h)
        return w / self.scale, h / self.scale


def edid_model(connector: str, drm: str = DRM) -> str:
    """The monitor's own name from its EDID (descriptor 0xFC), e.g. "DELL U2723QE"."""
    try:
        cards = [d for d in os.listdir(drm) if d.endswith("-" + connector)]
    except OSError:
        return ""
    for d in cards:
        try:
            with open(os.path.join(drm, d, "edid"), "rb") as fh:
                data = fh.read(128)
        except OSError:
            continue
        for off in (54, 72, 90, 108):
            block = data[off:off + 18]
            if len(block) == 18 and block[:3] == b"\0\0\0" and block[3] == 0xFC:
                return block[5:].split(b"\n")[0].decode("ascii", "replace").strip()
    return ""


def screens(run=subprocess.run, drm: str = DRM) -> list[Screen]:
    """Every connected screen from `kscreen-doctor -j`, the main one first."""
    text = out(run, [KSCREEN, "-j"])
    try:
        data = json.loads(text[text.index("{"):]) if "{" in text else {}
    except ValueError:
        return []
    found = []
    for o in data.get("outputs", []):
        if not o.get("connected"):
            continue
        modes = [{"id": str(m.get("id")), "w": int(m["size"]["width"]), "h": int(m["size"]["height"]),
                  "hz": float(m.get("refreshRate", 0))} for m in o.get("modes", []) if m.get("size")]
        cur = next((m for m in modes if m["id"] == str(o.get("currentModeId", ""))), None)
        size = o.get("size") or {}
        w = cur["w"] if cur else int(size.get("width", 1920))
        h = cur["h"] if cur else int(size.get("height", 1080))
        pos = o.get("pos") or {}
        name = o.get("name", "")
        builtin = name.startswith(("eDP", "LVDS", "DSI"))
        found.append(Screen(name, edid_model(name, drm) or ("BUILT-IN" if builtin else name),
                            bool(o.get("enabled")), int(pos.get("x", 0)), int(pos.get("y", 0)), w, h,
                            float(o.get("scale", 1) or 1), int(o.get("rotation", 1) or 1),
                            int(o.get("priority", 99) or 99), modes, str(o.get("currentModeId", "")),
                            o.get("hdr"), o.get("wcg"), builtin))
    return sorted(found, key=lambda s: (not s.enabled, s.priority))


def resolutions(s: Screen) -> list[tuple[int, int]]:
    """The screen's sizes, biggest first."""
    return sorted({(m["w"], m["h"]) for m in s.modes}, key=lambda wh: wh[0] * wh[1], reverse=True)


def rates(s: Screen, w: int, h: int) -> list[dict]:
    """The modes of one size, fastest first (one per rounded refresh rate)."""
    seen, outm = set(), []
    for m in sorted((m for m in s.modes if (m["w"], m["h"]) == (w, h)), key=lambda m: -m["hz"]):
        if round(m["hz"]) not in seen:
            seen.add(round(m["hz"]))
            outm.append(m)
    return outm


def current(s: Screen) -> dict | None:
    return next((m for m in s.modes if m["id"] == s.mode), None)


ROTATIONS = {1: "normal", 2: "left", 4: "inverted", 8: "right"}


def display_args(s: Screen, *, mode: str | None = None, scale: float | None = None, hdr: bool | None = None,
                 enabled: bool | None = None, primary: bool = False, pos: tuple[int, int] | None = None,
                 rotation: int | None = None) -> list[str]:
    """kscreen-doctor's words for a change to one screen (Plasma keeps them, as System Settings would)."""
    a = []
    if enabled is not None:
        a.append(f"output.{s.name}.{'enable' if enabled else 'disable'}")
    if mode is not None:
        a.append(f"output.{s.name}.mode.{mode}")
    if scale is not None:
        a.append(f"output.{s.name}.scale.{scale:g}")
    if rotation is not None:
        a.append(f"output.{s.name}.rotation.{ROTATIONS[rotation]}")
    if pos is not None:
        a.append(f"output.{s.name}.position.{pos[0]},{pos[1]}")
    if primary:
        a.append(f"output.{s.name}.priority.1")
    if hdr is not None:                               # HDR's wide colours go with it (Plasma's page sets both)
        a += [f"output.{s.name}.hdr.{'enable' if hdr else 'disable'}",
              f"output.{s.name}.wcg.{'enable' if hdr else 'disable'}"]
    return a


def restore_args(before: list[Screen]) -> list[str]:
    """Every screen back as it was (the 15 s "keep these changes?" running out)."""
    a = []
    for s in before:
        a += display_args(s, enabled=s.enabled)
        if s.enabled:
            a += display_args(s, mode=s.mode or None, scale=s.scale, rotation=s.rotation, pos=(s.x, s.y),
                              primary=s.priority == 1)
            if s.hdr is not None:
                a += display_args(s, hdr=bool(s.hdr))
    return a


def snap_beside(moving: Screen, others: list[Screen], x: float, y: float) -> tuple[int, int]:
    """A dragged screen lands touching its nearest neighbour (left / right / above / below, tops or lefts lined up),
    as Plasma's arrangement does: no gaps, no overlaps."""
    mw, mh = moving.logical
    best, best_d = (int(x), int(y)), None
    for o in others:
        if not o.enabled:
            continue
        ow, oh = o.logical
        for cx, cy in ((o.x + ow, o.y), (o.x - mw, o.y), (o.x, o.y - mh), (o.x, o.y + oh),
                       (o.x + ow, o.y + oh - mh), (o.x - mw, o.y + oh - mh)):
            d = (cx - x) ** 2 + (cy - y) ** 2
            if best_d is None or d < best_d:
                best, best_d = (int(round(cx)), int(round(cy))), d
    return best


def normalise(positions: dict[str, tuple[int, int]]) -> dict[str, tuple[int, int]]:
    """Positions moved so the top-left screen sits at 0,0 (Plasma's own layouts start there)."""
    if not positions:
        return positions
    mx = min(p[0] for p in positions.values())
    my = min(p[1] for p in positions.values())
    return {k: (x - mx, y - my) for k, (x, y) in positions.items()}


# ================================================================== SOUND
@dataclass
class Device:
    name: str
    description: str
    volume: float                   # 0..1.5 (100 % = 1)
    muted: bool
    default: bool
    port: str = ""


def _percent(vol: dict) -> float:
    for ch in (vol or {}).values():
        m = re.match(r"\s*(\d+)%", str(ch.get("value_percent", "")))
        if m:
            return int(m.group(1)) / 100
    return 0.0


def devices(kind: str, run=subprocess.run) -> list[Device]:
    """pactl's sinks (outputs) or sources (inputs, monitors left out), the default marked."""
    assert kind in ("sinks", "sources")
    try:
        items = json.loads(out(run, [PACTL, "-f", "json", "list", kind]) or "[]")
    except ValueError:
        items = []
    default = out(run, [PACTL, "get-default-sink" if kind == "sinks" else "get-default-source"]).strip()
    found = []
    for d in items:
        name = d.get("name", "")
        if not name or (kind == "sources" and (name.endswith(".monitor") or d.get("monitor_of_sink") not in (None, "n/a"))):
            continue
        port = d.get("active_port") or ""
        found.append(Device(name, d.get("description") or name, _percent(d.get("volume")), bool(d.get("mute")),
                            name == default, port))
    return found


def volume_args(kind: str, name: str, volume: float) -> list[str]:
    return [PACTL, "set-sink-volume" if kind == "sinks" else "set-source-volume", name, f"{round(volume * 100)}%"]


def default_args(kind: str, name: str) -> list[str]:
    return [PACTL, "set-default-sink" if kind == "sinks" else "set-default-source", name]


def level_command(kind: str, name: str) -> list[str]:
    """What the level bars read: a sink's monitor or the microphone, 8 kHz mono, small chunks."""
    dev = name + ".monitor" if kind == "sinks" else name
    return ["parec", "--raw", "--format=s16le", "--channels=1", "--rate=8000", "--latency-msec=60", "-d", dev]


def peak(chunk: bytes) -> float:
    """The loudest sample of a chunk of signed 16-bit audio, 0..1 (on a log-ish scale, as Plasma's bars are)."""
    import array
    a = array.array("h")
    a.frombytes(chunk[:len(chunk) // 2 * 2])
    if not a:
        return 0.0
    loud = max(abs(min(a)), max(a)) / 32768
    return min(1.0, loud ** 0.5)


def raise_limit(run=subprocess.run) -> bool:
    """Plasma's "Raise maximum volume" (to 150 %): plasmaparc [General] RaiseMaximumVolume."""
    return out(run, ["kreadconfig6", "--file", "plasmaparc", "--group", "General", "--key", "RaiseMaximumVolume",
                     "--default", "false"]).strip() == "true"


def raise_limit_args(on: bool) -> list[str]:
    return ["kwriteconfig6", "--notify", "--file", "plasmaparc", "--group", "General", "--key",
            "RaiseMaximumVolume", "true" if on else "false"]


# ================================================================== NETWORK
def split_terse(line: str) -> list[str]:
    """nmcli -t's fields: split on ':' that isn't escaped (an SSID may hold \\: and \\\\)."""
    fields, cur, esc = [], [], False
    for ch in line:
        if esc:
            cur.append(ch)
            esc = False
        elif ch == "\\":
            esc = True
        elif ch == ":":
            fields.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    fields.append("".join(cur))
    return fields


@dataclass
class WiFi:
    ssid: str
    signal: int
    security: str
    freq: str
    active: bool
    known: bool = False

    @property
    def bars(self) -> int:
        return 0 if self.signal < 15 else 1 if self.signal < 35 else 2 if self.signal < 55 else 3 if self.signal < 75 else 4

    @property
    def band(self) -> str:
        m = re.match(r"(\d+)", self.freq)
        if not m:
            return ""
        mhz = int(m.group(1))
        return "6 GHZ" if mhz >= 5925 else "5 GHZ" if mhz >= 4900 else "2.4 GHZ"


def wifi_on(run=subprocess.run) -> bool:
    return out(run, [NMCLI, "radio", "wifi"]).strip() == "enabled"


def wifi_list(run=subprocess.run, rescan: bool = False) -> list[WiFi]:
    """The networks in reach, one per name (the strongest), the connected one first."""
    text = out(run, [NMCLI, "-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY,FREQ", "dev", "wifi", "list", "--rescan",
                     "yes" if rescan else "auto"], timeout=40)
    known = {split_terse(n)[0] for n in out(run, [NMCLI, "-t", "-f", "NAME,TYPE", "con", "show"]).splitlines()
             if n.endswith(":802-11-wireless")}
    best: dict[str, WiFi] = {}
    for line in text.splitlines():
        f = split_terse(line)
        if len(f) < 5 or not f[1]:
            continue
        w = WiFi(f[1], int(f[2] or 0), f[3], f[4], f[0].strip() == "*", f[1] in known)
        old = best.get(w.ssid)
        if old is None or w.active or (w.signal > old.signal and not old.active):
            best[w.ssid] = w
    return sorted(best.values(), key=lambda w: (not w.active, -w.signal))


@dataclass
class NetDevice:
    device: str
    type: str
    state: str
    connection: str


def net_devices(run=subprocess.run) -> list[NetDevice]:
    found = []
    for line in out(run, [NMCLI, "-t", "-f", "DEVICE,TYPE,STATE,CONNECTION", "dev"]).splitlines():
        f = split_terse(line)
        if len(f) >= 4 and f[1] in ("ethernet", "wifi"):
            found.append(NetDevice(*f[:4]))
    return found


def address(device: str, run=subprocess.run) -> str:
    for line in out(run, [NMCLI, "-t", "-f", "IP4.ADDRESS", "dev", "show", device]).splitlines():
        value = line.split(":", 1)[-1]
        if "/" in value:
            return value.split("/")[0]
    return ""


def connect_args(w: WiFi, password: str | None) -> list[str]:
    """A known network comes up by its saved profile; a new one is joined (nmcli saves it, for every account)."""
    if w.known and password is None:
        return [NMCLI, "con", "up", "id", w.ssid]
    args = [NMCLI, "dev", "wifi", "connect", w.ssid]
    if password:
        args += ["password", password]
    return args


def wifi_switch_args(on: bool) -> list[str]:
    return [NMCLI, "radio", "wifi", "on" if on else "off"]


def hotspot_on(run=subprocess.run) -> bool:
    return any(d.type == "wifi" and d.connection == "Hotspot" and d.state == "connected" for d in net_devices(run))


def hotspot_args(on: bool) -> list[str]:
    return [NMCLI, "dev", "wifi", "hotspot"] if on else [NMCLI, "con", "down", "Hotspot"]


def airplane_on(run=subprocess.run) -> bool:
    """Every radio soft-blocked (Plasma's airplane mode does the same through rfkill)."""
    try:
        data = json.loads(out(run, ["rfkill", "--json"]) or "{}")
    except ValueError:
        return False
    radios = data.get("") or data.get("rfkilldevices") or []
    return bool(radios) and all(r.get("soft") == "blocked" for r in radios)


def airplane_args(on: bool) -> list[str]:
    return ["rfkill", "block" if on else "unblock", "all"]


# ================================================================== BLUETOOTH
@dataclass
class BtDevice:
    mac: str
    name: str
    paired: bool = False
    connected: bool = False
    battery: int | None = None
    kind: str = ""


def bt_powered(run=subprocess.run) -> bool | None:
    """None when there's no Bluetooth at all."""
    text = out(run, [BLUETOOTHCTL, "show"])
    if "Controller" not in text:
        return None
    return bool(re.search(r"Powered:\s*yes", text))


def bt_devices(run=subprocess.run) -> list[BtDevice]:
    found = []
    for line in out(run, [BLUETOOTHCTL, "devices"]).splitlines():
        m = re.match(r"Device\s+([0-9A-F:]{17})\s+(.*)", line.strip())
        if not m:
            continue
        mac, name = m.groups()
        info = out(run, [BLUETOOTHCTL, "info", mac])
        battery = re.search(r"Battery Percentage:\s*0x[0-9a-fA-F]+\s*\((\d+)\)", info)
        kind = re.search(r"Icon:\s*(\S+)", info)
        found.append(BtDevice(mac, name, bool(re.search(r"Paired:\s*yes", info)),
                              bool(re.search(r"Connected:\s*yes", info)), int(battery.group(1)) if battery else None,
                              kind.group(1) if kind else ""))
    return sorted(found, key=lambda d: (not d.connected, not d.paired, d.name.casefold()))


def bt_args(word: str, mac: str = "") -> list[str]:
    assert word in ("connect", "disconnect", "pair", "trust", "remove", "power-on", "power-off")
    if word.startswith("power"):
        return [BLUETOOTHCTL, "power", word.split("-")[1]]
    return [BLUETOOTHCTL, word, mac]


def bt_scan_args(seconds: int = 8) -> list[str]:
    return [BLUETOOTHCTL, "--timeout", str(seconds), "scan", "on"]


# ================================================================== POWER
PROFILES = {"power-saver": "POWER SAVER", "balanced": "BALANCED", "performance": "PERFORMANCE"}


def power_profiles(run=subprocess.run) -> tuple[list[str], str]:
    """(the profiles this PC has, the current one) from power-profiles-daemon; ([], "") without it."""
    text = out(run, [POWERPROFILES, "list"])
    have, now = [], ""
    for line in text.splitlines():
        m = re.match(r"\s*(\*)?\s*([a-z-]+):\s*$", line)
        if m and m.group(2) in PROFILES:
            have.append(m.group(2))
            if m.group(1):
                now = m.group(2)
    return have, now


def profile_args(name: str) -> list[str]:
    return [POWERPROFILES, "set", name]


# PowerDevil's settings for the PC on mains power (Plasma 6's profilesettings: [AC][Display] / [AC][SuspendAndShutdown])
SCREEN_OFF = (("1 MINUTE", 60), ("5 MINUTES", 300), ("10 MINUTES", 600), ("15 MINUTES", 900), ("30 MINUTES", 1800),
              ("1 HOUR", 3600), ("NEVER", 0))
SLEEP_AFTER = (("15 MINUTES", 900), ("30 MINUTES", 1800), ("1 HOUR", 3600), ("2 HOURS", 7200), ("NEVER", 0))
POWER_BUTTON = (("ASK", 16), ("SLEEP", 1), ("SHUT DOWN", 8), ("TURN OFF THE SCREEN", 64), ("NOTHING", 0))


def _read(run, file: str, groups: list[str], key: str, default: str) -> str:
    args = ["kreadconfig6", "--file", file]
    for g in groups:
        args += ["--group", g]
    return out(run, args + ["--key", key, "--default", default]).strip() or default


def _write(file: str, groups: list[str], key: str, value: str) -> list[str]:
    args = ["kwriteconfig6", "--file", file]
    for g in groups:
        args += ["--group", g]
    return args + ["--key", key, value]


def idle_settings(run=subprocess.run) -> dict:
    """{screen_off: seconds or 0, sleep_after: seconds or 0, power_button: action} for mains power."""
    screen_on = _read(run, "powerdevilrc", ["AC", "Display"], "TurnOffDisplayWhenIdle", "true") == "true"
    screen = int(_read(run, "powerdevilrc", ["AC", "Display"], "TurnOffDisplayIdleTimeoutSec", "600") or 600)
    action = int(_read(run, "powerdevilrc", ["AC", "SuspendAndShutdown"], "AutoSuspendAction", "1") or 1)
    sleep = int(_read(run, "powerdevilrc", ["AC", "SuspendAndShutdown"], "AutoSuspendIdleTimeoutSec", "900") or 900)
    button = int(_read(run, "powerdevilrc", ["AC", "SuspendAndShutdown"], "PowerButtonAction", "16") or 16)
    return {"screen_off": screen if screen_on else 0, "sleep_after": sleep if action == 1 else 0,
            "power_button": button}


def idle_commands(screen_off: int | None = None, sleep_after: int | None = None,
                  power_button: int | None = None) -> list[list[str]]:
    cmds = []
    if screen_off is not None:
        cmds.append(_write("powerdevilrc", ["AC", "Display"], "TurnOffDisplayWhenIdle",
                           "true" if screen_off else "false"))
        if screen_off:
            cmds.append(_write("powerdevilrc", ["AC", "Display"], "TurnOffDisplayIdleTimeoutSec", str(screen_off)))
    if sleep_after is not None:
        cmds.append(_write("powerdevilrc", ["AC", "SuspendAndShutdown"], "AutoSuspendAction",
                           "1" if sleep_after else "0"))
        if sleep_after:
            cmds.append(_write("powerdevilrc", ["AC", "SuspendAndShutdown"], "AutoSuspendIdleTimeoutSec",
                               str(sleep_after)))
    if power_button is not None:
        cmds.append(_write("powerdevilrc", ["AC", "SuspendAndShutdown"], "PowerButtonAction", str(power_button)))
    cmds.append(["qdbus6", "org.kde.Solid.PowerManagement", "/org/kde/Solid/PowerManagement",
                 "org.kde.Solid.PowerManagement.refreshStatus"])
    return cmds


def batteries(root: str = POWER_SUPPLY) -> list[tuple[str, int, str]]:
    """[(name, percent, status)] of the PC's own batteries (a desktop has none)."""
    found = []
    try:
        names = sorted(os.listdir(root))
    except OSError:
        return found
    for n in names:
        base = os.path.join(root, n)
        try:
            if open(os.path.join(base, "type")).read().strip() != "Battery":
                continue
            if os.path.exists(os.path.join(base, "scope")) and open(os.path.join(base, "scope")).read().strip() \
                    == "Device":
                continue                                # a mouse's or headphones' battery
            found.append((n, int(open(os.path.join(base, "capacity")).read().strip()),
                          open(os.path.join(base, "status")).read().strip()))
        except (OSError, ValueError):
            continue
    return found


# ================================================================== USERS
@dataclass
class Account:
    user: str
    name: str
    uid: int
    admin: bool
    remote: bool


def accounts(passwd: str | None = None, group: str | None = None) -> list[Account]:
    """The people's accounts (uid 1000-59999 with a login shell); administrators are in the sudo group."""
    passwd = passwd or os.environ.get("PR7OS_PASSWD", "/etc/passwd")
    group = group or os.environ.get("PR7OS_GROUP", "/etc/group")
    admins = set()
    try:
        for line in open(group, encoding="utf-8"):
            f = line.strip().split(":")
            if len(f) >= 4 and f[0] in ("sudo", "wheel"):
                admins.update(u for u in f[3].split(",") if u)
    except OSError:
        pass
    found = []
    try:
        for line in open(passwd, encoding="utf-8"):
            f = line.strip().split(":")
            if len(f) < 7 or not f[2].isdigit():
                continue
            uid = int(f[2])
            if not 1000 <= uid < 60000 or f[6].endswith(("nologin", "false")):
                continue
            found.append(Account(f[0], f[4].split(",")[0] or f[0], uid, f[0] in admins, f[0].endswith("-remote")))
    except OSError:
        pass
    return sorted(found, key=lambda a: (a.remote, a.uid))


LOCK_AFTER = (("1 MINUTE", 1), ("5 MINUTES", 5), ("10 MINUTES", 10), ("15 MINUTES", 15), ("30 MINUTES", 30),
              ("NEVER", 0))


def lock_after(run=subprocess.run) -> int:
    """Minutes before the screen locks by itself (0 = never): kscreenlockerrc [Daemon] Autolock / Timeout."""
    if _read(run, "kscreenlockerrc", ["Daemon"], "Autolock", "true") != "true":
        return 0
    return int(_read(run, "kscreenlockerrc", ["Daemon"], "Timeout", "5") or 5)


def lock_commands(minutes: int) -> list[list[str]]:
    cmds = [_write("kscreenlockerrc", ["Daemon"], "Autolock", "true" if minutes else "false")]
    if minutes:
        cmds.append(_write("kscreenlockerrc", ["Daemon"], "Timeout", str(minutes)))
    cmds.append(["qdbus6", "org.freedesktop.ScreenSaver", "/ScreenSaver", "configure"])
    return cmds


def autologin_user(root: str = "/") -> str:
    """Who SDDM signs in by itself ([Autologin] User= in its config files, the last one read winning)."""
    user = ""
    files = [os.path.join(root, "etc/sddm.conf")]
    conf_d = os.path.join(root, "etc/sddm.conf.d")
    try:
        files += [os.path.join(conf_d, f) for f in sorted(os.listdir(conf_d)) if f.endswith(".conf")]
    except OSError:
        pass
    for path in files:
        section = ""
        try:
            for line in open(path, encoding="utf-8"):
                line = line.strip()
                if line.startswith("["):
                    section = line.strip("[]")
                elif section == "Autologin" and line.startswith("User="):
                    user = line.split("=", 1)[1].strip()
        except OSError:
            continue
    return user


# ================================================================== UPDATES / SECURITY STAMPS
def flatpak_updates(run=subprocess.run) -> list[str]:
    return [l.split("\t")[0] for l in out(run, ["flatpak", "remote-ls", "--updates", "--columns=application"],
                                          timeout=60).splitlines() if l.strip() and l.strip() != "Application ID"]


def security_stamp(root: str = "/") -> float | None:
    """When unattended-upgrades last ran (its stamp file's time)."""
    for p in ("var/lib/apt/periodic/unattended-upgrades-stamp", "var/lib/apt/periodic/upgrade-stamp"):
        try:
            return os.path.getmtime(os.path.join(root, p))
        except OSError:
            continue
    return None


# ================================================================== DEFAULT APPS (what opens what: mimeapps.list)
IMAGES = ("image/jpeg", "image/png", "image/gif", "image/webp", "image/bmp", "image/tiff", "image/avif", "image/heic")
VIDEO = ("video/mp4", "video/x-matroska", "video/webm", "video/x-msvideo", "video/quicktime", "video/mpeg")
AUDIO = ("audio/mpeg", "audio/flac", "audio/ogg", "audio/x-wav", "audio/mp4", "audio/aac", "audio/x-opus+ogg")
ARCHIVES = ("application/zip", "application/x-7z-compressed", "application/x-rar", "application/vnd.rar",
            "application/x-tar", "application/x-compressed-tar", "application/x-xz-compressed-tar",
            "application/x-bzip-compressed-tar", "application/gzip", "application/x-xz", "application/zstd")
# (what it's called, every type the choice is written for; the first is the one asked about)
DEFAULT_GROUPS = [("WEB BROWSER", ("x-scheme-handler/https", "x-scheme-handler/http", "text/html",
                                   "application/xhtml+xml")),
                  ("EMAIL", ("x-scheme-handler/mailto",)),
                  ("FILES AND FOLDERS", ("inode/directory",)),
                  ("TEXT", ("text/plain",)),
                  ("PICTURES", IMAGES), ("MUSIC", AUDIO), ("VIDEO", VIDEO),
                  ("PDF", ("application/pdf",)), ("ARCHIVES", ARCHIVES)]


def _dirs(var: str, default: str) -> list[str]:
    return [d for d in (os.environ.get(var) or default).split(":") if d]


def app_dirs() -> list[str]:
    """Where menu entries are, in precedence order (yours first)."""
    if os.environ.get("PR7OS_APPS_DIRS"):
        return _dirs("PR7OS_APPS_DIRS", "")
    home = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
    return [os.path.join(d, "applications") for d in
            [home] + _dirs("XDG_DATA_DIRS", "/usr/local/share:/usr/share") + ["/var/lib/flatpak/exports/share"]]


def user_mimeapps() -> str:
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(base, "mimeapps.list")


def mimeapps_files() -> list[str]:
    """The mimeapps.list files Plasma reads, in order: yours, then the system's (PR7-OS's family defaults)."""
    return [user_mimeapps()] + [os.path.join(d, "mimeapps.list") for d in _dirs("XDG_CONFIG_DIRS", "/etc/xdg")] + \
        [os.path.join(d, "mimeapps.list") for d in app_dirs()]


def _entries(path: str) -> dict[str, str]:
    keys, main = {}, False
    try:
        for line in open(path, encoding="utf-8", errors="replace"):
            if line.startswith("["):
                if main:
                    break
                main = line.strip() == "[Desktop Entry]"
                continue
            if main and "=" in line:
                k, v = line.rstrip("\n").split("=", 1)
                keys.setdefault(k.strip(), v.strip())
    except OSError:
        pass
    return keys


@dataclass
class AppEntry:
    id: str                         # the menu entry's file name (pr7-e.desktop)
    name: str
    family: bool
    exec: str = ""


def installed_entries() -> dict[str, tuple[AppEntry, dict]]:
    """Every menu entry, yours over the system's: {id: (entry, its keys)}. Helper entries hidden by their own makers
    are left out; KDE's apps hidden by PR7-OS (X-Paragon-Instead) stay choosable."""
    found = {}
    for d in app_dirs():
        try:
            names = sorted(os.listdir(d))
        except OSError:
            continue
        for n in names:
            if not n.endswith(".desktop") or n in found:
                continue
            keys = _entries(os.path.join(d, n))
            if keys.get("Type", "Application") != "Application" or keys.get("Hidden", "").lower() == "true":
                continue
            if keys.get("NoDisplay", "").lower() == "true" and "X-Paragon-Instead" not in keys:
                continue
            found[n] = (AppEntry(n, keys.get("Name", n[:-8]), keys.get("X-KDE-Paragon") == "true",
                                 keys.get("Exec", "").split(" ")[0]), keys)
    return found


def apps_for(mimes: tuple[str, ...], entries=None) -> list[AppEntry]:
    """The apps that open any of these types, the family's first."""
    entries = entries if entries is not None else installed_entries()
    out = [e for e, keys in entries.values()
           if any(m in keys.get("MimeType", "").split(";") for m in mimes)]
    return sorted(out, key=lambda e: (not e.family, e.name.casefold()))


def default_for(mime: str, entries=None) -> str:
    """The app that opens a type now: the first [Default Applications] line naming an installed app."""
    entries = entries if entries is not None else installed_entries()
    for path in mimeapps_files():
        section = ""
        try:
            lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
        except OSError:
            continue
        for line in lines:
            if line.startswith("["):
                section = line.strip()
            elif section == "[Default Applications]" and line.split("=", 1)[0].strip() == mime:
                for app in line.split("=", 1)[1].split(";"):
                    if app.strip() in entries:
                        return app.strip()
    return ""


def set_default(app_id: str, mimes: tuple[str, ...], path: str | None = None) -> None:
    """Your mimeapps.list says app_id opens these types; every other line stays as it was."""
    path = path or user_mimeapps()
    try:
        lines = open(path, encoding="utf-8").read().splitlines()
    except OSError:
        lines = []
    if "[Default Applications]" not in [l.strip() for l in lines]:
        lines += ([""] if lines else []) + ["[Default Applications]"]
    out, section, written = [], "", set()
    for line in lines:
        if line.startswith("["):
            if section == "[Default Applications]":
                out += [f"{m}={app_id}" for m in mimes if m not in written]
                written.update(mimes)
            section = line.strip()
            out.append(line)
            continue
        key = line.split("=", 1)[0].strip()
        if section == "[Default Applications]" and key in mimes:
            if key not in written:
                out.append(f"{key}={app_id}")
                written.add(key)
            continue
        out.append(line)
    if section == "[Default Applications]":
        out += [f"{m}={app_id}" for m in mimes if m not in written]
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path + ".part", "w", encoding="utf-8") as fh:
        fh.write("\n".join(out).strip("\n") + "\n")
    os.replace(path + ".part", path)


def terminals(entries=None) -> list[AppEntry]:
    entries = entries if entries is not None else installed_entries()
    return sorted((e for e, keys in entries.values() if "TerminalEmulator" in keys.get("Categories", "").split(";")),
                  key=lambda e: (not e.family, e.name.casefold()))


def kde_default_args(kind: str, app: AppEntry) -> list[list[str]]:
    """Plasma's own keys for the browser and the terminal (kdeglobals [General])."""
    def w(key: str, value: str) -> list[str]:
        return ["kwriteconfig6", "--file", "kdeglobals", "--group", "General", "--key", key, value]
    if kind == "browser":
        return [w("BrowserApplication", app.id)]
    return [w("TerminalService", app.id), w("TerminalApplication", app.exec or app.id[:-8])]
