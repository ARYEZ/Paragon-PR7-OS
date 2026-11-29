"""The system package's setup (firewall once, Flathub) and the look's account picture, run for real against a
stand-in root with stand-in ufw / flatpak commands that record what they were asked."""
import importlib.util
import sys
import os
from pathlib import Path

import pytest

STATIC = Path(__file__).resolve().parents[1] / "pr7os/static"


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def system(tmp_path, monkeypatch):
    root = tmp_path / "root"
    (root / "etc/ufw").mkdir(parents=True)
    (root / "etc/ufw/ufw.conf").write_text("# ufw\nENABLED=no\nLOGLEVEL=low\n")
    log = tmp_path / "calls.txt"
    for name in ("ufw", "flatpak", "systemctl"):
        tool = tmp_path / name
        tool.write_text(f'#!/bin/sh\necho "{name} $*" >> "{log}"\n')
        tool.chmod(0o755)
    monkeypatch.setenv("PR7OS_ROOT", str(root))
    monkeypatch.setenv("PR7OS_UFW", str(tmp_path / "ufw"))
    monkeypatch.setenv("PR7OS_FLATPAK", str(tmp_path / "flatpak"))
    monkeypatch.setenv("PR7OS_SYSTEMCTL", str(tmp_path / "systemctl"))
    return load(STATIC / "system/setup_system.py", "setup_system"), root, log


def test_the_firewall_is_set_up_once_and_then_left_to_you(system):
    mod, root, log = system
    (root / "run/systemd/system").mkdir(parents=True)            # a running system: switched on at once
    assert mod.main(["configure"]) == 0
    calls = log.read_text().splitlines()
    assert calls[:2] == ["ufw default deny incoming", "ufw default allow outgoing"]
    assert "ufw allow 22/tcp comment SSH" in calls
    assert "ufw allow 1714:1764/udp comment KDE Connect" not in calls     # the phone: home networks only (below)
    assert "ufw --force enable" in calls
    assert "ENABLED=yes" in (root / "etc/ufw/ufw.conf").read_text() and "LOGLEVEL=low" in (root / "etc/ufw/ufw.conf").read_text()
    assert "flatpak remote-add --system --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo" in calls
    log.write_text("")
    (root / "etc/ufw/ufw.conf").write_text("ENABLED=no\n")        # you switched it off later
    mod.main(["configure"])                                       # the next update
    assert not any(c.startswith("ufw") for c in log.read_text().splitlines())
    assert (root / "etc/ufw/ufw.conf").read_text() == "ENABLED=no\n"


def test_in_the_iso_build_the_firewall_is_marked_on_for_boot(system):
    mod, root, log = system                                       # no /run/systemd/system: the build's chroot
    mod.main(["configure"])
    calls = log.read_text()
    assert "ufw --force enable" not in calls and "ENABLED=yes" in (root / "etc/ufw/ufw.conf").read_text()


def test_a_failing_rule_is_tried_again_next_time(system, tmp_path):
    mod, root, log = system
    (tmp_path / "ufw").write_text(f'#!/bin/sh\necho "ufw $*" >> "{log}"\nexit 1\n')
    assert "failed" in mod.firewall()
    assert not (root / "var/lib/paragon/firewall-configured").exists()
    assert "ENABLED=no" in (root / "etc/ufw/ufw.conf").read_text()


# --------------------------------------------------------------------------- the account picture
@pytest.fixture
def people(tmp_path):
    root = tmp_path / "root"
    (root / "etc").mkdir(parents=True)
    (root / "usr/share/paragon").mkdir(parents=True)
    (root / "usr/share/paragon/face.png").write_bytes(b"PARAGON FACE")
    (root / "usr/share/desktop-base/active-theme").mkdir(parents=True)
    (root / "usr/share/desktop-base/active-theme/swirl.png").write_bytes(b"DEBIAN SWIRL")
    users = {"ari": 1000, "sam": 1001, "kim": 1002}
    (root / "etc/passwd").write_text("root:x:0:0:root:/root:/bin/bash\n" + "".join(
        f"{n}:x:{u}:{u}::/home/{n}:/bin/bash\n" for n, u in users.items()) + "gone:x:1003:1003::/home/gone:/bin/sh\n")
    for n in users:
        (root / "home" / n).mkdir(parents=True)
    acc = root / "var/lib/AccountsService"
    (acc / "icons").mkdir(parents=True)
    (acc / "users").mkdir(parents=True)
    # ari: Debian's swirl; sam: a photo of their own; kim: nothing at all
    (acc / "icons/ari").write_bytes(b"DEBIAN SWIRL")
    (acc / "users/ari").write_text("[User]\nLanguage=en_GB\nIcon=/var/lib/AccountsService/icons/ari\n")
    (acc / "icons/sam").write_bytes(b"SAM'S OWN PHOTO")
    (acc / "users/sam").write_text("[User]\nIcon=/var/lib/AccountsService/icons/sam\n")
    return load(STATIC / "setup_look.py", "setup_look"), root


