#!/usr/bin/env python3
"""What the paragon-pr7os-look package does once its files are in place (its postinst), and undoes on removal.

    python3 setup_look.py configure [--strict]     after installing or updating (and on Plasma's own updates)
    python3 setup_look.py menus                    an app installed or updated: KDE's duplicates hidden, LibreOffice's
                                                   entries renamed, every shown app's icon on the family key
    python3 setup_look.py triggered NAMES          dpkg's triggers: menus when they're all menu entries, else configure
    python3 setup_look.py remove                   the package's removal: Plasma's, GRUB's and Debian's own back

Every step can run any number of times (each update runs it again):
- the "paragon" Plasma style: Breeze Dark's art (copied from the installed Plasma, so it always matches it) with the
  family's colours (/usr/share/paragon/plasma-colors): the panel and launcher stay dark in both finishes;
- font and icon caches, the menu's desktop entries;
- the boot menu's fonts (grub-fonts.py), and on an installed system update-grub;
- the boot splash (Plymouth) and the initramfs that shows it (installed systems only: the ISO's build makes its own);
- the lock screen's look (lockscreen.py; --strict stops on a Plasma it doesn't recognise, as the ISO's build wants);
- the system's name: Debian's os-release diverted, NAME / PRETTY_NAME / LOGO Paragon's, ID still "debian";
- the account picture: accounts with no picture, or still Debian's (byte for byte a file Debian ships), get Paragon's
  (AccountsService's icon, which the login and lock screens read, and ~/.face.icon); a picture you chose is never
  touched. New accounts get it from /etc/skel: Debian's /etc/skel/.face(.icon) (desktop-base's swirl) is diverted to
  /etc/paragon/skel-orig (outside skel, or every new account would get copies) and replaced by a link to Paragon's.
Standard library only: it runs with Debian's python3, before or without the apps' environment.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

SHARE = Path("/usr/share/paragon")
STYLE = Path("/usr/share/plasma/desktoptheme/paragon")
BREEZE_DARK = Path("/usr/share/plasma/desktoptheme/breeze-dark")
GRUB_THEME = Path("/usr/share/grub/themes/paragon")
OS_RELEASE = Path("/usr/lib/os-release")
OS_RELEASE_DEBIAN = Path("/usr/lib/os-release.debian")
NAMES = {"NAME": '"Paragon PR7-OS"', "PRETTY_NAME": '"Paragon PR7-OS (based on Debian 13)"', "LOGO": "pr7os",
         "HOME_URL": '"https://github.com/ARYEZ/Paragon-PR7-OS"',
         "SUPPORT_URL": '"https://github.com/ARYEZ/Paragon-PR7-OS/issues"',
         "BUG_REPORT_URL": '"https://github.com/ARYEZ/Paragon-PR7-OS/issues"'}


def run(*cmd: str, check: bool = False) -> int:
    """A step's command; a missing tool (a minimal system) is skipped, not fatal, unless check."""
    if not shutil.which(cmd[0]):
        print(f"setup: {cmd[0]} isn't installed, skipped")
        return 0
    done = subprocess.run(list(cmd))
    if check and done.returncode:
        raise SystemExit(f"setup: {' '.join(cmd)} failed")
    return done.returncode


def installed_system() -> bool:
    """A real installed system (GRUB set up on a disk), not the ISO's build or a container."""
    return Path("/boot/grub/grub.cfg").exists() and not Path("/run/live").exists()


def plasma_style() -> None:
    src = BREEZE_DARK if BREEZE_DARK.is_dir() else Path("/usr/share/plasma/desktoptheme/default")
    if not src.is_dir():
        print("setup: no Plasma style to start from, skipped")
        return
    if STYLE.exists():
        shutil.rmtree(STYLE)
    shutil.copytree(src, STYLE, symlinks=True)
    shutil.copy2(SHARE / "plasma-colors", STYLE / "colors")
    meta = STYLE / "metadata.json"
    if meta.exists():
        m = json.loads(meta.read_text(encoding="utf-8"))
        kp = m.setdefault("KPlugin", {})
        kp.update({"Id": "paragon", "Name": "Paragon", "Description": "Breeze's art in the Paragon family's colours"})
        for k in [k for k in kp if k.startswith(("Name[", "Description["))]:
            del kp[k]
        meta.write_text(json.dumps(m, indent=2), encoding="utf-8")
    desk = STYLE / "metadata.desktop"
    if desk.exists():
        t = desk.read_text(encoding="utf-8")
        t = re.sub(r"^Name(\[.*\])?=.*$", "", t, flags=re.M)
        t = re.sub(r"^X-KDE-PluginInfo-Name=.*$", "X-KDE-PluginInfo-Name=paragon", t, flags=re.M)
        desk.write_text(t.replace("[Desktop Entry]", "[Desktop Entry]\nName=Paragon", 1), encoding="utf-8")


