"""PR7-OS as Debian packages: the files split as they should be, complete control data, the install scripts, the
manifest the updater reads."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from pr7os import __version__, apps, packages

pytestmark = pytest.mark.skipif(not shutil.which("dpkg-deb"), reason="dpkg-deb isn't installed")
FAMILY = Path(os.environ.get("PR7OS_FAMILY", Path(__file__).resolve().parents[2]))


@pytest.fixture(scope="module")
def debs(built, tmp_path_factory):
    root, _ = built
    tree = tmp_path_factory.mktemp("tree")
    shutil.copytree(root, tree, dirs_exist_ok=True)
    if all((FAMILY / a.repo / a.package).is_dir() for a in apps.APPS):
        apps.stage(FAMILY, tree)
    venv = tmp_path_factory.mktemp("venv")          # a stand-in environment: a site-packages and the python link
    (venv / "lib/python3.13/site-packages/demo-1.0.dist-info").mkdir(parents=True)
    (venv / "lib/python3.13/site-packages/demo.py").write_text("x = 1\n")
    (venv / "bin").mkdir()
    (venv / "bin/python").symlink_to("/usr/bin/python3")
    out = tmp_path_factory.mktemp("debs")
    manifest = packages.build(tree, out, venv=venv)
    return out, manifest


def info(deb: Path, field: str) -> str:
    return subprocess.run(["dpkg-deb", "-f", str(deb), field], capture_output=True, text=True, check=True).stdout.strip()


def contents(deb: Path) -> list[str]:
    out = subprocess.run(["dpkg-deb", "-c", str(deb)], capture_output=True, text=True, check=True).stdout
    return [line.split()[5].lstrip("./") + (" -> " + line.split()[7] if " -> " in line else "")
            for line in out.splitlines()]


def test_five_packages_and_a_manifest(debs):
    out, manifest = debs
    names = {p["name"] for p in manifest["packages"]}
    assert names == {"paragon-pr7os-look", "paragon-pr7os-apps", "paragon-pr7os-updates", "paragon-pr7os-python",
                     "paragon-pr7os-system"}
    assert manifest["version"] == __version__
    for p in manifest["packages"]:
        deb = out / p["file"]
        assert hashlib.sha256(deb.read_bytes()).hexdigest() == p["sha256"] and deb.stat().st_size == p["size"]
        assert info(deb, "Package") == p["name"] and info(deb, "Version") == p["version"]
        assert info(deb, "Maintainer") and info(deb, "Depends")
    assert json.loads((out / packages.MANIFEST).read_text()) == manifest
    python = next(p for p in manifest["packages"] if p["name"] == "paragon-pr7os-python")
    assert python["version"].startswith("1+") and python["file"].endswith("_amd64.deb")


def test_files_go_to_the_right_package(debs):
    out, manifest = debs
    files = {p["name"]: contents(out / p["file"]) for p in manifest["packages"]}
    look = files["paragon-pr7os-look"]
    assert "usr/share/color-schemes/ParagonObsidian.colors" in look
    assert "usr/share/paragon/setup_look.py" in look and "usr/share/paragon/lockscreen.py" in look
    assert "etc/xdg/kdeglobals" in look and not any(f.startswith("opt/paragon/apps") for f in look)
    updates = files["paragon-pr7os-updates"]
    assert "usr/libexec/paragon/pr7os-update-helper" in updates
    assert "usr/share/polkit-1/actions/org.paragon.pr7os.update.policy" in updates
    assert "usr/lib/systemd/user/pr7os-update-check.timer" in updates
    assert "opt/paragon/venv/bin/python -> /usr/bin/python3" in files["paragon-pr7os-python"]
    system = files["paragon-pr7os-system"]
    assert {"usr/share/paragon/setup_system.py", "usr/bin/pr7os-steam", "usr/share/applications/pr7os-steam.desktop",
            "etc/apt/apt.conf.d/52paragon-auto-upgrades"} <= set(system)
    assert not any(f in look for f in system if f and not f.endswith("/"))   # each file in one package only
    assert "usr/share/paragon/face.png" in look
    assert not any(f.startswith("etc/skel/") for f in look)      # desktop-base owns /etc/skel/.face.icon (0.2.1's build)
    if any(f.startswith("opt/paragon/apps/") for f in files["paragon-pr7os-apps"]):
        app_files = files["paragon-pr7os-apps"]
        assert "usr/bin/pr7-e" in app_files and "etc/xdg/mimeapps.list" in app_files


def test_the_system_package_brings_what_was_chosen(debs, tmp_path):
    """Names on the network, printing, security updates, command-line basics, the firewall, Flatpak, Vulkan: all as
    Debian packages it depends on, so the updater brings them to installed machines too."""
    out, manifest = debs
    deb = out / next(p["file"] for p in manifest["packages"] if p["name"] == "paragon-pr7os-system")
    depends = {d.strip() for d in info(deb, "Depends").split(",")}
    assert {"avahi-daemon", "libnss-mdns", "cups", "print-manager", "unattended-upgrades", "curl", "wget", "git",
            "ufw", "plasma-firewall", "flatpak", "plasma-discover-backend-flatpak", "mesa-vulkan-drivers"} <= depends
    assert "openssh-server" not in depends                        # an SSH server stays your own choice
    subprocess.run(["dpkg-deb", "-e", str(deb), str(tmp_path / "ctl")], check=True)
    assert "setup_system.py configure" in (tmp_path / "ctl/postinst").read_text()
    assert (tmp_path / "ctl/conffiles").read_text().split() == ["/etc/apt/apt.conf.d/52paragon-auto-upgrades",
                                                                "/etc/polkit-1/rules.d/49-paragon-remote-nosleep.rules",
                                                                "/etc/xdg/autostart/pr7os-welcome.desktop"]
    listing = subprocess.run(["dpkg-deb", "-c", str(deb)], capture_output=True, text=True).stdout
    assert any(l.startswith("-rwxr-xr-x") and l.endswith("usr/bin/pr7os-steam") for l in listing.splitlines())


def test_install_scripts_and_triggers(debs, tmp_path):
    out, manifest = debs
    look = out / next(p["file"] for p in manifest["packages"] if p["name"] == "paragon-pr7os-look")
    subprocess.run(["dpkg-deb", "-e", str(look), str(tmp_path / "ctl")], check=True)
    ctl = tmp_path / "ctl"
    assert "setup_look.py configure" in (ctl / "postinst").read_text() and os.access(ctl / "postinst", os.X_OK)
    assert "setup_look.py remove" in (ctl / "prerm").read_text()
    triggers = (ctl / "triggers").read_text()
    assert "interest-noawait /usr/share/plasma/shells/org.kde.plasma.desktop/contents/lockscreen" in triggers
    conffiles = (ctl / "conffiles").read_text().split()
    assert "/etc/xdg/kdeglobals" in conffiles and all(c.startswith("/etc/") for c in conffiles)
    for script in ("postinst", "prerm"):
        assert subprocess.run(["sh", "-n", str(ctl / script)]).returncode == 0


def test_executables_are_executable(debs):
    out, manifest = debs
    deb = out / next(p["file"] for p in manifest["packages"] if p["name"] == "paragon-pr7os-updates")
    listing = subprocess.run(["dpkg-deb", "-c", str(deb)], capture_output=True, text=True).stdout
    for line in listing.splitlines():
        if line.endswith(("usr/bin/pr7os-update", "pr7os-update-helper")):
            assert line.startswith("-rwxr-xr-x"), line


def test_setup_look_and_the_updater_are_valid_python():
    static = Path(__file__).resolve().parents[1] / "pr7os/static"
    for f in ("setup_look.py", "lockscreen.py", "system/setup_system.py", "updater/pr7os_update.py", "updater/pr7os-update",
              "updater/pr7os-update-helper", "updater/window.py"):
        compile((static / f).read_text(), f, "exec")


def test_the_updater_installs_every_package_that_is_built():
    """0.2.1 shipped a fifth package that the installed updater's list didn't name, so updates skipped it."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("pr7os_update", packages.STATIC / "updater/pr7os_update.py")
    u = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(u)
    manifest = {"packages": [{"name": name, "version": "9"} for name in packages.CONTROL]}
    assert sorted(p["name"] for p in u.pending(manifest, {})) == sorted(packages.CONTROL)


def test_the_system_package_recommends_controller_rules(tmp_path):
    from pr7os import packages
    assert packages.RECOMMENDS["paragon-pr7os-system"] == "steam-devices"