def test_debians_picture_becomes_paragons_but_yours_stays(people):
    mod, root = people
    given = mod.faces(root)
    acc = root / "var/lib/AccountsService"
    assert sorted(given) == ["ari", "kim"]
    assert (acc / "icons/ari").read_bytes() == b"PARAGON FACE" and (acc / "icons/kim").read_bytes() == b"PARAGON FACE"
    assert (acc / "icons/sam").read_bytes() == b"SAM'S OWN PHOTO"
    assert "Language=en_GB" in (acc / "users/ari").read_text()
    assert (acc / "users/kim").read_text() == "[User]\nIcon=/var/lib/AccountsService/icons/kim\n"
    assert os.readlink(root / "home/ari/.face.icon") == "/usr/share/paragon/face.png"
    assert not (root / "home/sam/.face.icon").exists()
    assert mod.faces(root) == ["ari", "kim"]                      # again on the next update: the same, refreshed


def test_removing_the_look_takes_only_paragons_picture_back(people):
    mod, root = people
    mod.faces(root)
    mod.unfaces(root)
    acc = root / "var/lib/AccountsService"
    assert not (acc / "icons/ari").exists() and "Icon=" not in (acc / "users/ari").read_text()
    assert not (root / "home/ari/.face.icon").is_symlink()
    assert (acc / "icons/sam").read_bytes() == b"SAM'S OWN PHOTO"


def test_new_accounts_get_paragons_picture_from_skel(people):
    """desktop-base's /etc/skel/.face.icon (the swirl, and .face linking to it) is set aside, not overwritten: dpkg
    refuses a package that ships another package's file, which stopped 0.2.1's first ISO build."""
    mod, root = people
    skel = root / "etc/skel"
    skel.mkdir(parents=True)
    (skel / ".face.icon").write_bytes(b"DEBIAN SWIRL COPY")
    (skel / ".face").symlink_to(".face.icon")
    (root / "home/kim/.face.icon").write_bytes(b"DEBIAN SWIRL COPY")   # copied from skel before PR7-OS's look
    (root / "home/sam/.face.icon").write_bytes(b"DEBIAN SWIRL COPY")
    mod.skel_faces(root)
    assert os.readlink(skel / ".face.icon") == "/usr/share/paragon/face.png"
    assert os.readlink(skel / ".face") == "/usr/share/paragon/face.png"
    assert (root / "etc/paragon/skel-orig/.face.icon").read_bytes() == b"DEBIAN SWIRL COPY"
    assert sorted(f.name for f in skel.iterdir()) == [".face", ".face.icon"]   # nothing else for new accounts to copy
    mod.faces(root)
    assert os.readlink(root / "home/kim/.face.icon") == "/usr/share/paragon/face.png"   # the copied swirl replaced
    assert (root / "var/lib/AccountsService/icons/sam").read_bytes() == b"SAM'S OWN PHOTO"   # sam chose a photo:
    assert (root / "home/sam/.face.icon").read_bytes() == b"DEBIAN SWIRL COPY"              # their account untouched
    mod.skel_faces(root)                                          # every update: the same
    mod.unskel_faces(root)
    assert (skel / ".face.icon").read_bytes() == b"DEBIAN SWIRL COPY" and os.readlink(skel / ".face") == ".face.icon"


def test_alt_space_leaves_krunner(tmp_path, monkeypatch):
    """KRunner's kglobalaccel entry is diverted and replaced by a copy without Alt+Space (PR7-LN's key); again on every
    update it's the same; removing the look puts KRunner's own back. dpkg-divert is a stand-in that renames as it does."""
    mod = load(STATIC / "setup_look.py", "setup_look_kr")
    keys = tmp_path / "kglobalaccel"
    keys.mkdir()
    real = tmp_path / "applications_krunner.desktop"
    real.write_text("[Desktop Entry]\nName=KRunner\nX-KDE-Shortcuts=Alt+Space,Alt+F2,Search\nExec=krunner\n")
    (keys / "org.kde.krunner.desktop").symlink_to(real)               # Debian ships it as a link to the menu entry
    db = tmp_path / "diversions"
    tool = tmp_path / "bin/dpkg-divert"
    tool.parent.mkdir()
    tool.write_text(f'''#!/bin/sh
db="{db}"; touch "$db"
case "$1" in
  --list) grep -F "$2" "$db" | sed 's/$/ by paragon/' ;;
  --package) shift 2
    if [ "$1" = --divert ]; then to="$2"; shift 3; path="$2"; mv "$path" "$to"; echo "$path" >> "$db"
    else path="$3"; grep -vF "$path" "$db" > "$db.n"; mv "$db.n" "$db"; mv "$path.paragon-orig" "$path"; fi ;;
esac
''')
    tool.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tool.parent}:{os.environ['PATH']}")
    monkeypatch.setattr(mod, "KRUNNER_KEYS", keys / "org.kde.krunner.desktop")
    monkeypatch.setattr(mod, "KRUNNER_ORIG", keys / "org.kde.krunner.desktop.paragon-orig")
    mod.krunner_keys()
    ours = (keys / "org.kde.krunner.desktop").read_text()
    assert "X-KDE-Shortcuts=Alt+F2,Search\n" in ours and "Exec=krunner" in ours
    assert not (keys / "org.kde.krunner.desktop").is_symlink()
    mod.krunner_keys()                                                  # every update: the same
    assert (keys / "org.kde.krunner.desktop").read_text() == ours
    mod.krunner_keys_back()
    assert (keys / "org.kde.krunner.desktop").is_symlink() and "Alt+Space" in (keys / "org.kde.krunner.desktop").read_text()