def os_release() -> None:
    listed = subprocess.run(["dpkg-divert", "--list", str(OS_RELEASE)], capture_output=True, text=True).stdout
    if "paragon" not in listed:
        subprocess.run(["dpkg-divert", "--package", "paragon", "--divert", str(OS_RELEASE_DEBIAN), "--rename",
                        "--add", str(OS_RELEASE)], check=True)
    keep = dict(re.findall(r"^(\w+)=(.*)$", OS_RELEASE_DEBIAN.read_text(encoding="utf-8"), re.M))
    keep.update(NAMES)
    OS_RELEASE.write_text("".join(f"{k}={v}\n" for k, v in keep.items()), encoding="utf-8")


# --------------------------------------------------------------------------- Print belongs to PR7-Q
SPECTACLE_KEYS = Path("/usr/share/kglobalaccel/org.kde.spectacle.desktop")
SPECTACLE_OFF = Path("/usr/share/kglobalaccel/org.kde.spectacle.desktop.paragon-off")


def spectacle_keys_off() -> None:
    """Plasma gives an app the shortcuts of its entry in /usr/share/kglobalaccel: Spectacle's claims Print (and Shift /
    Meta+Print), which are PR7-Q's on PR7-OS. Its entry is diverted aside (kglobalaccel only reads *.desktop there);
    Spectacle itself stays installed and in the menu."""
    listed = subprocess.run(["dpkg-divert", "--list", str(SPECTACLE_KEYS)], capture_output=True, text=True).stdout \
        if shutil.which("dpkg-divert") else ""
    if "paragon" in listed or not (SPECTACLE_KEYS.exists() or SPECTACLE_KEYS.is_symlink()):
        return
    subprocess.run(["dpkg-divert", "--package", "paragon", "--divert", str(SPECTACLE_OFF), "--rename", "--add",
                    str(SPECTACLE_KEYS)], check=True)


def spectacle_keys_on() -> None:
    if not shutil.which("dpkg-divert"):
        return
    listed = subprocess.run(["dpkg-divert", "--list", str(SPECTACLE_KEYS)], capture_output=True, text=True).stdout
    if "paragon" in listed:
        subprocess.run(["dpkg-divert", "--package", "paragon", "--rename", "--remove", str(SPECTACLE_KEYS)], check=True)


KRUNNER_KEYS = Path("/usr/share/kglobalaccel/org.kde.krunner.desktop")
KRUNNER_ORIG = Path("/usr/share/kglobalaccel/org.kde.krunner.desktop.paragon-orig")


def krunner_keys() -> None:
    """Alt+Space is PR7-LN's on PR7-OS (Flow Launcher's key); KRunner keeps Alt+F2 and the Search key. Its kglobalaccel
    entry (the 0.4.0 boot test: an /etc/xdg default didn't move it) is diverted, and a copy whose X-KDE-Shortcuts
    leave Alt+Space out takes its place; Plasma's own updates re-run this through the look's dpkg trigger."""
    if not shutil.which("dpkg-divert"):
        return
    listed = subprocess.run(["dpkg-divert", "--list", str(KRUNNER_KEYS)], capture_output=True, text=True).stdout
    if "paragon" not in listed:
        if not (KRUNNER_KEYS.exists() or KRUNNER_KEYS.is_symlink()):
            return
        subprocess.run(["dpkg-divert", "--package", "paragon", "--divert", str(KRUNNER_ORIG), "--rename", "--add",
                        str(KRUNNER_KEYS)], check=True)
    if not KRUNNER_ORIG.exists():
        return
    lines = KRUNNER_ORIG.read_text(encoding="utf-8").splitlines()
    out = []
    for line in lines:
        if line.startswith("X-KDE-Shortcuts="):
            keys = [k for k in line.split("=", 1)[1].split(",") if k.strip() and k.strip().lower() != "alt+space"]
            line = "X-KDE-Shortcuts=" + ",".join(keys or ["Alt+F2"])
        out.append(line)
    if KRUNNER_KEYS.is_symlink():
        KRUNNER_KEYS.unlink()
    KRUNNER_KEYS.write_text("\n".join(out) + "\n", encoding="utf-8")


