#!/usr/bin/env python3
"""What the paragon-pr7os-system package does once its dependencies are in place (its postinst).

    python3 setup_system.py configure

- The firewall (ufw), once: incoming connections blocked except SSH (port 22, used only if you install an SSH server);
  ufw's own rules already let mDNS (avahi: name.local, network printers) through.
  Switched on at once on a running system; in the ISO's build it's marked on and starts at boot. Done only the
  first time (a marker in /var/lib/paragon): if you change or switch off the firewall later, updates leave it alone.
- Remote desktop (KRdp, Plasma's RDP server: Windows' Remote Desktop Connection), once, on its own marker so installed
  systems get it too: port 3389 from home networks only (10/8, 172.16/12, 192.168/16), never from the internet, which
  RDP is a favourite target on. Nothing listens there until you set it up (Welcome's REMOTE DESKTOP).
- Your phone (KDE Connect, 1714-1764 tcp + udp), once, on its own marker: from home networks only, as remote desktop.
  Before 0.14.2 the first firewall setup let them in from anywhere; those two rules of PR7-OS's are taken out once the
  home ones are in. Pairing still needs both sides to agree; this keeps strangers on other networks from even asking.
- pr7os-flatpak-gl.service enabled: at every start, Flatpak's NVIDIA libraries for the running driver (Steam's games).
- Flathub as a Flatpak source (so Discover offers its apps, Steam included), every time: `--if-not-exists` makes
  that a no-op once it's there; without a network it's tried again on the next update.
Standard library only (Debian's python3). PR7OS_ROOT, PR7OS_UFW and PR7OS_FLATPAK point the tests elsewhere.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

FLATHUB = "https://dl.flathub.org/repo/flathub.flatpakrepo"
RULES = [
    ["default", "deny", "incoming"],
    ["default", "allow", "outgoing"],
    ["allow", "22/tcp", "comment", "SSH"],
]
PHONE_PORTS = "1714:1764"                  # KDE Connect


def root() -> Path:
    return Path(os.environ.get("PR7OS_ROOT", "/"))


def tool(env: str, name: str) -> str | None:
    return os.environ.get(env) or shutil.which(name)


def running_system() -> bool:
    """Booted with systemd (an installed or live system), not the ISO's build chroot."""
    return (root() / "run/systemd/system").is_dir()


def firewall() -> str:
    marker = root() / "var/lib/paragon/firewall-configured"
    if marker.exists():
        return "left as you set it"
    ufw = tool("PR7OS_UFW", "ufw")
    if not ufw:
        return "ufw isn't installed"
    for rule in RULES:
        if subprocess.run([ufw, *rule], stdout=subprocess.DEVNULL).returncode:
            return f"ufw {' '.join(rule)} failed; tried again on the next update"
    conf = root() / "etc/ufw/ufw.conf"
    if conf.exists():
        text = conf.read_text(encoding="utf-8")
        text = re.sub(r"^ENABLED=.*$", "ENABLED=yes", text, flags=re.M) if "ENABLED=" in text else text + "ENABLED=yes\n"
        conf.write_text(text, encoding="utf-8")
    if running_system():
        subprocess.run([ufw, "--force", "enable"], stdout=subprocess.DEVNULL)
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text("PR7-OS set up the firewall once; it's yours to change now.\n", encoding="utf-8")
    return "on"


HOME_NETWORKS = ["10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"]


def remote_desktop() -> str:
    marker = root() / "var/lib/paragon/remote-desktop-allowed"
    if marker.exists():
        return "left as you set it"
    ufw = tool("PR7OS_UFW", "ufw")
    if not ufw:
        return "ufw isn't installed"
    for net in HOME_NETWORKS:
        rule = ["allow", "from", net, "to", "any", "port", "3389", "proto", "tcp", "comment", "Remote desktop (home)"]
        done = subprocess.run([ufw, *rule], capture_output=True, text=True)
        if done.returncode:
            why = (done.stderr or done.stdout).strip()[-200:]
            return f"ufw {' '.join(rule)} failed ({why}); tried again on the next update"
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text("PR7-OS allowed remote desktop from home networks once; it's yours to change now.\n",
                      encoding="utf-8")
    return "allowed from home networks"


def phone_link() -> str:
    marker = root() / "var/lib/paragon/phone-link-home"
    if marker.exists():
        return "left as you set it"
    ufw = tool("PR7OS_UFW", "ufw")
    if not ufw:
        return "ufw isn't installed"
    for net in HOME_NETWORKS:                       # the home rules first: no moment with neither
        for proto in ("tcp", "udp"):
            rule = ["allow", "from", net, "to", "any", "port", PHONE_PORTS, "proto", proto, "comment",
                    "KDE Connect (home)"]
            done = subprocess.run([ufw, *rule], capture_output=True, text=True)
            if done.returncode:
                why = (done.stderr or done.stdout).strip()[-200:]
                return f"ufw {' '.join(rule)} failed ({why}); tried again on the next update"
    for proto in ("tcp", "udp"):                    # PR7-OS's old from-anywhere rules (not there on new installs)
        subprocess.run([ufw, "delete", "allow", f"{PHONE_PORTS}/{proto}"], capture_output=True)
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text("PR7-OS allowed KDE Connect from home networks once; it's yours to change now.\n",
                      encoding="utf-8")
    return "allowed from home networks"


def flathub() -> str:
    flatpak = tool("PR7OS_FLATPAK", "flatpak")
    if not flatpak:
        return "flatpak isn't installed"
    done = subprocess.run([flatpak, "remote-add", "--system", "--if-not-exists", "flathub", FLATHUB],
                          stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    return "added" if done.returncode == 0 else f"not added yet ({done.stderr.strip()[:200]})"


SERVICES = ["pr7os-flatpak-gl.service", "pr7os-remote-desktop-firewall.service", "pr7os-remote-awake.service",
            "pr7os-greeter-check.service", "pr7os-disk-health.timer", "pr7os-app-icons.path"]
USER_TIMERS = ["pr7os-disk-health-notify.timer"]     # for every account (systemctl --global)


def services() -> str:
    """At every start: Flatpak's NVIDIA libraries (nothing without the driver), and the remote desktop rules until
    they're in (a build chroot or a container may not change the kernel's firewall; the running PC can)."""
    systemctl = tool("PR7OS_SYSTEMCTL", "systemctl")
    if not systemctl:
        return "systemctl isn't there"
    done = subprocess.run([systemctl, "enable", *SERVICES], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    users = subprocess.run([systemctl, "--global", "enable", *USER_TIMERS], stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL)
    ok = done.returncode == 0 and users.returncode == 0
    return "on at every start" if ok else "not switched on (tried again on the next update)"


def main(argv: list[str]) -> int:
    if argv == ["remote-desktop"]:                # pr7os-remote-desktop-firewall.service, at start-up
        fine = ("allowed from home networks", "left as you set it")
        said, phone = remote_desktop(), phone_link()
        print(f"PR7-OS remote desktop: {said}")
        print(f"PR7-OS phone link: {phone}")
        return 0 if said in fine and phone in fine else 1
    if not argv or argv[0] != "configure":
        print(__doc__)
        return 2
    print(f"PR7-OS firewall: {firewall()}")
    print(f"PR7-OS remote desktop: {remote_desktop()}")
    print(f"PR7-OS phone link: {phone_link()}")
    print(f"PR7-OS Flathub: {flathub()}")
    print(f"PR7-OS start-up services: {services()}")
    return 0                                    # never fail the package: each step is retried on the next update


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
