#!/usr/bin/env python3
"""One finish for the whole desktop: the Paragon apps' OBSIDIAN / AURORA and Plasma's global theme kept together.

Started with Plasma (/etc/xdg/autostart/pr7os-finish-sync.desktop), it looks every two seconds at both:
- the family's choice, ~/.config/paragon/family-finish (any Paragon app's View > Finish writes it, and every open app
  follows it), and
- Plasma's, LookAndFeelPackage in ~/.config/kdeglobals (System Settings > Global Theme writes it).
When an app switched the finish, Plasma gets the matching Paragon global theme (plasma-apply-lookandfeel, its own tool:
colours, window decoration, the wallpaper's light or dark picture; the panel layout is left alone). When you picked a
Paragon global theme in System Settings, the family file follows, and so do the apps. Picking another global theme
(Breeze ...) leaves the apps as they are. Standard library only (Debian's python3).

    python3 finish_sync.py            keep them together until the session ends
    python3 finish_sync.py --once     one look (tests)
"""
from __future__ import annotations

import os
import subprocess
import sys
import time

THEMES = {"obsidian": "org.paragon.pr7os.obsidian", "aurora": "org.paragon.pr7os.aurora"}


def config_home() -> str:
    return os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")


def family_file() -> str:
    return os.environ.get("PARAGON_FAMILY_FILE") or os.path.join(config_home(), "paragon", "family-finish")


def family() -> str | None:
    try:
        with open(family_file(), encoding="utf-8") as fh:
            v = fh.read().strip().lower()
    except OSError:
        return None
    return v if v in THEMES else None


def set_family(name: str) -> None:
    path = family_file()
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path + ".part", "w", encoding="utf-8") as fh:
        fh.write(name)
    os.replace(path + ".part", path)


def plasma() -> str | None:
    """Plasma's global theme as a finish name, or None when it isn't one of Paragon's (or isn't set yet)."""
    try:
        with open(os.path.join(config_home(), "kdeglobals"), encoding="utf-8") as fh:
            text = fh.read()
    except OSError:
        return None
    group = ""
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("["):
            group = line
        elif group == "[KDE]" and line.startswith("LookAndFeelPackage="):
            pkg = line.split("=", 1)[1].strip()
            return next((name for name, p in THEMES.items() if p == pkg), None)
    return None


def apply_plasma(name: str) -> bool:
    command = os.environ.get("PR7OS_APPLY_LOOKANDFEEL", "plasma-apply-lookandfeel")
    try:
        return subprocess.run([command, "-a", THEMES[name]], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                              timeout=60).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


ICONS = os.environ.get("PR7OS_ICONS", "/usr/share/icons")
ICON_THEMES = {"obsidian": "Paragon-Dark", "aurora": "Paragon"}


def icon_theme() -> str:
    """Plasma's icon theme for this account ([Icons] Theme in kdeglobals; "" when never set)."""
    try:
        with open(os.path.join(config_home(), "kdeglobals"), encoding="utf-8") as fh:
            text = fh.read()
    except OSError:
        return ""
    group = ""
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("["):
            group = line
        elif group == "[Icons]" and line.startswith("Theme="):
            return line.split("=", 1)[1].strip()
    return ""