def krunner_keys_back() -> None:
    if not shutil.which("dpkg-divert"):
        return
    listed = subprocess.run(["dpkg-divert", "--list", str(KRUNNER_KEYS)], capture_output=True, text=True).stdout
    if "paragon" in listed:
        KRUNNER_KEYS.unlink(missing_ok=True)
        subprocess.run(["dpkg-divert", "--package", "paragon", "--rename", "--remove", str(KRUNNER_KEYS)], check=True)


# --------------------------------------------------------------------------- LibreOffice's splash
LO_PROGRAM = Path(os.environ.get("PR7OS_LO_PROGRAM", "/usr/lib/libreoffice/program"))
LO_RC = Path(os.environ.get("PR7OS_LO_RC", "/etc/libreoffice/sofficerc"))
LO_ART = Path(os.environ.get("PR7OS_LO_ART", "/usr/share/paragon/libreoffice"))
LO_PICTURES = ("intro.png", "intro-highres.png")
# the progress bar under the splash (assets.LO_SPLASH: 640 x 300 at 1x): the family's orange on onyx, pearl text
LO_PROGRESS = {"Logo": "1", "NativeProgress": "false", "ProgressBarColor": "242,120,30",
               "ProgressFrameColor": "28,28,32", "ProgressTextColor": "232,232,234", "ProgressPosition": "40,262",
               "ProgressSize": "560,4", "ProgressTextBaseline": "250"}


def _orig(path: Path) -> Path:
    return path.with_name(path.name + ".paragon-orig")


def _divert(path: Path) -> bool:
    """LibreOffice's own file set aside (its updates go there too); False when there's nothing to set aside."""
    listed = subprocess.run(["dpkg-divert", "--list", str(path)], capture_output=True, text=True).stdout
    if "paragon" in listed:
        return True
    if not (path.exists() or path.is_symlink()):
        return False
    subprocess.run(["dpkg-divert", "--package", "paragon", "--divert", str(_orig(path)), "--rename", "--add",
                    str(path)], check=True)
    return True


def _undivert(path: Path) -> None:
    listed = subprocess.run(["dpkg-divert", "--list", str(path)], capture_output=True, text=True).stdout
    if "paragon" in listed:
        path.unlink(missing_ok=True)
        subprocess.run(["dpkg-divert", "--package", "paragon", "--rename", "--remove", str(path)], check=True)


def sofficerc(original: str) -> str:
    """LibreOffice's sofficerc with the splash's progress bar in the family's colours, everything else as it was."""
    out, seen = [], set()
    for line in original.splitlines():
        key = line.split("=", 1)[0].strip()
        if key in LO_PROGRESS:
            out.append(f"{key}={LO_PROGRESS[key]}")
            seen.add(key)
        else:
            out.append(line)
    missing = [f"{k}={v}" for k, v in LO_PROGRESS.items() if k not in seen]
    if missing:
        at = next((i + 1 for i, line in enumerate(out) if line.strip() == "[Bootstrap]"), None)
        if at is None:
            out = ["[Bootstrap]"] + missing + out
        else:
            out[at:at] = missing
    return "\n".join(out) + "\n"


def libreoffice_look() -> None:
    """LibreOffice's splash in the family look: its pictures and its sofficerc (the progress bar's colours: Debian's
    frame is green) set aside, ours in their place; its updates land on the set-aside copies and the look's dpkg
    trigger runs this again."""
    if not LO_PROGRAM.is_dir() or not shutil.which("dpkg-divert"):
        return
    for name in LO_PICTURES:
        target, ours = LO_PROGRAM / name, LO_ART / name
        if ours.exists() and _divert(target):
            if target.is_symlink():
                target.unlink()
            shutil.copyfile(ours, target)
    if _divert(LO_RC) and _orig(LO_RC).exists():
        if LO_RC.is_symlink():
            LO_RC.unlink()
        LO_RC.write_text(sofficerc(_orig(LO_RC).read_text(encoding="utf-8")), encoding="utf-8")


LO_CONFIG = [Path(d) for d in os.environ.get(
    "PR7OS_LO_CONFIG", "/usr/share/libreoffice/share/config:/usr/lib/libreoffice/share/config").split(":")]