def test_remote_desktop_from_home_networks_only_once(system):
    mod, root, log = system
    (root / "var/lib/paragon").mkdir(parents=True)
    (root / "var/lib/paragon/firewall-configured").write_text("yours\n")      # an installed PC: firewall set up long ago
    mod.main(["configure"])
    calls = [c for c in log.read_text().splitlines() if c.startswith("ufw") and "3389" in c]
    assert calls == [f"ufw allow from {net} to any port 3389 proto tcp comment Remote desktop (home)"
                     for net in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")]   # never "allow 3389" from anywhere
    log.write_text("")
    mod.main(["configure"])                                                     # the next update: left to you
    assert not any(c.startswith("ufw") for c in log.read_text().splitlines())


def test_the_flatpak_nvidia_service_is_switched_on(system):
    mod, root, log = system
    mod.main(["configure"])
    calls = log.read_text().splitlines()
    assert ("systemctl enable pr7os-flatpak-gl.service pr7os-remote-desktop-firewall.service pr7os-remote-awake.service "
            "pr7os-greeter-check.service pr7os-disk-health.timer pr7os-app-icons.path") in calls
    assert "systemctl --global enable pr7os-disk-health-notify.timer" in calls      # every account's drive warnings


def test_at_start_up_the_remote_desktop_rules_are_retried_until_in(system, tmp_path):
    mod, root, log = system
    bad = tmp_path / "ufw"
    bad.write_text(f'#!/bin/sh\necho "ufw $*" >> "{log}"\ncase "$*" in *172.16*) echo "ERROR: initcaps" >&2; exit 1;; esac\n')
    assert mod.main(["remote-desktop"]) == 1                         # the second network refused: no marker
    assert not (root / "var/lib/paragon/remote-desktop-allowed").exists()
    bad.write_text(f'#!/bin/sh\necho "ufw $*" >> "{log}"\n')
    assert mod.main(["remote-desktop"]) == 0                         # the next start: all three, then never again
    assert (root / "var/lib/paragon/remote-desktop-allowed").exists()
    assert (root / "var/lib/paragon/phone-link-home").exists()        # the phone's home rules on the same retries


def test_the_phone_from_home_networks_only_once(system):
    """KDE Connect: home networks' rules in first, then PR7-OS's old from-anywhere ones out; once."""
    mod, root, log = system
    (root / "var/lib/paragon").mkdir(parents=True)
    (root / "var/lib/paragon/firewall-configured").write_text("yours\n")
    (root / "var/lib/paragon/remote-desktop-allowed").write_text("yours\n")      # your PC: both done long ago
    mod.main(["configure"])
    calls = [c for c in log.read_text().splitlines() if c.startswith("ufw")]
    home = [f"ufw allow from {net} to any port 1714:1764 proto {p} comment KDE Connect (home)"
            for net in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16") for p in ("tcp", "udp")]
    assert calls == home + ["ufw delete allow 1714:1764/tcp", "ufw delete allow 1714:1764/udp"]
    log.write_text("")
    mod.main(["configure"])
    assert not any(c.startswith("ufw") for c in log.read_text().splitlines())    # then it's yours


def test_awake_while_someone_is_connected(tmp_path, monkeypatch):
    """pr7os-remote-awake: the inhibitor is held while SSH / remote desktop connections exist, released after."""
    from importlib.machinery import SourceFileLoader
    loader = SourceFileLoader("remote_awake", str(STATIC / "system/pr7os-remote-awake"))
    spec = importlib.util.spec_from_loader("remote_awake", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    conns = tmp_path / "conns"
    ss = tmp_path / "ss"
    ss.write_text(f'#!/bin/sh\necho "$*" > {tmp_path}/ss-args\ncat "{conns}"\n')
    ss.chmod(0o755)
    monkeypatch.setenv("PR7OS_SS", str(ss))

    class Holder:
        def __init__(self, args):
            self.args, self.ended = args, False

        def poll(self):
            return 0 if self.ended else None

        def terminate(self):
            self.ended = True
    started = []
    awake = mod.Awake(start=lambda args: started.append(Holder(args)) or started[-1])
    conns.write_text("")
    assert not awake.once() and started == []                        # nobody connected: the PC may sleep
    conns.write_text("0 0 10.0.0.17:22 10.0.0.5:51000\n")
    assert awake.once() and awake.once() and len(started) == 1      # one inhibitor, held while connected
    assert started[0].args[:3] == ["systemd-inhibit", "--what=sleep:idle", "--who=Paragon PR7-OS"]
    assert "sport = :22 or sport = :3389" in (tmp_path / "ss-args").read_text()
    conns.write_text("")
    assert not awake.once() and started[0].ended                     # the last one left: let go


@pytest.fixture
def seat(tmp_path, monkeypatch):
    """A PC set to the Wayland login screen, with stand-ins for pgrep / loginctl / systemctl."""
    root, bin_ = tmp_path / "root", tmp_path / "bin"
    (root / "etc/sddm.conf.d").mkdir(parents=True)
    (root / "etc/sddm.conf.d/20-paragon-wayland.conf").write_text("[General]\nDisplayServer=wayland\n")
    bin_.mkdir()
    log, greeter, session = tmp_path / "log", tmp_path / "greeter", tmp_path / "session"
    log.write_text("")
    tools = {"pgrep": f'[ -f "{greeter}" ] && [ "$2" = sddm-greeter-qt6 ] && echo 1234; exit 0',
             "loginctl": f'case "$1" in show-seat) [ -f "{session}" ] && echo c2;; show-session) cat "{session}";; esac',
             "systemctl": f'echo "systemctl $*" >> "{log}"'}
    for name, body in tools.items():
        f = bin_ / name
        f.write_text("#!/bin/sh\n" + body + "\n")
        f.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("PR7OS_ROOT", str(root))
    monkeypatch.setenv("PR7OS_GREETER_WAIT", "3")
    monkeypatch.setenv("PR7OS_GREETER_STEP", "0.5")
    from importlib.machinery import SourceFileLoader
    loader = SourceFileLoader("greeter_check", str(STATIC / "system/pr7os-greeter-check"))
    spec = importlib.util.spec_from_loader("greeter_check", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod, root, log, greeter, session


def test_wayland_login_screen_up_is_left_alone(seat):
    mod, root, log, greeter, session = seat
    greeter.write_text("")
    assert mod.main() == 0
    assert not (root / mod.FALLBACK).exists() and log.read_text() == ""


def test_a_desktop_already_running_counts(seat):
    mod, root, log, greeter, session = seat
    session.write_text("user\n")
    assert mod.main() == 0 and not (root / mod.FALLBACK).exists()


def test_no_login_screen_goes_back_to_x11_once(seat):
    mod, root, log, greeter, session = seat
    assert mod.main() == 0                                       # nothing came up
    conf = (root / mod.FALLBACK).read_text()
    assert "DisplayServer=x11" in conf and "systemctl restart sddm" in log.read_text()
    log.write_text("")
    assert mod.main() == 0 and log.read_text() == ""             # the marker: never again, no restart loop


DEBIAN_SOFFICERC = """[Bootstrap]
Logo=1
NativeProgress=false
URE_BOOTSTRAP=vnd.sun.star.pathname:/usr/lib/libreoffice/program/fundamentalrc
HideEula=1
ProgressBarColor=255,255,255
ProgressSize=407,6
ProgressPosition=61,317
ProgressFrameColor=20,136,3
ProgressTextColor=255,255,255
ProgressTextBaseline=287
"""


def test_libreoffice_splash_in_the_family_look(tmp_path, monkeypatch):
    """LibreOffice's splash pictures and sofficerc set aside, ours in their place (the progress bar's green frame
    gone, the rest of sofficerc kept); the same again on its updates; removing the look puts LibreOffice's back."""
    from test_assets import family
    mod = load(STATIC / "setup_look.py", "setup_look_lo")
    program, art, etc = tmp_path / "program", tmp_path / "art", tmp_path / "etc"
    for d in (program, art, etc):
        d.mkdir()
    for name in ("intro.png", "intro-highres.png"):
        (program / name).write_bytes(b"libreoffice " + name.encode())
        (art / name).write_bytes(b"paragon " + name.encode())
    (etc / "sofficerc").write_text(DEBIAN_SOFFICERC)
    db = tmp_path / "diversions"
    tool = tmp_path / "bin/dpkg-divert"
    tool.parent.mkdir()
    tool.write_text(f'''#!/bin/sh
db="{db}"; touch "$db"
case "$1" in
  --list) grep -xF "$2" "$db" | sed 's/$/ by paragon/' ;;
  --package) shift 2
    if [ "$1" = --divert ]; then to="$2"; shift 3; path="$2"; mv "$path" "$to"; echo "$path" >> "$db"
    else path="$3"; grep -vxF "$path" "$db" > "$db.n"; mv "$db.n" "$db"; mv "$path.paragon-orig" "$path"; fi ;;
esac
''')
    tool.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tool.parent}:{os.environ['PATH']}")
    monkeypatch.setattr(mod, "LO_PROGRAM", program)
    monkeypatch.setattr(mod, "LO_ART", art)
    monkeypatch.setattr(mod, "LO_RC", etc / "sofficerc")
    mod.libreoffice_look()
    assert (program / "intro.png").read_bytes() == b"paragon intro.png"
    assert (program / "intro.png.paragon-orig").read_bytes() == b"libreoffice intro.png"
    rc = (etc / "sofficerc").read_text()
    assert "URE_BOOTSTRAP=vnd.sun.star.pathname:/usr/lib/libreoffice/program/fundamentalrc" in rc and "HideEula=1" in rc
    assert "20,136,3" not in rc and "ProgressBarColor=242,120,30" in rc
    for line in rc.splitlines():                                     # every colour the family's
        if line.startswith("Progress") and "Color" in line:
            assert family(*(int(x) for x in line.split("=")[1].split(","))), line
    mod.libreoffice_look()                                          # every update: the same
    assert (etc / "sofficerc").read_text() == rc
    mod.libreoffice_back()
    assert (program / "intro.png").read_bytes() == b"libreoffice intro.png"
    assert (etc / "sofficerc").read_text() == DEBIAN_SOFFICERC


def test_sofficerc_without_progress_lines_gets_them():
    mod = load(STATIC / "setup_look.py", "setup_look_lo2")
    rc = mod.sofficerc("[Bootstrap]\nURE_BOOTSTRAP=x\n")
    assert rc.startswith("[Bootstrap]\nLogo=1\n") and "ProgressFrameColor=28,28,32" in rc and "URE_BOOTSTRAP=x" in rc


def lo_zip(path, colour=(61, 174, 233)):
    """A small icon set: a PNG in Breeze's blue with a grey pixel, an SVG in blue, a text file."""
    import io
    import zipfile
    from PIL import Image
    img = Image.new("RGBA", (4, 4), colour + (255,))
    img.putpixel((0, 0), (120, 120, 124, 255))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("cmd/sc_open.png", buf.getvalue())
        z.writestr("cmd/sc_save.svg", '<svg><path fill="#3daee9" stroke="#232629"/></svg>')
        z.writestr("links.txt", "a b")


def test_lo_icons_recolours_into_the_family():
    import io
    import tempfile
    import zipfile
    from PIL import Image
    from test_assets import family
    lo = load(STATIC / "lo_icons.py", "lo_icons")
    d = Path(tempfile.mkdtemp())
    lo_zip(d / "in.zip")
    assert lo.convert(str(d / "in.zip"), str(d / "out.zip")) == 2
    with zipfile.ZipFile(d / "out.zip") as z:
        img = Image.open(io.BytesIO(z.read("cmd/sc_open.png"))).convert("RGBA")
        assert img.getpixel((0, 0))[:3] == (120, 120, 124)               # greys stay
        for r, g, b, a in img.getdata():
            assert family(r, g, b), (r, g, b)
        svg = z.read("cmd/sc_save.svg").decode()
        assert "#3daee9" not in svg and "#232629" in svg
        assert z.read("links.txt") == b"a b"


def test_libreoffice_icons_and_menu(tmp_path, monkeypatch):
    """The Breeze icon sets set aside and recoloured (only again when LibreOffice's own is newer), the menu entries
    pointed at Paragon's icons; removing the look puts LibreOffice's back."""
    import sys as _sys
    mod = load(STATIC / "setup_look.py", "setup_look_lo3")
    config, apps, art = tmp_path / "config", tmp_path / "apps", tmp_path / "art"
    for d in (config, apps, art):
        d.mkdir()
    lo_zip(config / "images_breeze.zip")
    (config / "images_breeze_dark.zip").symlink_to(config / "images_breeze.zip")   # a link: left alone
    (apps / "libreoffice-writer.desktop").write_text(
        "[Desktop Entry]\nName=LibreOffice Writer\nName[de]=LibreOffice Writer\nGenericName=Word Processor\n"
        "Comment=Create and edit text\nIcon=libreoffice-writer\nExec=libreoffice --writer %U\n"
        "Actions=NewDocument;\n\n[Desktop Action NewDocument]\nName=New Document\nExec=libreoffice --writer\n")
    db = tmp_path / "diversions"
    tool = tmp_path / "bin/dpkg-divert"
    tool.parent.mkdir()
    tool.write_text(f'''#!/bin/sh
db="{db}"; touch "$db"
case "$1" in
  --list) grep -xF "$2" "$db" | sed 's/$/ by paragon/' ;;
  --package) shift 2
    if [ "$1" = --divert ]; then to="$2"; shift 3; path="$2"; mv "$path" "$to"; echo "$path" >> "$db"
    else path="$3"; grep -vxF "$path" "$db" > "$db.n"; mv "$db.n" "$db"; mv "$path.paragon-orig" "$path"; fi ;;
esac
''')
    tool.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tool.parent}:{os.environ['PATH']}")
    monkeypatch.setattr(mod, "LO_CONFIG", [config])
    monkeypatch.setattr(mod, "LO_APPS", apps)
    monkeypatch.setattr(mod, "LO_ART", art)
    monkeypatch.setattr(mod, "SHARE", STATIC)
    monkeypatch.setattr(mod, "VENV_PYTHON", _sys.executable)
    mod.libreoffice_icons()
    mod.libreoffice_menu()
    ours = config / "images_breeze.zip"
    assert (config / "images_breeze.zip.paragon-orig").exists() and ours.exists()
    assert ours.read_bytes() != (config / "images_breeze.zip.paragon-orig").read_bytes()
    assert (config / "images_breeze_dark.zip").is_symlink()
    stamp = ours.stat().st_mtime
    mod.libreoffice_icons()                                             # nothing new from LibreOffice: not redone
    assert ours.stat().st_mtime == stamp
    entry = (apps / "libreoffice-writer.desktop").read_text()
    assert f"Icon={art}/icons/writer.png" in entry and "Exec=libreoffice --writer %U" in entry
    main, action = entry.split("[Desktop Action NewDocument]")
    assert "Name=PR7-WD\n" in main and "GenericName=Paragon Office documents" in main
    assert "LibreOffice" not in main and "Name[de]" not in main and main.count("Icon=") == 1
    assert "Name=New Document" in action                               # its actions keep their own names
    gallery = tmp_path / "gallery"                                      # 0.13.8's textures, removed again
    gallery.mkdir()
    for name in ("paragon-obsidian.png", "paragon-aurora.png", "marble.jpg"):
        (gallery / name).write_bytes(b"x")
    monkeypatch.setattr(mod, "LO_GALLERY", gallery)
    mod.libreoffice_leftovers()
    assert [f.name for f in gallery.iterdir()] == ["marble.jpg"]        # LibreOffice's own pictures stay
    mod.libreoffice_back()
    assert "Icon=libreoffice-writer" in (apps / "libreoffice-writer.desktop").read_text()
    assert not (config / "images_breeze.zip.paragon-orig").exists()


def test_remote_accounts_never_suspend_the_pc(tmp_path):
    """The polkit rule: a <user>-remote account is refused every login1 sleep action (so Plasma never tries and nobody
    is asked for a password); other accounts and other actions are left to logind (no answer)."""
    import shutil
    import subprocess
    node = shutil.which("node") or shutil.which("nodejs")
    if not node:
        pytest.skip("no node to run the polkit rule")
    rule = (STATIC / "system/49-paragon-remote-nosleep.rules").read_text()
    script = tmp_path / "run.js"
    script.write_text("""
const rules = [];
const polkit = {Result: {NO: "no", YES: "yes"}, addRule: f => rules.push(f)};
""" + rule + """
const cases = [
  ["org.freedesktop.login1.suspend-multiple-sessions", "aryez-remote"],
  ["org.freedesktop.login1.suspend", "aryez-remote"],
  ["org.freedesktop.login1.hibernate", "aryez-remote"],
  ["org.freedesktop.login1.hybrid-sleep", "aryez-remote"],
  ["org.freedesktop.login1.suspend", "aryez"],
  ["org.freedesktop.login1.suspend-multiple-sessions", "aryez"],
  ["org.freedesktop.login1.power-off", "aryez-remote"],
  ["org.freedesktop.login1.suspend", "remoteuser"],
];
for (const [id, user] of cases) {
  const r = rules.map(f => f({id: id}, {user: user})).find(x => x !== undefined);
  console.log(id + " " + user + " " + (r === undefined ? "-" : r));
}
""")
    out = subprocess.run([node, str(script)], capture_output=True, text=True, check=True).stdout.split("\n")
    got = dict((" ".join(line.split()[:2]), line.split()[2]) for line in out if line)
    assert got["org.freedesktop.login1.suspend-multiple-sessions aryez-remote"] == "no"
    assert got["org.freedesktop.login1.suspend aryez-remote"] == "no"
    assert got["org.freedesktop.login1.hibernate aryez-remote"] == "no"
    assert got["org.freedesktop.login1.hybrid-sleep aryez-remote"] == "no"
    assert got["org.freedesktop.login1.suspend aryez"] == "-"                     # the owner sleeps the PC as before
    assert got["org.freedesktop.login1.suspend-multiple-sessions aryez"] == "-"
    assert got["org.freedesktop.login1.power-off aryez-remote"] == "-"            # only sleep is refused
    assert got["org.freedesktop.login1.suspend remoteuser"] == "-"                # "-remote" at the end only


def load_disk_health():
    import importlib.machinery
    loader = importlib.machinery.SourceFileLoader("pr7os_disk_health", str(STATIC / "system/pr7os-disk-health"))
    spec = importlib.util.spec_from_loader("pr7os_disk_health", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


DRIVES = {
    "/dev/nvme0": {"model_name": "Samsung 980", "smart_status": {"passed": True}, "temperature": {"current": 38},
                   "nvme_smart_health_information_log": {"critical_warning": 0, "percentage_used": 4, "media_errors": 0}},
    "/dev/nvme1": {"model_name": "Old NVMe", "smart_status": {"passed": True},
                   "nvme_smart_health_information_log": {"critical_warning": 0, "percentage_used": 93, "media_errors": 0}},
    "/dev/sda": {"model_name": "WD Blue", "smart_status": {"passed": True}, "ata_smart_attributes": {"table": [
        {"id": 5, "raw": {"value": 8}}, {"id": 9, "raw": {"value": 20000}}, {"id": 197, "raw": {"value": 0}}]}},
    "/dev/sdb": {"model_name": "USB stick"},                           # no health report: left out
}


def stand_in_smartctl(tmp_path, drives):
    import json as _json
    data = tmp_path / "drives.json"
    data.write_text(_json.dumps(drives))
    tool = tmp_path / "smartctl"
    tool.write_text(f"""#!{sys.executable}
import json, sys
drives = json.load(open({str(data)!r}))
args = sys.argv[1:]
if "--scan" in args:
    print(json.dumps({{"devices": [{{"name": n, "type": "nvme" if "nvme" in n else "sat"}} for n in drives]}}))
else:
    print(json.dumps(drives[args[args.index("-a") + 1]]))
""")
    tool.chmod(0o755)
    return tool


def test_disk_health_reads_every_drive(tmp_path, monkeypatch):
    mod = load_disk_health()
    assert mod.judge({"smart_status": {"passed": False}})[0] == "failing"
    assert mod.judge({"nvme_smart_health_information_log": {"critical_warning": 4}})[0] == "failing"
    assert mod.judge({"nvme_smart_health_information_log": {"media_errors": 2, "percentage_used": 10}}) == (
        "worn", ["2 media errors"])
    assert mod.judge({}) == ("unknown", [])
    monkeypatch.setattr(mod, "SMARTCTL", str(stand_in_smartctl(tmp_path, DRIVES)))
    monkeypatch.setattr(mod, "STATE", str(tmp_path / "state/disk-health.json"))
    assert mod.check() == 0
    summary = mod.load()
    got = {d["model"]: (d["state"], d["why"]) for d in summary["drives"]}
    assert got == {"Samsung 980": ("ok", []), "Old NVMe": ("worn", ["93% of its rated life used"]),
                   "WD Blue": ("worn", ["8 bad sectors moved aside"])}
    assert oct((tmp_path / "state/disk-health.json").stat().st_mode & 0o777) == "0o644"   # Welcome reads it as you
    assert "Old NVMe: WEARING OUT (93% of its rated life used)" in mod.view(summary)


def test_disk_health_tells_each_problem_once(tmp_path, monkeypatch):
    mod = load_disk_health()
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    log = tmp_path / "notified"
    note = tmp_path / "notify-send"
    note.write_text(f'#!/bin/sh\necho "$@" >> "{log}"\n')
    note.chmod(0o755)
    monkeypatch.setenv("PR7OS_NOTIFY", str(note))
    monkeypatch.setattr(mod, "SMARTCTL", str(stand_in_smartctl(tmp_path, DRIVES)))
    monkeypatch.setattr(mod, "STATE", str(tmp_path / "disk-health.json"))
    mod.check()
    mod.notify()
    first = log.read_text()
    assert "The drive Old NVMe is wearing out" in first and "The drive WD Blue is wearing out" in first
    assert "Samsung" not in first
    mod.notify()
    assert log.read_text() == first                                   # nothing new: nothing said
    worse = dict(DRIVES, **{"/dev/sda": {"model_name": "WD Blue", "smart_status": {"passed": False}}})
    monkeypatch.setattr(mod, "SMARTCTL", str(stand_in_smartctl(tmp_path, worse)))
    mod.check()
    mod.notify()
    assert log.read_text().count("The drive WD Blue is failing") == 1   # worse: told again


def test_the_paragon_icon_theme(tmp_path, monkeypatch):
    """Breeze -> Paragon: coloured icons recoloured into the family's hues, everything else (and Breeze's own links)
    pointing back at Breeze; built once, again only when Breeze changes."""
    import colorsys
    import re
    import shutil
    mod = load(STATIC / "setup_look.py", "setup_look_icons")
    monkeypatch.setattr(mod, "SHARE", STATIC)                         # lo_icons.py from the source tree
    monkeypatch.setattr(mod, "run", lambda *a, **k: 0)                 # no gtk-update-icon-cache here
    data = Path(__file__).resolve().parent / "data/breeze"
    src = tmp_path / "icons/breeze"
    (src / "apps/48").mkdir(parents=True)
    (src / "actions/16").mkdir(parents=True)
    shutil.copy(data / "konqueror.svg", src / "apps/48/konqueror.svg")
    shutil.copy(data / "plasmadiscover.svg", src / "apps/48/plasmadiscover.svg")
    shutil.copy(data / "edit-copy.svg", src / "actions/16/edit-copy.svg")
    (src / "apps/48/web-browser.svg").symlink_to("konqueror.svg")    # Breeze links icons to each other
    (src / "index.theme").write_text("[Icon Theme]\nName=Breeze\nName[de]=Breeze\nComment=KDE's icons\n"
                                     "Inherits=hicolor\nDirectories=apps/48,actions/16\n")
    (src / "icon-theme.cache").write_text("old cache")
    dst = tmp_path / "icons/Paragon"
    recolour = mod._recolour_svg()
    assert mod.icon_theme(src, dst, "Paragon", "breeze,hicolor", recolour) is True
    for name in ("konqueror.svg", "plasmadiscover.svg"):
        out = dst / "apps/48" / name
        assert not out.is_symlink() and out.read_bytes() != (src / "apps/48" / name).read_bytes()
        for c in re.findall(r"#([0-9a-fA-F]{6})\b", out.read_text()):
            r, g, b = (int(c[i:i + 2], 16) / 255 for i in (0, 2, 4))
            h, l, s = colorsys.rgb_to_hls(r, g, b)
            assert max(r, g, b) - min(r, g, b) < 0.12 or h * 360 >= 315 or h * 360 <= 45, (name, c)
    copy = dst / "actions/16/edit-copy.svg"
    assert copy.is_symlink() and os.readlink(copy) == str(src / "actions/16/edit-copy.svg")   # grey: Breeze's own
    assert os.readlink(dst / "apps/48/web-browser.svg") == "konqueror.svg"                 # -> the Paragon one
    index = (dst / "index.theme").read_text()
    assert "Name=Paragon\n" in index and "Name[de]" not in index and "Inherits=breeze,hicolor" in index
    assert "Directories=apps/48,actions/16" in index and not (dst / "icon-theme.cache").exists()
    assert mod.icon_theme(src, dst, "Paragon", "breeze,hicolor", recolour) is False           # Breeze unchanged
    os.utime(src / "index.theme", (1, 1))                                                   # Breeze updated
    assert mod.icon_theme(src, dst, "Paragon", "breeze,hicolor", recolour) is True
    monkeypatch.setattr(mod, "ICONS", tmp_path / "icons")
    mod.icon_themes_back()
    assert not dst.exists()


def test_kde_duplicates_hidden_from_menu_and_search(tmp_path, monkeypatch):
    """Dolphin, Kate, Konsole, Konqueror ... are set aside and a hidden copy takes their place: NoDisplay=true in the
    main group (Kickoff and KRunner skip it), everything else (Exec, MimeType, actions) as KDE wrote it, so programs
    that call them still work. An update of Dolphin lands on the set-aside copy; removing the look shows them again."""
    mod = load(STATIC / "setup_look.py", "setup_look_hide")
    apps = tmp_path / "apps"
    apps.mkdir()
    dolphin = ("[Desktop Entry]\nType=Application\nName=Dolphin\nExec=dolphin %u\nMimeType=inode/directory;\n"
               "NoDisplay=false\nActions=new-window;\n\n[Desktop Action new-window]\nName=New Window\nExec=dolphin\n")
    (apps / "org.kde.dolphin.desktop").write_text(dolphin)
    (apps / "org.kde.konsole.desktop").write_text("[Desktop Entry]\nName=Konsole\nExec=konsole\n")
    (apps / "systemsettings.desktop").write_text("[Desktop Entry]\nName=System Settings\nExec=systemsettings\n")
    (apps / "org.kde.kinfocenter.desktop").write_text("[Desktop Entry]\nName=Info Center\nExec=kinfocenter\n")
    db = tmp_path / "diversions"
    tool = tmp_path / "bin/dpkg-divert"
    tool.parent.mkdir()
    tool.write_text(f'''#!/bin/sh
db="{db}"; touch "$db"
case "$1" in
  --list) grep -xF "$2" "$db" | sed 's/$/ by paragon/' ;;
  --package) shift 2
    if [ "$1" = --divert ]; then to="$2"; shift 3; path="$2"; mv "$path" "$to"; echo "$path" >> "$db"
    else path="$3"; grep -vxF "$path" "$db" > "$db.n"; mv "$db.n" "$db"; mv "$path.paragon-orig" "$path"; fi ;;
esac
''')
    tool.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tool.parent}:{os.environ['PATH']}")
    monkeypatch.setattr(mod, "APPS", apps)
    mod.hide_duplicates()
    entry = (apps / "org.kde.dolphin.desktop").read_text()
    main, action = entry.split("[Desktop Action new-window]")
    assert "NoDisplay=true\n" in main and "NoDisplay=false" not in main and "X-Paragon-Instead=PR7-E" in main
    assert "Exec=dolphin %u" in main and "MimeType=inode/directory;" in main and "Name=New Window" in action
    assert (apps / "org.kde.dolphin.desktop.paragon-orig").read_text() == dolphin
    assert "NoDisplay=true" in (apps / "org.kde.konsole.desktop").read_text()
    assert "NoDisplay" not in (apps / "org.kde.kinfocenter.desktop").read_text()  # not a duplicate: shown
    assert "X-Paragon-Instead=PR7-SS" in (apps / "systemsettings.desktop").read_text()   # PR7-SS does its job
    assert not (apps / "org.kde.kate.desktop").exists()                          # not installed: nothing made up
    (apps / "org.kde.dolphin.desktop.paragon-orig").write_text(dolphin.replace("Exec=dolphin %u", "Exec=dolphin2 %u"))
    mod.hide_duplicates()                                                        # Dolphin updated: hidden again
    assert "Exec=dolphin2 %u" in (apps / "org.kde.dolphin.desktop").read_text()
    mod.show_duplicates()
    assert (apps / "org.kde.dolphin.desktop").read_text().startswith("[Desktop Entry]\nType=Application\nName=Dolphin")
    assert "NoDisplay=true" not in (apps / "org.kde.konsole.desktop").read_text()


def test_the_look_rehides_after_kde_updates():
    from pr7os import packages
    triggers = packages.SCRIPTS["paragon-pr7os-look"]["triggers"]
    assert "interest-noawait /usr/share/applications\n" in triggers
    postinst = packages.SCRIPTS["paragon-pr7os-look"]["postinst"]
    assert "triggered) python3 /usr/share/paragon/setup_look.py triggered $2" in postinst


def test_discovers_update_notifier_isnt_started(tmp_path, monkeypatch):
    """Discover's notifier (autostart) is set aside and a Hidden=true copy stands in: PR7-OS's daily check tells about
    every update and opens PR7-SW. Removing the look starts it again."""
    mod = load(STATIC / "setup_look.py", "setup_look_notifier")
    auto = tmp_path / "autostart"
    auto.mkdir()
    entry = "[Desktop Entry]\nType=Application\nName=Discover\nExec=/usr/lib/x86_64-linux-gnu/libexec/DiscoverNotifier\n"
    (auto / "org.kde.discover.notifier.desktop").write_text(entry)
    db = tmp_path / "diversions"
    tool = tmp_path / "bin/dpkg-divert"
    tool.parent.mkdir()
    tool.write_text(f'''#!/bin/sh
db="{db}"; touch "$db"
case "$1" in
  --list) grep -xF "$2" "$db" | sed 's/$/ by paragon/' ;;
  --package) shift 2
    if [ "$1" = --divert ]; then to="$2"; shift 3; path="$2"; mv "$path" "$to"; echo "$path" >> "$db"
    else path="$3"; grep -vxF "$path" "$db" > "$db.n"; mv "$db.n" "$db"; mv "$path.paragon-orig" "$path"; fi ;;
esac
''')
    tool.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tool.parent}:{os.environ['PATH']}")
    monkeypatch.setattr(mod, "AUTOSTART", auto)
    mod.autostart_off()
    now = (auto / "org.kde.discover.notifier.desktop").read_text()
    assert "Hidden=true\n" in now and "Exec=/usr/lib/x86_64-linux-gnu/libexec/DiscoverNotifier" in now
    mod.show_duplicates()
    assert (auto / "org.kde.discover.notifier.desktop").read_text() == entry