def change_icons(theme: str) -> bool:
    """Plasma's own tool (it tells running apps to reload their icons), else the key itself."""
    import glob
    tool = os.environ.get("PR7OS_CHANGEICONS") or next(iter(
        glob.glob("/usr/lib/*/libexec/plasma-changeicons") + glob.glob("/usr/libexec/plasma-changeicons")), "")
    command = [tool, theme] if tool else ["kwriteconfig6", "--notify", "--file", "kdeglobals", "--group", "Icons",
                                          "--key", "Theme", theme]
    try:
        return subprocess.run(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def paragon_icons(finish: str | None) -> str:
    """Once per account (0.14.4): Breeze's icons -> the Paragon ones (Breeze recoloured), only while the account still
    has PR7-OS's old default; a theme you chose yourself is left alone, and so is anything after this once."""
    marker = os.path.join(config_home(), "paragon", "icons-paragon")
    if os.path.exists(marker) or not os.path.isdir(os.path.join(ICONS, "Paragon")):
        return ""
    done = ""
    if icon_theme() in ("", "breeze", "breeze-dark"):
        theme = ICON_THEMES.get(finish or "", "Paragon-Dark")
        done = theme if change_icons(theme) else ""
        if not done:
            return ""                                  # tried again at the next sign-in
    os.makedirs(os.path.dirname(marker), exist_ok=True)
    open(marker, "w").close()
    return done


QDBUS = os.environ.get("PR7OS_QDBUS", "qdbus6")
AGENT = "org.kde.plasma.favorites.applications"         # Kickoff / Kicker's favourites in Plasma's activity manager
LINKING = ["org.kde.ActivityManager", "/ActivityManager/Resources/Linking"]
LINK = "org.kde.ActivityManager.ResourcesLinking."     # qdbus6 takes interface.method as one word


def replacements() -> dict[str, str]:
    """KDE's hidden apps (setup_look.HIDE) -> the family app's menu entry that does their job."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import setup_look
    out = {}
    for entry, instead in setup_look.HIDE.items():
        out[entry] = "firefox-esr.desktop" if instead == "Firefox" else instead.lower() + ".desktop"
    return out


def _qdbus(*args: str) -> tuple[bool, str]:
    try:
        done = subprocess.run([QDBUS, *args], capture_output=True, text=True, timeout=10)
        return done.returncode == 0, done.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return False, ""


def favourites_file() -> str:
    return os.path.join(config_home(), "paragon", "favourites-family")


def family_favourites() -> list[tuple[str, str]]:
    """Your launcher's favourites: each hidden KDE app (Dolphin, System Settings ...) swapped for its family app, once
    per app (remembered in favourites-family: one you add back yourself later stays). Through the activity manager's
    own linking calls, which Kickoff follows at once; its saved order gets the new name in the old one's place."""
    try:
        done_before = set(open(favourites_file(), encoding="utf-8").read().split())
    except OSError:
        done_before = set()
    todo = {k: v for k, v in replacements().items() if k not in done_before}
    if not todo:
        return []
    ok, current = _qdbus("org.kde.ActivityManager", "/ActivityManager/Activities",
                         "org.kde.ActivityManager.Activities.CurrentActivity")
    if not ok:
        return []                                       # Plasma not there yet: the next sign-in tries again
    activities = [":global"] + ([current] if current else [])
    swapped = []
    for old, new in todo.items():
        for act in activities:
            if _qdbus(*LINKING, LINK + "IsResourceLinkedToActivity", AGENT, f"applications:{old}", act)[1] != "true":
                continue
            _qdbus(*LINKING, LINK + "UnlinkResourceFromActivity", AGENT, f"applications:{old}", act)
            if _qdbus(*LINKING, LINK + "IsResourceLinkedToActivity", AGENT, f"applications:{new}", act)[1] != "true":
                _qdbus(*LINKING, LINK + "LinkResourceToActivity", AGENT, f"applications:{new}", act)
            swapped.append((old, new))
    order = os.path.join(config_home(), "kactivitymanagerd-statsrc")
    try:
        lines = open(order, encoding="utf-8").read().splitlines()
    except OSError:
        lines = []
    changed = False
    for i, line in enumerate(lines):
        if not line.startswith("ordering="):
            continue
        items = line[len("ordering="):].split(",")
        new_items = []
        for it in items:
            name = it[len("applications:"):] if it.startswith("applications:") else ""
            if name in todo:
                it = f"applications:{todo[name]}"
            if it not in new_items:
                new_items.append(it)
        if new_items != items:
            lines[i] = "ordering=" + ",".join(new_items)
            changed = True
    if changed:
        with open(order, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
    os.makedirs(os.path.dirname(favourites_file()), exist_ok=True)
    with open(favourites_file(), "w", encoding="utf-8") as fh:
        fh.write("\n".join(sorted(done_before | set(todo))) + "\n")
    return swapped


# Plasma's clipboard icon into the tray's hidden list (it stays loaded: Klipper feeds PR7-CB), through plasmashell's
# own scripting; prints "hidden" when a tray took it
CLIPBOARD_SCRIPT = """
var done = false;
panels().forEach(function (p) {
    p.widgets("org.kde.plasma.systemtray").forEach(function (t) {
        var tray = desktopById(t.readConfig("SystrayContainmentId"));
        if (!tray) { return; }
        tray.currentConfigGroup = ["General"];
        var list = function (v) { return !v ? [] : (typeof v === "string" ? v.split(",") : v); };
        var hidden = list(tray.readConfig("hiddenItems")).filter(function (x) { return x; });
        if (hidden.indexOf("org.kde.plasma.clipboard") < 0) { hidden.push("org.kde.plasma.clipboard"); }
        var shown = list(tray.readConfig("shownItems")).filter(function (x) { return x && x !== "org.kde.plasma.clipboard"; });
        tray.writeConfig("hiddenItems", hidden);
        tray.writeConfig("shownItems", shown);
        tray.reloadConfig();
        done = true;
    });
});
print(done ? "hidden" : "no tray");
"""
KWRITECONFIG = os.environ.get("PR7OS_KWRITECONFIG", "kwriteconfig6")


def clipboard_family() -> str:
    """Once per account (0.14.11): Plasma's clipboard out of sight, PR7-CB in front. Its tray icon hidden (Klipper
    itself keeps running: PR7-CB reads its history), and its Meta+V popup switched off so Meta+V opens PR7-CB (taken
    from the next sign-in: Plasma's shortcut keeper reads its file when it starts)."""
    marker = os.path.join(config_home(), "paragon", "clipboard-family")
    if os.path.exists(marker):
        return ""
    ok, said = _qdbus("org.kde.plasmashell", "/PlasmaShell", "org.kde.PlasmaShell.evaluateScript", CLIPBOARD_SCRIPT)
    if not ok or "hidden" not in said:
        return ""                                   # Plasma's panel not up yet: the next sign-in tries again
    try:
        subprocess.run([KWRITECONFIG, "--file", "kglobalshortcutsrc", "--group", "plasmashell", "--key",
                        "show-on-mouse-pos", "none,Meta+V,Show Clipboard Items at Mouse Position"],
                       capture_output=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        pass
    os.makedirs(os.path.dirname(marker), exist_ok=True)
    open(marker, "w").close()
    return "hidden"


class Sync:
    def __init__(self):
        self.last_family = family()
        self.last_plasma = plasma()
        paragon_icons(self.last_family or self.last_plasma)
        for once in (family_favourites, clipboard_family):
            try:
                once()
            except Exception:  # noqa: BLE001 - these never stop the finish keeping together
                pass
        marker = os.path.join(config_home(), "paragon", "apply-at-sign-in")
        if os.path.exists(marker):                       # settings copied in (Welcome's COPY MY SETTINGS): they win
            try:
                os.remove(marker)
            except OSError:
                pass
            if self.last_family and self.last_family != self.last_plasma and apply_plasma(self.last_family):
                self.last_plasma = plasma() or self.last_family
        # at sign-in Plasma's own choice wins: you may have changed it in System Settings while nothing was watching
        elif self.last_plasma and self.last_plasma != self.last_family:
            set_family(self.last_plasma)
            self.last_family = self.last_plasma

    def step(self) -> str:
        """One look; what was done ("plasma", "family" or "")."""
        f, p = family(), plasma()
        done = ""
        if f and f != self.last_family and f != p:       # an app switched: Plasma follows
            if apply_plasma(f):
                p = plasma() or f
                done = "plasma"
        elif p and p != self.last_plasma and p != f:     # System Settings switched to a Paragon theme: the apps follow
            set_family(p)
            f = p
            done = "family"
        self.last_family, self.last_plasma = f, p
        return done


def main(argv: list[str]) -> int:
    sync = Sync()
    if "--once" in argv:
        print(sync.step())
        return 0
    while True:
        time.sleep(2)
        try:
            sync.step()
        except Exception:  # noqa: BLE001 - a bad moment (a file half-written) is tried again in two seconds
            pass


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