LO_ICON_SETS = ("images_breeze.zip", "images_breeze_dark.zip", "images_breeze_svg.zip", "images_breeze_dark_svg.zip")
LO_APPS = Path(os.environ.get("PR7OS_LO_APPS", "/usr/share/applications"))
# menu entry -> (icon, name, what it is): Paragon Office's names (assets.LO_NAMES)
LO_MENU = {"libreoffice-writer.desktop": ("writer", "PR7-WD", "Paragon Office documents"),
           "libreoffice-calc.desktop": ("calc", "PR7-SH", "Paragon Office sheets"),
           "libreoffice-impress.desktop": ("impress", "PR7-SL", "Paragon Office slides"),
           "libreoffice-startcenter.desktop": ("startcenter", "PR7-OF", "Paragon Office")}
VENV_PYTHON = os.environ.get("PR7OS_VENV_PYTHON", "/opt/paragon/venv/bin/python")
# 0.13.8 copied PR7-WD's textures here (LibreOffice's backgrounds folder); 0.13.9 went back to the colour: removed
LO_GALLERY = Path(os.environ.get("PR7OS_LO_GALLERY", "/usr/lib/libreoffice/share/gallery/backgrounds"))
LO_OLD_TEXTURES = ("paragon-obsidian.png", "paragon-aurora.png")


def libreoffice_icons() -> None:
    """LibreOffice's Breeze icon sets (light and dark: LibreOffice picks them by itself on Plasma, the dark one on
    OBSIDIAN) recoloured into the family's hues by lo_icons.py (Pillow, in the apps' Python); LibreOffice's own set
    aside. Only redone when its own set is newer than ours (its updates land on the set-aside copy)."""
    if not shutil.which("dpkg-divert") or not Path(VENV_PYTHON).exists():
        return
    for folder in LO_CONFIG:
        for name in LO_ICON_SETS:
            target = folder / name
            if target.is_symlink() or not _divert(target):
                continue
            orig = _orig(target)
            if not orig.exists():
                continue
            if target.exists() and target.stat().st_mtime >= orig.stat().st_mtime:
                continue
            subprocess.run([VENV_PYTHON, str(SHARE / "lo_icons.py"), str(orig), str(target)], check=False)


def menu_entry(original: str, icon: str, name: str, generic: str) -> str:
    """A LibreOffice menu entry as Paragon Office's: in its [Desktop Entry] group our icon, name and description (the
    translated Name[xx] / GenericName[xx] / Comment[xx] lines go, or Plasma would show LibreOffice's in other
    languages); the rest (Exec, MimeType, its actions with their own names) as LibreOffice wrote it."""
    out, main = [], False
    for line in original.splitlines():
        if line.startswith("["):
            main = line.strip() == "[Desktop Entry]"
            out.append(line)
            if main:
                out += [f"Name={name}", f"GenericName={generic}", f"Comment={generic}", f"Icon={icon}"]
            continue
        key = line.split("=", 1)[0].split("[", 1)[0].strip()
        if main and key in ("Name", "GenericName", "Comment", "Icon", "X-GNOME-FullName"):
            continue
        out.append(line)
    return "\n".join(out) + "\n"


def libreoffice_menu() -> None:
    """Writer, Calc, Impress and the start centre as PR7-WD, PR7-SH, PR7-SL and PR7-OF with Paragon icons in the menu
    (and so on the taskbar, which takes a window's icon from its entry): their entries set aside, ours in place."""
    if not shutil.which("dpkg-divert"):
        return
    for entry, (icon, name, generic) in LO_MENU.items():
        target = LO_APPS / entry
        if not _divert(target) or not _orig(target).exists():
            continue
        text = menu_entry(_orig(target).read_text(encoding="utf-8"), f"{LO_ART}/icons/{icon}.png", name, generic)
        if target.is_symlink():
            target.unlink()
        target.write_text(text, encoding="utf-8")


def libreoffice_leftovers() -> None:
    """Files an earlier look left in LibreOffice's own folders (dpkg doesn't know them, so it can't remove them)."""
    for name in LO_OLD_TEXTURES:
        (LO_GALLERY / name).unlink(missing_ok=True)


def libreoffice_back() -> None:
    if not shutil.which("dpkg-divert"):
        return
    for name in LO_PICTURES:
        _undivert(LO_PROGRAM / name)
    _undivert(LO_RC)
    for folder in LO_CONFIG:
        for name in LO_ICON_SETS:
            if not (folder / name).is_symlink():
                _undivert(folder / name)
    for name in LO_MENU:
        _undivert(LO_APPS / name)
    libreoffice_leftovers()


