#!/bin/bash
# Every release: the five packages installed into a clean Debian 13 with apt, as the updater installs them (their
# dependencies from Debian, Plasma included), then what they set up is checked. This is what catches a dependency
# Debian 13 doesn't have or a file another package owns, without building the ISO.
#   docker run --rm -v "$PWD:/work" debian:trixie bash /work/live/install_test.sh
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq /work/debs/*.deb > /tmp/install.log 2>&1 || { tail -n 80 /tmp/install.log; exit 1; }
tail -n 5 /tmp/install.log
fail() { echo "FAILED: $*"; exit 1; }
for pkg in look apps python updates system; do
    dpkg-query -W -f '${db:Status-Status}' "paragon-pr7os-$pkg" | grep -qx installed || fail "paragon-pr7os-$pkg isn't installed"
done
echo "five packages installed"
# the look's postinst ran: the system's name, the lock screen, new accounts' picture
grep -q '^NAME="Paragon PR7-OS"' /usr/lib/os-release || fail "os-release isn't Paragon's"
grep -q ParagonClock /usr/share/plasma/shells/org.kde.plasma.desktop/contents/lockscreen/LockScreenUi.qml \
    || fail "the lock screen wasn't restyled"
[ "$(readlink /etc/skel/.face.icon)" = /usr/share/paragon/face.png ] || fail "new accounts don't get Paragon's picture"
! ls -a /etc/skel | grep -q paragon-orig || fail "Debian's set-aside pictures are in /etc/skel (new accounts copy them)"
[ -d /usr/share/plasma/desktoptheme/paragon ] || fail "no Paragon Plasma style"
echo "look set up"
# the system package's postinst: the firewall marked on, Flathub a source
grep -q '^ENABLED=yes' /etc/ufw/ufw.conf || fail "the firewall isn't marked on"
flatpak remotes --system | grep -q '^flathub' || fail "Flathub isn't a Flatpak source"
echo "firewall and Flathub set up"
# every app imports in the environment the python package brought
for app in /opt/paragon/apps/paragon-pr7-*; do
    pkg=$(basename "$app" | sed 's/paragon-pr7-/pr7/')
    PYTHONPATH="$app" /opt/paragon/venv/bin/python -c "import $pkg" || fail "$pkg doesn't import"
done
echo "every app imports"
# Welcome's DRIVERS, for real in Debian 13 except the card (this container has none: an lspci stand-in reports an RTX
# 4070) and the big installs (apt-get -s: every package name and dependency resolved, nothing downloaded): Debian's
# areas turned on in its own sources file, the real nvidia-detect asked about the card, firmware and driver resolved.
mkdir -p /tmp/fakebin
cat > /tmp/fakebin/lspci <<'PCI'
#!/bin/sh
printf '01:00.0 VGA compatible controller [0300]: NVIDIA Corporation AD104 [GeForce RTX 4070] [10de:2786] (rev a1)\n\tKernel driver in use: nouveau\n'
PCI
chmod +x /tmp/fakebin/lspci
PATH="/tmp/fakebin:$PATH" PR7OS_SIMULATE=1 /usr/libexec/paragon/pr7os-drivers-helper install > /tmp/drivers.log 2>&1 \
    || { tail -n 60 /tmp/drivers.log; fail "the drivers helper stopped"; }
grep -E '^(STEP|DONE|ERROR)' /tmp/drivers.log
grep -q 'non-free-firmware' /etc/apt/sources.list.d/debian.sources || fail "Debian's non-free areas weren't turned on"
tail -n 1 /tmp/drivers.log | grep -qx 'DONE nvidia-driver (simulated)' || fail "nvidia-driver wasn't the driver chosen"
grep -q '^Inst firmware-iwlwifi' /tmp/drivers.log || fail "the Wi-Fi firmware wasn't going to be installed"
grep -q '^Inst nvidia-kernel-dkms' /tmp/drivers.log || fail "the driver's kernel module wasn't going to be built"
echo "drivers helper: firmware and nvidia-driver resolve in Debian 13"
# Welcome's REMOTE DESKTOP: the firewall's 3389 rules are home-only
# A rule for some networks only makes ufw test the kernel's firewall first (initcaps); this unprivileged container may
# not touch it ("Permission denied (you must be root)"), a real PC and the ISO's build can. That one reason is
# accepted here (the setup tries again on the next update, and the ISO's boot test reads the three rules in a real
# PR7-OS); anything else fails.
if [ -f /var/lib/paragon/remote-desktop-allowed ]; then
    echo "remote desktop: firewall rule added"
elif grep 'PR7-OS remote desktop' /tmp/install.log | grep -q 'initcaps'; then
    echo "remote desktop: firewall rule left for a real kernel (this container may not test it)"
else
    grep 'PR7-OS ' /tmp/install.log || true
    fail "the remote desktop firewall rule wasn't added"
fi
# Remote desktop through xrdp: the server, its X server and Plasma's X11 session (xrdp's sessions are X11), and the
# session xrdp starts (Debian's Xsession runs x-session-manager)
for pkg in xrdp xorgxrdp kwin-x11 xserver-xorg-input-libinput; do
    dpkg-query -W -f '${db:Status-Status}' "$pkg" | grep -qx installed || fail "$pkg isn't installed"
done
command -v startplasma-x11 >/dev/null || fail "Plasma's X11 session (startplasma-x11) isn't there"
echo "xrdp's session manager: $(readlink -f /etc/alternatives/x-session-manager)"
echo "remote desktop: xrdp, xorgxrdp, Plasma on X11 installed"
# the login screen on Wayland under KWin, with the X11 fallback check enabled
grep -q '^DisplayServer=wayland' /etc/sddm.conf.d/20-paragon-wayland.conf || fail "the login screen isn't set to Wayland"
command -v kwin_wayland >/dev/null || fail "kwin_wayland (the login screen's compositor) isn't there"
[ -L /etc/systemd/system/graphical.target.wants/pr7os-greeter-check.service ] || fail "pr7os-greeter-check isn't enabled"
echo "login screen: Wayland (KWin), fallback check on"
# game controllers for Steam: Recommends, so installed when Debian offers steam-devices (contrib), skipped if not
if apt-cache policy steam-devices | grep -q 'Candidate: [0-9]'; then
    dpkg-query -W -f '${db:Status-Status}' steam-devices 2>/dev/null | grep -qx installed || fail "steam-devices is offered but wasn't installed"
    echo "controllers: steam-devices installed"
else
    echo "controllers: steam-devices not offered here (contrib off): skipped, as on such a PC"
fi
# LibreOffice, themed: installed, its splash and progress bar set aside for ours, and LibreOffice itself reporting
# the settings paragon.xcd gives (documents in Inter, the family's chart colours); python3-uno for the check only
for pkg in libreoffice-writer libreoffice-calc libreoffice-impress libreoffice-kf6; do
    dpkg-query -W -f '${db:Status-Status}' "$pkg" | grep -qx installed || fail "$pkg isn't installed"
done
dpkg-divert --list /usr/lib/libreoffice/program/intro.png | grep -q paragon || fail "LibreOffice's splash wasn't replaced"
grep -q '^ProgressFrameColor=28,28,32' /etc/libreoffice/sofficerc || fail "LibreOffice's progress bar isn't the family's"
# the Breeze icon sets recoloured (set aside, ours in their place) and a sample of their icons in the family's colours
# (the list to a file first: grep -q stops reading early, and under pipefail dpkg-divert's broken pipe fails the test)
dpkg-divert --list > /tmp/diversions.txt
grep -q 'images_breeze.*paragon' /tmp/diversions.txt \
    || { ls -la /usr/share/libreoffice/share/config /usr/lib/libreoffice/share/config 2>&1 | grep -i breeze; fail "LibreOffice's Breeze icons weren't recoloured"; }
/opt/paragon/venv/bin/python - <<'PY' || fail "a recoloured icon isn't in the family's colours"
import colorsys, glob, io, os, zipfile
from PIL import Image
def family(r, g, b):
    if (max(r, g, b) - min(r, g, b)) / 255 < 0.12:
        return True
    deg = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)[0] * 360
    return deg >= 315 or deg <= 45
bad, seen = [], 0
for z in glob.glob("/usr/share/libreoffice/share/config/images_breeze*.zip") + glob.glob("/usr/lib/libreoffice/share/config/images_breeze*.zip"):
    if os.path.islink(z) or z.endswith("_svg.zip"):
        continue
    with zipfile.ZipFile(z) as f:
        names = [n for n in f.namelist() if n.endswith(".png")][:300]
        for n in names:
            img = Image.open(io.BytesIO(f.read(n))).convert("RGBA")
            seen += 1
            for r, g, b, a in img.getdata():
                if a > 40 and not family(r, g, b):
                    bad.append((z, n, (r, g, b)))
                    break
print(f"{seen} recoloured icons sampled, {len(bad)} with other colours", bad[:5])
raise SystemExit(1 if bad or not seen else 0)
PY
grep -q '^Icon=/usr/share/paragon/libreoffice/icons/writer.png' /usr/share/applications/libreoffice-writer.desktop \
    || fail "Writer's menu icon isn't Paragon's"
grep -qx 'Name=PR7-WD' /usr/share/applications/libreoffice-writer.desktop || fail "Writer isn't called PR7-WD in the menu"
grep -qx 'Name=PR7-OF' /usr/share/applications/libreoffice-startcenter.desktop || fail "the start centre isn't PR7-OF"
apt-get install -y -qq python3-uno desktop-file-utils > /dev/null
for e in writer calc impress startcenter; do        # no new mistakes in our entries (LibreOffice's own may have some)
    ours=$(desktop-file-validate /usr/share/applications/libreoffice-$e.desktop 2>&1 | grep -c "error:" || true)
    theirs=$(desktop-file-validate /usr/share/applications/libreoffice-$e.desktop.paragon-orig 2>&1 | grep -c "error:" || true)
    [ "$ours" -le "$theirs" ] || { desktop-file-validate /usr/share/applications/libreoffice-$e.desktop; fail "$e's menu entry isn't valid"; }
done
python3 /work/tools/lo_check.py || fail "LibreOffice doesn't see PR7-OS's settings"
# the templates keep one file time through packaging (newer ones would make LibreOffice offer style updates)
for f in /usr/share/paragon/libreoffice/default/document.ott "/usr/share/paragon/libreoffice/templates/Paragon/Paragon Letter.ott"; do
    [ "$(stat -c %Y "$f")" = 1793000000 ] || fail "$f lost its fixed time ($(stat -c %Y "$f"))"
done
# Steam's NVIDIA libraries: the service is on at every start (it does nothing here: no NVIDIA driver running)
[ -L /etc/systemd/system/multi-user.target.wants/pr7os-remote-awake.service ] || fail "pr7os-remote-awake isn't enabled"
command -v pactl > /dev/null || fail "pactl (Welcome's SOUND card) isn't installed"
command -v smartctl > /dev/null || fail "smartctl (the drives' health reports) isn't installed"
dpkg -s pipewire-module-xrdp > /dev/null 2>&1 || fail "remote desktop's sound (pipewire-module-xrdp) isn't installed"
/usr/libexec/paragon/pr7os-anywhere-helper state | grep -q '"installed": false' \
    || fail "the REMOTE FROM ANYWHERE helper didn't answer"
command -v kdeconnect-cli > /dev/null || fail "KDE Connect (the PHONE card) isn't installed"
[ -L /etc/systemd/system/timers.target.wants/pr7os-disk-health.timer ] || fail "the daily drive check isn't enabled"
[ -L /etc/systemd/user/timers.target.wants/pr7os-disk-health-notify.timer ] \
    || fail "the drive warnings aren't enabled for every account"
/usr/libexec/paragon/pr7os-disk-health check > /dev/null || fail "pr7os-disk-health check failed"
[ "$(stat -c %a /var/lib/paragon/disk-health.json)" = 644 ] || fail "the drive summary isn't readable by everyone"
echo "drive health: $(/usr/libexec/paragon/pr7os-disk-health show)"
# the icons: Breeze recoloured into Paragon / Paragon-Dark at install
for t in Paragon Paragon-Dark; do
    [ -f /usr/share/icons/$t/index.theme ] || fail "the $t icon theme wasn't made"
    n=$(find /usr/share/icons/$t -name '*.svg' -type f | wc -l)
    [ "$n" -gt 200 ] || fail "only $n icons were recoloured in $t"
    echo "icons: $t has $n recoloured icons, $(find /usr/share/icons/$t -name '*.svg' -type l | wc -l) kept from Breeze"
done
grep -q '^Inherits=breeze' /usr/share/icons/Paragon/index.theme || fail "Paragon doesn't fall back to Breeze"
grep -q 'subject.user' /etc/polkit-1/rules.d/49-paragon-remote-nosleep.rules \
    || fail "the rule that keeps remote accounts from sleeping the PC isn't installed"
[ -L /etc/systemd/system/multi-user.target.wants/pr7os-remote-desktop-firewall.service ] \
    || fail "pr7os-remote-desktop-firewall isn't enabled"
systemctl is-enabled pr7os-flatpak-gl.service 2>/dev/null | grep -qx enabled \
    || [ -L /etc/systemd/system/multi-user.target.wants/pr7os-flatpak-gl.service ] || fail "pr7os-flatpak-gl isn't enabled"
/usr/libexec/paragon/pr7os-flatpak-gl | grep -q "no NVIDIA driver running" || fail "pr7os-flatpak-gl didn't run"
echo "Flatpak NVIDIA service: enabled, runs"
# KDE's duplicates: installing Dolphin and Konsole after the look fires its triggers; both come out hidden (the
# family's PR7-E and PR7-TM do their jobs), the programs themselves still there; Plasma's terminal is PR7-TM
apt-get install -y -qq --no-install-recommends dolphin konsole > /tmp/kde.log 2>&1 || { tail -n 40 /tmp/kde.log; exit 1; }
for e in org.kde.dolphin org.kde.konsole; do
    grep -qx 'NoDisplay=true' /usr/share/applications/$e.desktop || fail "$e is still in the menu"
    [ -f /usr/share/applications/$e.desktop.paragon-orig ] || fail "$e's own entry wasn't set aside"
done
command -v dolphin > /dev/null || fail "hiding Dolphin removed the program"
grep -qx 'TerminalService=pr7-tm.desktop' /etc/xdg/kdeglobals || fail "Plasma's terminal isn't PR7-TM"
grep -qx 'x-scheme-handler/https=firefox-esr.desktop' /etc/xdg/mimeapps.list || fail "links don't open in Firefox"
echo "KDE duplicates: hidden after their install (triggers), PR7-TM is the terminal, Firefox the browser"
# every other shown app's icon on the family key (key_icons.py through the apps' Python)
grep -q '^\[apps/paragon-keys\]' /usr/share/icons/Paragon/index.theme || fail "the family keys' folder isn't in Paragon"
n=$(find /usr/share/icons/Paragon/apps/paragon-keys -name '*.png' | wc -l)
[ "$n" -gt 0 ] || fail "no app icon was put on the family key"
[ -L /etc/systemd/system/multi-user.target.wants/pr7os-app-icons.path ] || fail "Flatpak apps' keys aren't watched"
echo "key icons: $n apps on the family key: $(ls /usr/share/icons/Paragon/apps/paragon-keys | sed 's/.png$//' | tr '\n' ' ')"
# PR7-SS and PR7-SW: every page built offscreen; PR7-SW reads Debian's real catalogue (DEP-11, after apt's update
# fetched it with appstream installed) and the helper installs (simulated) and refuses what would break PR7-OS
apt-get update -qq > /dev/null 2>&1 || true
pr7-ss --selftest /tmp/ss.json || { cat /tmp/ss.json; fail "pr7-ss --selftest failed"; }
python3 -c "import json; d = json.load(open('/tmp/ss.json')); assert d['ok'] and len(d['pages']) == 11, d" \
    || fail "PR7-SS doesn't have its eleven pages"
pr7-sw --selftest /tmp/sw.json || { cat /tmp/sw.json; fail "pr7-sw --selftest failed"; }
python3 -c "import json; d = json.load(open('/tmp/sw.json')); assert d['ok'] and d['debian'] > 300, d" \
    || { cat /tmp/sw.json; fail "PR7-SW didn't read Debian's catalogue"; }
python3 -c "import json; d = json.load(open('/tmp/sw.json')); assert d['flathub'] > 100, d" \
    || { cat /tmp/sw.json; fail "PR7-SW didn't fetch and read Flathub's catalogue"; }
python3 -c "import json; d = json.load(open('/tmp/sw.json')); assert d['ratings'] > 1000, d" \
    || { cat /tmp/sw.json; fail "PR7-SW didn't read the review server's stars (ODRS)"; }
/opt/paragon/venv/bin/python - <<'PY' || fail "PR7-SW couldn't read reviews from ODRS anonymously"
import sys
sys.path.insert(0, "/usr/share/paragon/software")
import sw_core as c
app = c.App(id="org.mozilla.firefox", name="Firefox")
found = c.reviews(app, limit=3)
assert found and all(1 <= r.stars <= 5 and r.summary for r in found), found
table = c.ratings()
avg, n = c.rating_for(app, table)
print("ODRS: Firefox", round(avg, 2), n, "under", [k for k in c.rating_names(app) if k in {x.casefold() for x in table}],
      "first review:", found[0].summary[:40])
assert n > 0, "no stars found for Firefox under any of its names"
PY
echo "PR7-SW: $(python3 -c "import json; d = json.load(open('/tmp/sw.json')); print(d['debian'], 'Debian apps,', d['flathub'], 'from Flathub,', d['family'], 'family apps')")"
PR7OS_SIMULATE=1 /usr/libexec/paragon/pr7os-software-helper install keepassxc > /tmp/swh.log 2>&1 \
    || { tail -20 /tmp/swh.log; fail "the software helper couldn't (simulate) an install"; }
if PR7OS_SIMULATE=1 /usr/libexec/paragon/pr7os-software-helper remove python3 > /tmp/swh.log 2>&1; then
    fail "the software helper would remove python3 (and PR7-OS with it)"
fi
grep -q "paragon-pr7os" /tmp/swh.log || fail "the software helper didn't say why it refused"
[ ! -f /usr/share/applications/org.kde.discover.desktop ] \
    || grep -qx 'NoDisplay=true' /usr/share/applications/org.kde.discover.desktop || fail "Discover is still in the menu"
echo "PR7-SS / PR7-SW: selftests passed, the helper installs and refuses as it should"
# Discover's update notifier isn't started (PR7-OS's daily check tells about Debian's and Flathub's updates too)
n=/etc/xdg/autostart/org.kde.discover.notifier.desktop
[ ! -f $n ] || grep -qx 'Hidden=true' $n || fail "Discover's update notifier still starts at sign-in"
echo "Discover's notifier: $( [ -f $n ] && echo 'switched off' || echo 'not installed')"
