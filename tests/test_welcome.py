"""Paragon Welcome (static/welcome): the finish, the commands its keys start (recorded, not run), SSH through a
stand-in helper, "Show at sign-in"; and the real SSH helper with stand-in apt-get / systemctl."""
import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import pytest

WELCOME = Path(__file__).resolve().parents[1] / "pr7os/static/welcome"


@pytest.fixture
def welcome(tmp_path, monkeypatch, qapp):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.delenv("PARAGON_FAMILY_FILE", raising=False)
    monkeypatch.setenv("PR7BK_DATA", str(tmp_path / "bk"))                # never the real backups' state
    monkeypatch.setenv("PR7OS_DISK_HEALTH", str(tmp_path / "disk-health.json"))
    monkeypatch.setenv("PR7OS_ROOT", str(tmp_path / "root"))           # firewall / update stamps / kernels: stand-ins
    state = tmp_path / "ssh-state"
    state.write_text("off")
    helper = tmp_path / "ssh-helper"
    helper.write_text(f'#!/bin/sh\nif [ "$1" = state ]; then cat "{state}"; exit 0; fi\n'
                      f'echo "STEP Starting it"\necho "$1" > "{state}"\necho "DONE $1"\n')
    helper.chmod(0o755)
    monkeypatch.setenv("PR7OS_SSH_HELPER", str(helper))
    rstate = tmp_path / "remote-state"
    rstate.write_text("off")
    rhelper = tmp_path / "remote-helper"
    rhelper.write_text(f'#!/bin/sh\nif [ "$1" = state ]; then cat "{rstate}"; exit 0; fi\n'
                       f'echo "STEP Starting it"\necho "$1" > "{rstate}"\necho "DONE $1"\n')
    rhelper.chmod(0o755)
    monkeypatch.setenv("PR7OS_REMOTE_HELPER", str(rhelper))
    spec = importlib.util.spec_from_file_location("welcome", WELCOME / "welcome.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    w = mod.Window(sync=True)
    w.start = lambda command: w.started.append(command)        # recorded, never started
    w.configured = []
    w.configure = lambda args: w.configured.append(args)         # recorded, never run
    w.nm = lambda args, **k: subprocess.CompletedProcess(args, 0, "", "")   # no network to change
    yield mod, w, tmp_path
    w.close()


def test_choosing_a_finish_is_the_familys_choice(welcome):
    mod, w, tmp = welcome
    assert w.finish_keys["obsidian"].isChecked()                 # nothing chosen yet: OBSIDIAN, PR7-OS's default
    w.finish_keys["aurora"].click()
    assert (tmp / "config/paragon/family-finish").read_text() == "aurora"      # every app (and finish_sync) follows
    assert w.finish_keys["aurora"].isChecked() and not w.finish_keys["obsidian"].isChecked()


def test_the_keys_start_what_they_say(welcome):
    mod, w, tmp = welcome
    from PySide6.QtWidgets import QPushButton
    keys = {b.text(): b for b in w.findChildren(QPushButton)}
    for text in ("ADD A PRINTER", "GET STEAM", "BACK UP TO A DRIVE", "CHECK FOR UPDATES"):
        keys[text].click()
    assert w.started == [["systemsettings", "kcm_printer_manager"], ["pr7os-steam"],
                         ["pr7-bk", "--new-home-backup"], ["pr7os-update"]]


def test_ssh_on_and_off(welcome):
    mod, w, tmp = welcome
    assert w.ssh == "off" and w.ssh_key.text() == "TURN ON"
    w.ssh_key.click()
    assert (tmp / "ssh-state").read_text().strip() == "on" and w.ssh == "on"
    assert w.ssh_key.text() == "TURN OFF" and ".local" in w.ssh_text.text()
    w.ssh_key.click()
    assert w.ssh == "off" and w.ssh_key.text() == "TURN ON"


def test_show_at_sign_in(welcome):
    mod, w, tmp = welcome
    assert w.at_sign_in.isChecked()
    w.at_sign_in.setChecked(False)
    assert mod.main(["--first-run"]) == 0                        # switched off: the autostart opens nothing


def test_the_ssh_helper(tmp_path):
    """The real helper, with apt-get / systemctl stand-ins: installs openssh-server when it's missing, starts it."""
    log = tmp_path / "calls"
    for name in ("apt-get", "systemctl"):
        t = tmp_path / name
        t.write_text(f'#!/bin/sh\necho "{name} $*" >> "{log}"\n[ "$1" = is-active ] && echo inactive\nexit 0\n')
        t.chmod(0o755)
    env = dict(os.environ, PR7OS_APT=str(tmp_path / "apt-get"), PR7OS_SYSTEMCTL=str(tmp_path / "systemctl"))
    helper = str(WELCOME / "pr7os-ssh-helper")
    on = subprocess.run([sys.executable, helper, "on"], env=env, capture_output=True, text=True)
    assert on.returncode == 0 and on.stdout.splitlines()[-1] == "DONE on"
    calls = log.read_text()
    if "openssh-server" not in subprocess.run(["dpkg-query", "-W", "openssh-server"], capture_output=True, text=True).stdout:
        assert "install -y openssh-server" in calls
    assert "systemctl enable --now ssh" in calls
    assert subprocess.run([sys.executable, helper, "off"], env=env, capture_output=True, text=True).returncode == 0
    assert "systemctl disable --now ssh" in log.read_text()
    bad = subprocess.run([sys.executable, helper, "on", "--evil"], env=env, capture_output=True, text=True)
    assert bad.returncode == 2                                    # one word only


def test_the_font_switch(welcome):
    """FONT: your choice saved for the apps' launchers, and Plasma's own font keys written (System Settings > Fonts
    writes the same) - recorded here, never run."""
    mod, w, tmp = welcome
    assert w.font_keys["bebas"].isChecked()                       # PR7-OS's font until you choose
    written = []
    w.configure = lambda args: written.append(args)
    w.font_keys["inter"].click()
    assert (tmp / "config/paragon/font").read_text() == "inter" and w.font_keys["inter"].isChecked()
    keys = {(a[4], a[6]): a[7] for a in written}
    assert keys[("General", "font")].startswith("Inter,10,") and keys[("WM", "activeFont")].startswith("Inter,10,")
    assert keys[("General", "smallestReadableFont")].startswith("Inter,8,")
    assert "Inter" in w.styleSheet() and "sign out" in w.font_text.text().lower()
    written.clear()
    w.font_keys["bebas"].click()
    assert all(a[7].startswith("Bebas Neue,") for a in written) and len(written) == 5


def test_the_launcher_follows_the_font_choice(tmp_path):
    """The apps' launcher (run for real by sh): Bebas Neue's font configuration unless your choice says inter."""
    import subprocess
    from pr7os import apps
    script = tmp_path / "pr7-e"
    text = apps.launcher(apps.APPS[0]).replace('exec /opt/paragon/venv/bin/python -m pr7e "$@"',
                                               'echo "FONTCONFIG=${FONTCONFIG_FILE:-none}"')
    script.write_text(text)
    env = {"PATH": "/usr/bin:/bin", "HOME": str(tmp_path), "XDG_CONFIG_HOME": str(tmp_path / "cfg")}
    run = lambda: subprocess.run(["sh", str(script)], env=env, capture_output=True, text=True).stdout.strip()
    assert run() == "FONTCONFIG=/etc/paragon/fonts-apps.conf"      # nothing chosen: Bebas Neue
    (tmp_path / "cfg/paragon").mkdir(parents=True)
    (tmp_path / "cfg/paragon/font").write_text("inter\n")
    assert run() == "FONTCONFIG=none"                               # Inter: the system's Inter answers them
    (tmp_path / "cfg/paragon/font").write_text("bebas")
    assert run() == "FONTCONFIG=/etc/paragon/fonts-apps.conf"


def test_press_clicks_a_key_like_a_mouse(welcome):
    mod, w, tmp = welcome
    assert mod.press(w, "GET STEAM") and w.started[-1] == ["pr7os-steam"]
    assert not mod.press(w, "NO SUCH KEY")


def test_remote_desktop_on_and_off(welcome, monkeypatch):
    """TURN ON: KRdp stopped for this account first (it holds port 3389), then xrdp through the helper; the card says
    where to connect and to sign out here first."""
    mod, w, tmp = welcome
    monkeypatch.setattr(mod, "krdp_units", lambda: ["plasma-krdp_server.service"])
    assert w.remote == "off" and w.remote_key.text() == "TURN ON"
    w.remote_key.click()
    assert (tmp / "remote-state").read_text().strip() == "on" and w.remote == "on"
    assert w.configured[0] == ["systemctl", "--user", "disable", "--now", "plasma-krdp_server.service"]
    assert w.configured[1][:2] == ["pkill", "-u"] and w.configured[1][-1] == "krdpserver"
    assert w.remote_key.text() == "TURN OFF" and "Sign out here first" in w.remote_text.text()
    w.configured.clear()
    w.remote_key.click()
    assert w.remote == "off" and w.remote_key.text() == "TURN ON" and w.configured == []   # turning off leaves KRdp be
    on = mod.remote_view(True, "outpost", "10.0.0.17")
    assert "computer 10.0.0.17" in on
    assert "computer outpost.local" in mod.remote_view(True, "outpost", "127.0.0.1")      # offline: the name


def test_the_remote_helper(tmp_path):
    """The real helper with apt-get / systemctl stand-ins: xrdp started and enabled; one word only."""
    log = tmp_path / "calls"
    for name in ("apt-get", "systemctl"):
        tool = tmp_path / name
        tool.write_text(f'#!/bin/sh\necho "{name} $*" >> "{log}"\n[ "$1" = is-active ] && echo inactive\nexit 0\n')
        tool.chmod(0o755)
    ss = tmp_path / "ss"
    ss.write_text('#!/bin/sh\necho \'LISTEN 0 2 *:3389 *:* users:(("xrdp",pid=900,fd=11))\'\n')
    ss.chmod(0o755)
    env = dict(os.environ, PR7OS_APT=str(tmp_path / "apt-get"), PR7OS_SYSTEMCTL=str(tmp_path / "systemctl"),
               PR7OS_SS=str(ss))
    helper = str(WELCOME / "pr7os-remote-helper")
    on = subprocess.run([sys.executable, helper, "on"], env=env, capture_output=True, text=True)
    assert on.returncode == 0 and on.stdout.splitlines()[-1] == "DONE on"
    assert "systemctl enable --now xrdp" in log.read_text()
    assert subprocess.run([sys.executable, helper, "off"], env=env, capture_output=True, text=True).returncode == 0
    assert "systemctl disable --now xrdp" in log.read_text()
    assert subprocess.run([sys.executable, helper, "on", "--x"], env=env, capture_output=True, text=True).returncode == 2


def test_press_picks_the_key_on_its_card(welcome):
    mod, w, tmp = welcome
    assert mod.press(w, "REMOTE DESKTOP/TURN ON") and w.remote == "on" and w.ssh == "off"
    assert mod.press(w, "SSH/TURN ON") and w.ssh == "on"
    assert not mod.press(w, "PRINTERS/TURN ON")


class FakeNM:
    """nmcli as it answers for one Wi-Fi network set up by this account (the password in its wallet)."""
    def __init__(self, perms="user:aryez", flags="1 (agent-owned)", psk="secret pass"):
        self.calls, self.perms, self.flags, self.psk = [], perms, flags, psk

    def __call__(self, args, **k):
        self.calls.append(args)
        a = [x for x in args[1:] if x != "-s"]                       # -s (show secrets) only reads the password
        out = ""
        if a[:2] == ["-t", "-f"]:
            out = "u-1:802-11-wireless:Home\\:5G\nu-2:loopback:lo\n"
        elif a[:2] == ["-g", "connection.permissions"]:
            out = self.perms
        elif a[:2] == ["-g", "802-11-wireless-security.psk-flags"]:
            out = self.flags
        elif a[:2] == ["-g", "802-11-wireless-security.psk"]:
            out = self.psk
        return subprocess.CompletedProcess(args, 0, out + "\n", "")


def test_turn_on_makes_the_network_the_pcs(welcome, monkeypatch):
    mod, w, tmp = welcome
    nm = FakeNM()
    said = mod.network_for_everyone(nm)
    assert ["nmcli", "-s", "-g", "802-11-wireless-security.psk", "connection", "show", "u-1"] in nm.calls
    assert ["nmcli", "connection", "modify", "u-1", "connection.permissions", "",
            "802-11-wireless-security.psk-flags", "0", "802-11-wireless-security.psk", "secret pass"] in nm.calls
    assert said == "Home:5G: now the PC's, not only your account's"
    already = FakeNM(perms="", flags="0 (none)")
    assert mod.network_for_everyone(already) == ""                   # already the PC's: nothing changed
    assert not any(c[1:3] == ["connection", "modify"] for c in already.calls)
    monkeypatch.setattr(mod, "krdp_units", lambda: [])
    w.nm = FakeNM()
    w.remote_key.click()                                             # TURN ON does it, and says so
    assert w.remote == "on" and "Network: Home:5G: now the PC's" in w.remote_text.text()


def test_the_remote_helper_says_when_krdp_holds_the_port(tmp_path):
    """After a restart KRdp, started with the desktop, held 3389 and xrdp failed: TURN ON says so, by name."""
    for name in ("apt-get", "systemctl"):
        tool = tmp_path / name
        tool.write_text("#!/bin/sh\nexit 0\n")
        tool.chmod(0o755)
    ss = tmp_path / "ss"
    ss.write_text('#!/bin/sh\necho \'LISTEN 0 2 *:3389 *:* users:(("krdpserver",pid=1327,fd=9))\'\n')
    ss.chmod(0o755)
    env = dict(os.environ, PR7OS_APT=str(tmp_path / "apt-get"), PR7OS_SYSTEMCTL=str(tmp_path / "systemctl"),
               PR7OS_SS=str(ss))
    on = subprocess.run([sys.executable, str(WELCOME / "pr7os-remote-helper"), "on"], env=env, capture_output=True,
                        text=True)
    assert on.returncode == 1 and "held by krdpserver" in on.stdout.splitlines()[-1]


def test_turn_on_removes_krdps_autostart_entries(welcome, monkeypatch):
    mod, w, tmp = welcome
    auto = tmp / "config/autostart"
    auto.mkdir(parents=True)
    (auto / "org.kde.krdpserver.desktop").write_text("[Desktop Entry]\n")
    (auto / "other.desktop").write_text("[Desktop Entry]\n")
    cmds = mod.krdp_off_commands([])
    assert ["rm", "-f", str(auto / "org.kde.krdpserver.desktop")] in cmds
    assert not any("other.desktop" in " ".join(c) for c in cmds)


def test_big_picture_at_sign_in(welcome):
    mod, w, tmp = welcome
    entry = tmp / "config/autostart/paragon-steam-bigpicture.desktop"
    assert not w.bigpicture.isChecked() and not entry.exists()
    w.bigpicture.setChecked(True)
    assert "Exec=pr7os-steam --if-installed -bigpicture" in entry.read_text()
    w.bigpicture.setChecked(False)
    assert not entry.exists()


def test_pr7os_steam_if_installed(tmp_path):
    """Big Picture at sign-in does nothing when Steam isn't installed (no software centre at every sign-in); started
    by hand, PR7-SW opens on Steam's page."""
    log = tmp_path / "log"
    for name, body in (("flatpak", f'echo "flatpak $*" >> "{log}"; [ "$1" = info ] && exit 1; exit 0'),
                       ("pr7-sw", f'echo "pr7-sw $*" >> "{log}"')):
        f = tmp_path / name
        f.write_text("#!/bin/sh\n" + body + "\n")
        f.chmod(0o755)
    env = dict(os.environ, PATH=f"{tmp_path}{os.pathsep}{os.environ['PATH']}")
    script = str(Path(__file__).resolve().parents[1] / "pr7os/static/system/pr7os-steam")
    log.write_text("")
    assert subprocess.run(["sh", script, "--if-installed", "-bigpicture"], env=env).returncode == 0
    assert "pr7-sw" not in log.read_text()
    subprocess.run(["sh", script], env=env)
    assert "pr7-sw com.valvesoftware.Steam" in log.read_text()


def test_the_remote_account(tmp_path):
    """The real helper with useradd / chpasswd stand-ins: <you>-remote made once, its password from stdin only."""
    import pwd
    log = tmp_path / "log"
    for name, body in (("useradd", f'echo "useradd $*" >> "{log}"'),
                       ("chpasswd", f'echo "chpasswd $(cat)" >> "{log}"')):
        f = tmp_path / name
        f.write_text("#!/bin/sh\n" + body + "\n")
        f.chmod(0o755)
    me = pwd.getpwuid(os.getuid()).pw_name
    env = dict(os.environ, PATH=f"{tmp_path}{os.pathsep}{os.environ['PATH']}", PR7OS_APT="apt-get",
               PKEXEC_UID=str(os.getuid()))
    helper = str(WELCOME / "pr7os-remote-helper")
    done = subprocess.run([sys.executable, helper, "account"], env=env, input="s3cret pw\n", capture_output=True,
                          text=True)
    assert done.returncode == 0 and done.stdout.splitlines()[-1] == f"DONE account {me}-remote"
    calls = log.read_text()
    assert f"--comment Remote desktop ({me}) {me}-remote" in calls
    assert f"chpasswd {me}-remote:s3cret pw" in calls
    assert "s3cret" not in " ".join(done.args)                      # never on a command line
    short = subprocess.run([sys.executable, helper, "account"], env=env, input="x\n", capture_output=True, text=True)
    assert short.returncode == 1
    nobody = subprocess.run([sys.executable, helper, "account"], env={**env, "PKEXEC_UID": ""}, input="s3cret pw\n",
                            capture_output=True, text=True)
    assert nobody.returncode == 1                                    # who asked must be known


def test_remote_account_key(welcome, monkeypatch):
    mod, w, tmp = welcome
    answers = iter(["pw1", "pw2"])
    w.ask_password = lambda prompt: next(answers)
    w.account_key.click()
    assert "weren't the same" in w.remote_text.text()
    answers = iter(["s3cret pw", "s3cret pw"])
    w.ask_password = lambda prompt: next(answers)
    sent = []
    monkeypatch.setattr(w, "_run", lambda cmd, var, word, text, done, stdin="": sent.append((word, stdin)))
    w.account_key.click()
    assert sent == [("account", "s3cret pw\n")]


def test_the_remote_helper_copies_settings(tmp_path):
    """settings: the owner's known words go to <owner>-remote, written as that account; links and other words don't."""
    import json
    owner, remote = tmp_path / "owner", tmp_path / "remote"
    cfg = owner / ".config/paragon"
    cfg.mkdir(parents=True)
    remote.mkdir()
    (cfg / "family-finish").write_text("AURORA\n")
    (cfg / "font").write_text("inter")
    (cfg / "welcome.json").write_text(json.dumps({"show_at_sign_in": False, "other": "x" * 50}))
    uid, gid = os.getuid(), os.getgid()
    table = tmp_path / "passwd"
    table.write_text(f"aryez:x:{uid}:{gid}::{owner}:/bin/bash\naryez-remote:x:{uid}:{gid}::{remote}:/bin/bash\n")
    log = tmp_path / "kwrite.log"
    kwrite = tmp_path / "kwriteconfig6"
    kwrite.write_text(f'#!/bin/sh\necho "$@" >> "{log}"\n')
    kwrite.chmod(0o755)
    env = dict(os.environ, PR7OS_APT="apt-get", PKEXEC_UID=str(uid), PR7OS_PASSWD=str(table),
               PR7OS_KWRITECONFIG=str(kwrite))
    helper = str(WELCOME / "pr7os-remote-helper")
    done = subprocess.run([sys.executable, helper, "settings"], env=env, capture_output=True, text=True)
    assert done.returncode == 0, done.stdout + done.stderr
    assert done.stdout.splitlines()[-1] == "DONE settings aryez-remote"
    out = remote / ".config/paragon"
    assert (out / "family-finish").read_text() == "aurora" and (out / "font").read_text() == "inter"
    assert json.loads((out / "welcome.json").read_text()) == {"show_at_sign_in": False}   # only that one value
    assert (out / "apply-at-sign-in").exists()                 # finish_sync gives Plasma the finish at sign-in
    calls = log.read_text()
    assert f"--file {remote}/.config/kdeglobals --group General --key font Inter,10" in calls
    assert "--group WM --key activeFont Inter,10,-1,5,600" in calls
    # a link (to anything: /etc/shadow ...) and an unknown word are never copied
    (cfg / "font").unlink()
    (cfg / "font").symlink_to("/etc/passwd")
    (cfg / "family-finish").write_text("root:x:0:0")
    (cfg / "welcome.json").unlink()
    nothing = subprocess.run([sys.executable, helper, "settings"], env=env, capture_output=True, text=True)
    assert nothing.returncode == 1 and "nothing to copy" in nothing.stdout
    # no remote account yet
    table.write_text(f"aryez:x:{uid}:{gid}::{owner}:/bin/bash\n")
    (cfg / "font").unlink()
    (cfg / "font").write_text("bebas")
    missing = subprocess.run([sys.executable, helper, "settings"], env=env, capture_output=True, text=True)
    assert missing.returncode == 1 and "REMOTE ACCOUNT" in missing.stdout


def test_the_helper_and_welcome_write_the_same_fonts(welcome):
    mod, w, tmp = welcome
    import ast
    tree = ast.parse((WELCOME / "pr7os-remote-helper").read_text())
    fonts = next(ast.literal_eval(n.value) for n in tree.body
                 if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "FONTS")
    assert fonts == mod.FONTS


def test_copy_my_settings_key(welcome, monkeypatch):
    mod, w, tmp = welcome
    sent = []
    monkeypatch.setattr(w, "_run", lambda cmd, var, word, text, done, stdin="": sent.append(word) or done(0))
    w.last_line = "DONE settings aryez-remote"
    monkeypatch.setattr(w, "_read", lambda: None)
    w.copy_key.click()
    assert sent == ["settings"] and "Copied to aryez-remote" in w.remote_text.text()


KSCREEN_JSON = {"outputs": [
    {"id": 1, "name": "DP-1", "connected": False, "enabled": False, "modes": [], "scale": 1, "priority": 0},
    {"id": 2, "name": "HDMI-A-2", "connected": True, "enabled": True, "priority": 1, "scale": 1, "currentModeId": "3",
     "hdr": False, "wcg": False, "sdr-brightness": 200,
     "modes": [{"id": "1", "name": "3840x2160@60", "size": {"width": 3840, "height": 2160}, "refreshRate": 60.0},
               {"id": "2", "name": "3840x2160@30", "size": {"width": 3840, "height": 2160}, "refreshRate": 30.0},
               {"id": "3", "name": "1920x1080@60", "size": {"width": 1920, "height": 1080}, "refreshRate": 59.94}]}]}
SINKS = [{"name": "alsa_output.hdmi", "description": "TV (HDMI)"},
         {"name": "alsa_output.analog", "description": "Speakers"}]


def fake_query(kscreen=KSCREEN_JSON, default="alsa_output.analog"):
    import json as _json

    def run(args, **k):
        if args[1:] == ["-j"]:
            out = "kscreen.doctor: some log line\n" + _json.dumps(kscreen)       # kscreen-doctor may log first
        elif args[1:4] == ["-f", "json", "list"]:
            out = _json.dumps(SINKS)
        elif args[1:] == ["get-default-sink"]:
            out = default + "\n"
        else:
            out = ""
        return subprocess.CompletedProcess(args, 0, out, "")
    return run


def test_screens_reads_plasmas_display_tool(welcome):
    mod, w, tmp = welcome
    found = mod.screens(fake_query())
    assert [s["name"] for s in found] == ["HDMI-A-2"]                # the unplugged port is left out
    tv = found[0]
    assert mod.best_mode(tv)["id"] == "1"                            # 4K at 60 Hz, not 4K at 30
    view = mod.screen_view(tv)
    assert view.startswith("HDMI-A-2: 1920 × 1080 at 60 Hz, text at 100%, HDR off")
    assert view.endswith("It can do 3840 × 2160 at 60 Hz.")
    assert mod.screen_commands("HDMI-A-2", mode="1") == ["kscreen-doctor", "output.HDMI-A-2.mode.1"]
    assert mod.screen_commands("HDMI-A-2", scale=150, hdr=True, wcg=True) == [
        "kscreen-doctor", "output.HDMI-A-2.scale.1.5", "output.HDMI-A-2.hdr.enable", "output.HDMI-A-2.wcg.enable"]
    no_hdr = {"outputs": [dict(KSCREEN_JSON["outputs"][1], hdr=None)]}
    del no_hdr["outputs"][0]["hdr"], no_hdr["outputs"][0]["wcg"]
    assert "HDR" not in mod.screen_view(mod.screens(fake_query(no_hdr))[0])   # only when screen and driver can
    assert mod.screens(lambda *a, **k: (_ for _ in ()).throw(OSError())) == []   # no kscreen-doctor: nothing


def test_display_and_sound_cards(welcome):
    mod, w, tmp = welcome
    w.query = fake_query()
    w.show_display()
    assert "It can do 3840 × 2160" in w.display_text.text()
    assert w.best_key.isEnabled() and not w.hdr_box.isHidden() and not w.hdr_box.isChecked()
    assert w.scale_box.currentData() == 100
    assert [w.sound_box.itemText(i) for i in range(w.sound_box.count())] == ["TV (HDMI)", "Speakers"]
    assert w.sound_box.currentText() == "Speakers"
    w.best_key.click()
    w.choose_scale(w.scale_box.findData(200))
    w.hdr_box.setChecked(True)
    w.choose_sound(0)
    assert w.configured == [["kscreen-doctor", "output.HDMI-A-2.mode.1"],
                            ["kscreen-doctor", "output.HDMI-A-2.scale.2"],
                            ["kscreen-doctor", "output.HDMI-A-2.hdr.enable", "output.HDMI-A-2.wcg.enable"],
                            ["pactl", "set-default-sink", "alsa_output.hdmi"]]
    w.query = fake_query({"outputs": []})
    w.show_display()
    assert "No screen found" in w.display_text.text() and not w.best_key.isEnabled()


def jobs_file(tmp, *runs):
    import json as _json
    (tmp / "bk").mkdir(exist_ok=True)
    (tmp / "bk/jobs.json").write_text(_json.dumps({"version": 1, "jobs": [
        {"name": name, "last": {"when": when, "ok": ok, "message": msg}} for name, when, ok, msg in runs]}))


def test_backups_status(welcome):
    import datetime
    mod, w, tmp = welcome
    now = datetime.datetime(2026, 11, 30, 9, 0)
    text, warn, any_jobs = mod.backups_view(now)
    assert not any_jobs and not warn and "03:00" in text                # nothing set up: what the key does
    jobs_file(tmp, ("Home", "", True, ""))
    assert mod.backups_view(now)[0].startswith("A backup is set up but hasn't run yet")
    jobs_file(tmp, ("Home", "2026-11-30T03:00:05", True, ""), ("Photos", "2026-11-29T03:00:00", True, ""))
    text, warn, _ = mod.backups_view(now)
    assert text == 'Last backup today 03:00 ("Home"): it worked.' and not warn
    jobs_file(tmp, ("Home", "2026-11-30T03:00:05", True, ""), ("Photos", "2026-11-29T03:00:00", False,
                                                                "The drive PHOTOS isn't plugged in."))
    text, warn, _ = mod.backups_view(now)
    assert warn and text == ('The backup "Photos" failed yesterday 03:00: The drive PHOTOS isn\'t plugged in. '
                             'Open PR7-BK to see why.')
    jobs_file(tmp, ("Home", "2026-11-25T03:00:00", True, ""))
    text, warn, _ = mod.backups_view(now)
    assert warn and text.startswith('No backup for 5 days (the last: "Home", Wednesday 03:00)')
    jobs_file(tmp, ("Home", "2026-11-30T03:00:05+01:00", True, ""))              # PR7-BK may write a zone
    assert "today 03:00" in mod.backups_view(datetime.datetime(2026, 11, 30, 9, 0,
                                                               tzinfo=datetime.timezone(datetime.timedelta(hours=1))))[0]


def test_backups_card(welcome):
    mod, w, tmp = welcome
    assert w.backups_key.text() == "BACK UP TO A DRIVE"
    w.backups_key.click()
    jobs_file(tmp, ("Home", "2020-01-01T03:00:00", True, ""))
    w.show_backups()
    assert w.backups_key.text() == "OPEN PR7-BK" and w.backups_text.objectName() == "warn"
    w.backups_key.click()
    assert w.started == [["pr7-bk", "--new-home-backup"], ["pr7-bk"]]


def test_night_light(welcome):
    mod, w, tmp = welcome
    key = lambda k, v: ["kwriteconfig6", "--notify", "--file", "kwinrc", "--group", "NightColor", "--key", k, v]  # noqa
    reconfigure = ["qdbus6", "org.kde.KWin", "/KWin", "reconfigure"]
    assert mod.night_commands(True, "") == [key("Active", "true"), key("Mode", "Automatic"),
                                            key("NightTemperature", "3500"), reconfigure]
    assert mod.night_commands(True, "2100") == [key("Active", "true"), key("Mode", "Times"),
                                                key("NightTemperature", "3500"), key("EveningBeginFixed", "2100"),
                                                key("MorningBeginFixed", "0630"), reconfigure]
    assert mod.night_commands(False, "2100") == [key("Active", "false"), reconfigure]
    values = {"Active": "true", "Mode": "Times", "EveningBeginFixed": "2000"}
    reader = lambda args, **k: subprocess.CompletedProcess(args, 0, values.get(args[args.index("--key") + 1], ""), "")  # noqa
    assert mod.night_light(reader) == (True, "2000")
    w.query = reader
    w.show_night()
    assert w.night_box.isChecked() and w.night_start.currentText() == "FROM 20:00" and w.night_start.isEnabled()
    w.configured.clear()
    w.night_start.setCurrentIndex(w.night_start.findData(""))
    w.choose_night()
    assert key("Mode", "Automatic") in w.configured                     # SUNSET: Plasma's automatic mode
    w.configured.clear()
    w.night_box.setChecked(False)                                     # toggling it writes at once
    assert w.configured == [key("Active", "false"), reconfigure] and not w.night_start.isEnabled()


def test_drives_card(welcome):
    import datetime
    import json as _json
    mod, w, tmp = welcome
    assert mod.drives_view() == ("Checked once a day; no report yet.", False)
    report = tmp / "disk-health.json"
    report.write_text(_json.dumps({"checked": "2026-11-30T03:10:00", "drives": [
        {"model": "Samsung 980", "state": "ok", "why": []}, {"model": "WD Blue", "state": "ok", "why": []}]}))
    assert mod.drives_view(datetime.datetime(2026, 11, 30, 9)) == (
        "Both drives are healthy (checked today 03:10).", False)
    report.write_text(_json.dumps({"checked": "2026-11-30T03:10:00", "drives": [
        {"model": "WD Blue", "state": "worn", "why": ["8 bad sectors moved aside"]}]}))
    text, warn = mod.drives_view()
    assert warn and text.startswith("WD Blue is wearing out: 8 bad sectors moved aside.")
    w.show_health()
    assert w.drives_text.objectName() == "warn"


def test_security_card(welcome):
    import datetime
    mod, w, tmp = welcome
    root = tmp / "root"
    (root / "etc/ufw").mkdir(parents=True)
    (root / "etc/ufw/ufw.conf").write_text("# ufw\nENABLED=yes\nLOGLEVEL=low\n")
    stamp = root / "var/lib/apt/periodic/unattended-upgrades-stamp"
    stamp.parent.mkdir(parents=True)
    stamp.write_text("")
    t = datetime.datetime(2026, 11, 30, 6, 25).timestamp()
    os.utime(stamp, (t, t))
    (root / "boot").mkdir()
    (root / "boot/vmlinuz-6.12.43+deb13-amd64").write_text("")
    now = datetime.datetime(2026, 11, 30, 9, 0).astimezone()
    assert mod.security_view(now, "6.12.43+deb13-amd64") == (
        "Firewall on; security updates checked today 06:25.", False, False)
    (root / "boot/vmlinuz-6.12.48+deb13-amd64").write_text("")        # an update brought a newer kernel
    text, warn, restart = mod.security_view(now, "6.12.43+deb13-amd64")
    assert restart and text.endswith("a restart finishes an update.") and not warn
    (root / "etc/ufw/ufw.conf").write_text("ENABLED=no\n")
    text, warn, _ = mod.security_view(now + datetime.timedelta(days=5), "6.12.48+deb13-amd64")
    assert warn and text.startswith("The firewall is OFF; security updates checked Monday 06:25")
    (root / "run").mkdir()
    (root / "run/reboot-required").write_text("")
    w.show_health()
    assert not w.restart_key.isHidden()
    w.restart_key.click()
    assert w.started[-1] == ["qdbus6", "org.kde.Shutdown", "/Shutdown", "logoutAndReboot"]


def test_phone_card(welcome):
    mod, w, tmp = welcome
    found = lambda args, **k: subprocess.CompletedProcess(args, 0, "Pixel 8\n\n", "")   # noqa: E731
    assert mod.phones(found) == ["Pixel 8"]
    assert mod.phone_view(["Pixel 8"]).startswith("Connected: Pixel 8.")
    assert mod.phones(lambda *a, **k: (_ for _ in ()).throw(OSError())) == []          # KDE Connect not there
    assert "PAIR A PHONE" in mod.phone_view([])
    from PySide6.QtWidgets import QPushButton
    [key] = [b for b in w.findChildren(QPushButton) if b.text() == "PAIR A PHONE"]
    key.click()
    assert w.started[-1] == ["kdeconnect-app"]


def test_remote_helper_states(tmp_path):
    """state: on / starting (switched on, not up yet: just after the PC started) / failed / off."""
    answers = tmp_path / "answers"
    tool = tmp_path / "systemctl"
    tool.write_text(f'#!/bin/sh\n. "{answers}"\ncase "$1" in is-active) echo "$ACTIVE";; is-enabled) echo "$ENABLED";; esac\n')
    tool.chmod(0o755)
    env = dict(os.environ, PR7OS_SYSTEMCTL=str(tool))
    for active, enabled, want in (("active", "enabled", "on"), ("activating", "enabled", "starting"),
                                  ("inactive", "enabled", "starting"), ("failed", "enabled", "failed"),
                                  ("inactive", "disabled", "off")):
        answers.write_text(f"ACTIVE={active}\nENABLED={enabled}\n")
        got = subprocess.run([sys.executable, str(WELCOME / "pr7os-remote-helper"), "state"], env=env,
                             capture_output=True, text=True).stdout.strip()
        assert got == want, (active, enabled, got)


def test_the_remote_card_catches_up_after_sign_in(welcome):
    mod, w, tmp = welcome
    state = tmp / "remote-state"
    state.write_text("starting")                                   # Welcome opened before xrdp was up
    w.remote = mod.remote_state()
    w.show_remote()
    assert w.remote_text.text().startswith("On: the remote desktop server is starting")
    assert w.remote_key.text() == "TURN OFF"
    state.write_text("on")
    w.recheck_remote()                                             # the 5-second look
    assert w.remote == "on" and w.remote_text.text().startswith("On: in Windows' Remote Desktop Connection")
    assert w.remote_timer.isActive() and w.remote_timer.interval() == 5000
    state.write_text("failed")
    w.recheck_remote()
    assert "didn't start" in w.remote_text.text() and w.remote_key.text() == "TURN ON"


def test_anywhere_helper(tmp_path):
    """Tailscale's own packages for this Debian release (simulated: no download, apt-get -s), and its state."""
    import json as _json
    root = tmp_path / "root"
    (root / "etc").mkdir(parents=True)
    (root / "etc/os-release").write_text('PRETTY_NAME="Paragon PR7-OS"\nID=debian\nVERSION_CODENAME=trixie\n')
    log = tmp_path / "apt.log"
    apt = tmp_path / "apt-get"
    apt.write_text(f'#!/bin/sh\necho "$@" >> "{log}"\n')
    apt.chmod(0o755)
    env = dict(os.environ, PR7OS_ROOT=str(root), PR7OS_SIMULATE="1", PR7OS_APT=str(apt))
    helper = str(WELCOME / "pr7os-anywhere-helper")
    done = subprocess.run([sys.executable, helper, "install"], env=env, capture_output=True, text=True)
    assert done.returncode == 0, done.stdout + done.stderr
    assert (root / "etc/apt/sources.list.d/tailscale.list").read_text().splitlines()[-1] == (
        "deb [signed-by=/usr/share/keyrings/tailscale-archive-keyring.gpg] https://pkgs.tailscale.com/stable/debian "
        "trixie main")
    assert "install -y -s tailscale tailscale-archive-keyring" in log.read_text()
    ts = tmp_path / "tailscale"
    answer = tmp_path / "status.json"
    ts.write_text(f'#!/bin/sh\ncat "{answer}"\n')
    ts.chmod(0o755)
    env["PR7OS_TAILSCALE"] = str(ts)
    answer.write_text(_json.dumps({"BackendState": "Running", "Self": {"DNSName": "outpost.tail1234.ts.net.",
                                                                       "TailscaleIPs": ["100.101.102.103", "fd7a::1"]}}))
    got = _json.loads(subprocess.run([sys.executable, helper, "state"], env=env, capture_output=True, text=True).stdout)
    assert got == {"installed": True, "running": True, "needs_login": False, "stopped": False, "name": "outpost",
                   "address": "100.101.102.103"}
    answer.write_text(_json.dumps({"BackendState": "NeedsLogin"}))
    got = _json.loads(subprocess.run([sys.executable, helper, "state"], env=env, capture_output=True, text=True).stdout)
    assert got["needs_login"] and not got["running"]
    env["PR7OS_TAILSCALE"] = str(tmp_path / "nothing")
    got = _json.loads(subprocess.run([sys.executable, helper, "state"], env=env, capture_output=True, text=True).stdout)
    assert got == {"installed": False}


def test_anywhere_card(welcome, monkeypatch):
    mod, w, tmp = welcome
    assert mod.anywhere_view({})[1] == "SET UP"
    assert mod.anywhere_view({"installed": True, "needs_login": True})[1] == "SIGN IN"
    text, key = mod.anywhere_view({"installed": True, "running": True, "name": "outpost", "address": "100.1.2.3"})
    assert key == "TURN OFF" and "Remote Desktop Connection: outpost (100.1.2.3)" in text
    assert mod.anywhere_view({"installed": True, "stopped": True})[1] == "TURN ON"
    assert mod.login_url("\nTo authenticate, visit:\n\n\thttps://login.tailscale.com/a/1f2e3d\n\n") == \
        "https://login.tailscale.com/a/1f2e3d"
    sent = []
    monkeypatch.setattr(w, "_run", lambda cmd, var, word, text, done, stdin="": sent.append(word))
    w.anywhere_key.setText("SET UP")
    w.anywhere()
    assert sent == ["install"]
    ts = tmp / "tailscale"
    ts.write_text('#!/bin/sh\necho "To authenticate, visit:"\necho\necho "  https://login.tailscale.com/a/abc123"\n')
    ts.chmod(0o755)
    monkeypatch.setattr(mod, "TAILSCALE", str(ts))
    w.anywhere_key.setText("SIGN IN")
    w.anywhere()
    assert w.started[-1] == ["xdg-open", "https://login.tailscale.com/a/abc123"]       # the page, in your browser
    w.anywhere_key.setText("TURN OFF")
    w.anywhere()
    assert w.configured[-1] == [str(ts), "down"]