# --------------------------------------------------------------------------- KDE's apps the family replaces
APPS = Path(os.environ.get("PR7OS_APPS", "/usr/share/applications"))
# KDE's menu entry -> the family app (or browser) that does its job on PR7-OS. Hidden, never removed: the programs stay
# for anything that calls them, they just aren't offered twice in the menu and search.
HIDE = {"org.kde.dolphin.desktop": "PR7-E", "org.kde.kate.desktop": "PR7-W", "org.kde.kwrite.desktop": "PR7-W",
        "org.kde.okular.desktop": "PR7-R", "org.kde.gwenview.desktop": "PR7-P", "org.kde.elisa.desktop": "PR7-M",
        "org.kde.dragonplayer.desktop": "PR7-M", "org.kde.ark.desktop": "PR7-Z", "org.kde.spectacle.desktop": "PR7-Q",
        "org.kde.konsole.desktop": "PR7-TM", "org.kde.plasma-systemmonitor.desktop": "PR7-SM",
        "org.kde.filelight.desktop": "PR7-DU", "org.kde.kfind.desktop": "PR7-IS",
        "org.kde.konqueror.desktop": "Firefox", "kfmclient_html.desktop": "Firefox",
        "systemsettings.desktop": "PR7-SS", "org.kde.discover.desktop": "PR7-SW"}


# autostart entries the family replaces: Discover's update notifier (PR7-OS's daily check tells about every update and
# opens PR7-SW). Hidden=true in an autostart entry = not started.
AUTOSTART = Path(os.environ.get("PR7OS_AUTOSTART", "/etc/xdg/autostart"))
AUTOSTART_OFF = {"org.kde.discover.notifier.desktop": "PR7-OS update check"}


def hidden_entry(original: str, instead: str, key: str = "NoDisplay") -> str:
    """The entry as KDE wrote it, with NoDisplay=true (menus and search skip it; Open with and other programs still
    find it) or, for an autostart entry, Hidden=true (not started) in its [Desktop Entry] group."""
    out, main = [], False
    for line in original.splitlines():
        if line.startswith("["):
            main = line.strip() == "[Desktop Entry]"
            out.append(line)
            if main:
                out += [f"{key}=true", f"X-Paragon-Instead={instead}"]
            continue
        if main and line.split("=", 1)[0].strip() in (key, "X-Paragon-Instead"):
            continue
        out.append(line)
    return "\n".join(out) + "\n"


def hide_duplicates() -> None:
    """KDE's file manager, editors, viewers, players, terminal ... out of the menu: the family's apps do their jobs
    (their entries set aside, a hidden copy in place; the look's dpkg triggers on these files redo it after updates)."""
    if not shutil.which("dpkg-divert"):
        return
    for entry, instead in HIDE.items():
        target = APPS / entry
        if not _divert(target) or not _orig(target).exists():
            continue
        text = hidden_entry(_orig(target).read_text(encoding="utf-8"), instead)
        if target.is_symlink():
            target.unlink()
        if not target.exists() or target.read_text(encoding="utf-8") != text:
            target.write_text(text, encoding="utf-8")


def autostart_off() -> None:
    """Discover's notifier not started at sign-in (its entry set aside, a Hidden=true copy in place)."""
    if not shutil.which("dpkg-divert"):
        return
    for entry, instead in AUTOSTART_OFF.items():
        target = AUTOSTART / entry
        if not _divert(target) or not _orig(target).exists():
            continue
        text = hidden_entry(_orig(target).read_text(encoding="utf-8"), instead, key="Hidden")
        if target.is_symlink():
            target.unlink()
        if not target.exists() or target.read_text(encoding="utf-8") != text:
            target.write_text(text, encoding="utf-8")


def show_duplicates() -> None:
    if not shutil.which("dpkg-divert"):
        return
    for entry in HIDE:
        _undivert(APPS / entry)
    for entry in AUTOSTART_OFF:
        _undivert(AUTOSTART / entry)


# --------------------------------------------------------------------------- the account picture
FACE = "usr/share/paragon/face.png"
DEBIAN_PICTURES = ("usr/share/desktop-base", "usr/share/pixmaps", "usr/share/images/desktop-base")


def accounts(root: Path) -> list[tuple[str, int, int, Path]]:
    """People's accounts (uid 1000-59999 with a home folder): name, uid, gid, home."""
    out = []
    try:
        lines = (root / "etc/passwd").read_text(encoding="utf-8").splitlines()
    except OSError:
        return out
    for line in lines:
        f = line.split(":")
        if len(f) >= 7 and f[2].isdigit() and 1000 <= int(f[2]) < 60000:
            home = root / f[5].lstrip("/")
            if home.is_dir():
                out.append((f[0], int(f[2]), int(f[3]), home))
    return out


SKEL_FACES = ("etc/skel/.face.icon", "etc/skel/.face")
SKEL_ORIG = "etc/paragon/skel-orig"          # same filesystem as /etc/skel (dpkg-divert --rename renames)


def skel_orig(root: Path, rel: str) -> Path:
    return root / SKEL_ORIG / Path(rel).name


def skel_faces(root: Path = Path("/")) -> None:
    """New accounts copy /etc/skel: Debian's pictures there (owned by desktop-base, which dpkg won't let another
    package overwrite) are diverted to .paragon-orig, and a link to Paragon's takes their place."""
    for rel in SKEL_FACES:
        path = root / rel
        if path.is_symlink() and os.readlink(path) == "/" + FACE:
            continue                                     # already Paragon's (every update runs this again)
        listed = subprocess.run(["dpkg-divert", "--list", "/" + rel], capture_output=True, text=True).stdout \
            if root == Path("/") and shutil.which("dpkg-divert") else ""
        if "paragon" not in listed and (path.exists() or path.is_symlink()):
            orig = skel_orig(root, rel)
            orig.parent.mkdir(parents=True, exist_ok=True)
            if root == Path("/") and shutil.which("dpkg-divert"):
                subprocess.run(["dpkg-divert", "--package", "paragon", "--divert", "/" + str(orig.relative_to(root)),
                                "--rename", "--add", "/" + rel], check=True)
            else:                                        # tests: a stand-in root, the same outcome
                path.rename(orig)
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.is_symlink() or path.exists():
            path.unlink()
        path.symlink_to("/" + FACE)


def unskel_faces(root: Path = Path("/")) -> None:
    for rel in SKEL_FACES:
        path = root / rel
        if path.is_symlink() and os.readlink(path) == "/" + FACE:
            path.unlink()
        if root == Path("/") and shutil.which("dpkg-divert"):
            listed = subprocess.run(["dpkg-divert", "--list", "/" + rel], capture_output=True, text=True).stdout
            if "paragon" in listed:
                subprocess.run(["dpkg-divert", "--package", "paragon", "--rename", "--remove", "/" + rel], check=True)
        else:
            orig = skel_orig(root, rel)
            if orig.exists() or orig.is_symlink():
                orig.rename(path)


def debian_pictures(root: Path) -> set[bytes]:
    found = set()
    for rel in SKEL_FACES:                               # what accounts made before PR7-OS's look copied from skel
        orig = skel_orig(root, rel)
        if orig.is_file():
            found.add(orig.read_bytes())
    for d in DEBIAN_PICTURES:
        for f in (root / d).rglob("*") if (root / d).is_dir() else []:
            if f.is_file() and f.suffix.lower() in (".png", ".jpg", ".jpeg", ".svg") and f.stat().st_size < 4_000_000:
                found.add(f.read_bytes())
    return found


def replaceable(path: Path, ours: bytes, debian: set[bytes]) -> bool:
    """No picture, a broken link, ours (refreshed), or byte for byte one of Debian's: not something you chose."""
    if not path.exists():
        return True
    try:
        data = path.read_bytes()
    except OSError:
        return False
    return data == ours or data in debian


def set_icon_line(user_file: Path, icon: str | None) -> None:
    """AccountsService's [User] Icon= line set (or removed), the rest of the file kept."""
    lines = user_file.read_text(encoding="utf-8").splitlines() if user_file.exists() else ["[User]"]
    lines = [l for l in lines if not l.startswith("Icon=")]
    if icon is not None:
        if "[User]" not in lines:
            lines.insert(0, "[User]")
        lines.insert(lines.index("[User]") + 1, f"Icon={icon}")
    user_file.parent.mkdir(parents=True, exist_ok=True)
    user_file.write_text("\n".join(lines) + "\n", encoding="utf-8")


def faces(root: Path = Path("/")) -> list[str]:
    face = root / FACE
    if not face.exists():
        return []
    ours, debian = face.read_bytes(), debian_pictures(root)
    given = []
    for name, uid, gid, home in accounts(root):
        acc = root / "var/lib/AccountsService"
        icon = acc / "icons" / name
        user_file = acc / "users" / name
        listed = ""
        if user_file.exists():
            m = re.search(r"^Icon=(.*)$", user_file.read_text(encoding="utf-8"), re.M)
            listed = m.group(1).strip() if m else ""
        listed_path = root / listed.lstrip("/") if listed else icon
        if not (replaceable(icon, ours, debian) and replaceable(listed_path, ours, debian)):
            continue                                     # a picture of your own
        icon.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(face, icon)
        set_icon_line(user_file, "/var/lib/AccountsService/icons/" + name)
        dot = home / ".face.icon"
        if dot.is_symlink() or replaceable(dot, ours, debian):
            dot.unlink(missing_ok=True)
            dot.symlink_to("/" + FACE)
            try:
                os.lchown(dot, uid, gid)
            except OSError:
                pass
        given.append(name)
    if given:
        run("systemctl", "try-restart", "accounts-daemon.service")      # it caches pictures
    return given


def unfaces(root: Path = Path("/")) -> None:
    face = root / FACE
    if not face.exists():
        return
    ours = face.read_bytes()
    for name, _uid, _gid, home in accounts(root):
        icon = root / "var/lib/AccountsService/icons" / name
        if icon.exists() and icon.read_bytes() == ours:
            icon.unlink()
            set_icon_line(root / "var/lib/AccountsService/users" / name, None)
        dot = home / ".face.icon"
        if dot.is_symlink() and os.readlink(dot) == "/" + FACE:
            dot.unlink()


# --------------------------------------------------------------------------- the icons: Breeze in the family's hues
ICONS = Path(os.environ.get("PR7OS_ICONS", "/usr/share/icons"))
ICON_THEMES = (("breeze", "Paragon", "Paragon", "breeze,hicolor"),
               ("breeze-dark", "Paragon-Dark", "Paragon Dark", "breeze-dark,breeze,hicolor"))


def _recolour_svg():
    """lo_icons.py's colour moves (blue -> red, green / yellow -> orange, cyan / purple -> pink; greys kept) for SVG
    text: standard library only, so Debian's python3 runs it."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("lo_icons", SHARE / "lo_icons.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.svg


def _theme_source_stamp(src: Path) -> str:
    """What the theme was made from: Breeze's own version (its index.theme's time and size) + this recipe's."""
    index = src / "index.theme"
    st = index.stat()
    return f"{int(st.st_mtime)}:{st.st_size}:recipe-1"


def icon_theme(src: Path, dst: Path, name: str, inherits: str, recolour) -> bool:
    """dst = src with every coloured SVG recoloured into the family's hues; files with nothing to change and Breeze's
    own links point back into src (no second copy of what's already right). Built beside, then swapped in."""
    if not (src / "index.theme").exists():
        return False
    stamp = _theme_source_stamp(src)
    marker = dst / ".paragon-from"
    if marker.exists() and marker.read_text(encoding="utf-8") == stamp:
        return False                                   # Breeze unchanged since: nothing to do
    part = dst.with_name(dst.name + ".part")
    if part.exists():
        shutil.rmtree(part)
    for folder, dirs, files in os.walk(src, followlinks=False):
        rel = Path(folder).relative_to(src)
        out = part / rel
        out.mkdir(parents=True, exist_ok=True)
        for d in dirs:                                 # a linked folder (Breeze has some): the same link
            if (Path(folder) / d).is_symlink():
                os.symlink(os.readlink(Path(folder) / d), out / d)
        dirs[:] = [d for d in dirs if not (Path(folder) / d).is_symlink()]
        for f in files:
            here = Path(folder) / f
            if f == "index.theme":
                text = here.read_text(encoding="utf-8")
                text = re.sub(r"(?m)^Name=.*$", f"Name={name}", text, count=1)
                text = re.sub(r"(?m)^Name\[.*\n", "", text)
                text = re.sub(r"(?m)^Comment=.*$", "Comment=Breeze in the Paragon family's colours", text, count=1)
                text = re.sub(r"(?m)^Comment\[.*\n", "", text)
                text = re.sub(r"(?m)^Inherits=.*$", f"Inherits={inherits}", text, count=1)
                (out / f).write_text(text, encoding="utf-8")
                continue
            if f.startswith("icon-theme.cache"):
                continue                               # made again below
            if here.is_symlink():                      # Breeze's own links (most point inside the theme)
                os.symlink(os.readlink(here), out / f)
                continue
            if f.endswith(".svg"):
                data = here.read_bytes()
                try:
                    new = recolour(data)
                except Exception:                          # an icon that doesn't read: Breeze's own
                    new = data
                if new != data:
                    (out / f).write_bytes(new)
                    continue
            os.symlink(here, out / f)                  # nothing to change: Breeze's file itself
    (part / ".paragon-from").write_text(stamp, encoding="utf-8")
    if dst.exists():
        shutil.rmtree(dst)
    part.rename(dst)
    run("gtk-update-icon-cache", "-f", "-q", str(dst))
    return True


def icon_themes() -> None:
    recolour = None
    for src, dst, name, inherits in ICON_THEMES:
        if not (ICONS / src / "index.theme").exists():
            continue
        recolour = recolour or _recolour_svg()
        icon_theme(ICONS / src, ICONS / dst, name, inherits, recolour)


def icon_themes_back() -> None:
    for _, dst, _, _ in ICON_THEMES:
        for path in (ICONS / dst, ICONS / (dst + ".part")):
            if path.exists():
                shutil.rmtree(path)


def key_icons() -> None:
    """Every app the menu shows that isn't a family app, on the family key (key_icons.py, in the apps' Python: it reads
    SVG through Qt). After icon_themes: a rebuilt theme gets its keys back."""
    themes = [str(ICONS / dst) for _, dst, _, _ in ICON_THEMES if (ICONS / dst / "index.theme").exists()]
    if not themes or not Path(VENV_PYTHON).exists():
        return
    subprocess.run([VENV_PYTHON, str(SHARE / "key_icons.py"), *themes], check=False,
                   env=dict(os.environ, QT_QPA_PLATFORM="offscreen"))
    for t in themes:
        run("gtk-update-icon-cache", "-f", "-q", t)


def menus() -> None:
    """What an app's install or update needs: KDE's duplicates hidden, every shown app's icon on the key."""
    hide_duplicates()
    autostart_off()
    libreoffice_menu()
    key_icons()


def configure(strict: bool) -> None:
    plasma_style()
    run("fc-cache", "-f")
    run("gtk-update-icon-cache", "-f", "-q", "/usr/share/icons/hicolor")
    run("update-desktop-database", "-q", "/usr/share/applications")
    if shutil.which("grub-mkfont"):
        subprocess.run([sys.executable, str(SHARE / "grub-fonts.py"), str(GRUB_THEME),
                        "/usr/share/fonts/truetype/paragon-inter"], check=True)
    lock = [sys.executable, str(SHARE / "lockscreen.py")] + (["--strict"] if strict else [])
    subprocess.run(lock, check=True)
    os_release()
    spectacle_keys_off()
    krunner_keys()
    libreoffice_look()
    libreoffice_icons()
    libreoffice_menu()
    libreoffice_leftovers()
    hide_duplicates()
    autostart_off()
    icon_themes()
    key_icons()
    skel_faces()
    faces()
    if shutil.which("plymouth-set-default-theme"):
        run("plymouth-set-default-theme", "paragon")
    if installed_system():
        run("update-initramfs", "-u")
        run("update-grub")


def remove() -> None:
    subprocess.run([sys.executable, str(SHARE / "lockscreen.py"), "--restore"], check=False)
    unfaces()
    unskel_faces()
    spectacle_keys_on()
    krunner_keys_back()
    libreoffice_back()
    show_duplicates()
    icon_themes_back()
    if STYLE.exists():
        shutil.rmtree(STYLE)
    for pf2 in GRUB_THEME.glob("*.pf2"):
        pf2.unlink()
    listed = subprocess.run(["dpkg-divert", "--list", str(OS_RELEASE)], capture_output=True, text=True).stdout
    if "paragon" in listed:
        OS_RELEASE.unlink(missing_ok=True)
        subprocess.run(["dpkg-divert", "--package", "paragon", "--rename", "--remove", str(OS_RELEASE)], check=True)
    if shutil.which("plymouth-set-default-theme"):
        run("plymouth-set-default-theme", "--reset")
    if installed_system():
        run("update-initramfs", "-u")
        run("update-grub")


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in ("configure", "remove", "menus", "triggered"):
        print(__doc__)
        return 2
    os.umask(0o022)
    if argv[0] == "triggered":                     # dpkg's trigger names: only menu entries -> the light pass
        names = " ".join(argv[1:]).split()
        if names and all(n.startswith((str(APPS), str(AUTOSTART))) for n in names):
            menus()
        else:
            configure(False)
    elif argv[0] == "menus":
        menus()
    elif argv[0] == "configure":
        configure("--strict" in argv)
    else:
        remove()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
