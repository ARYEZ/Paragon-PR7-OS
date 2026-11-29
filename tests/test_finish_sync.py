"""One finish for the whole desktop (static/finish_sync.py), run for real on a stand-in config folder with a stand-in
plasma-apply-lookandfeel that writes kdeglobals as the real one does."""
import importlib.util
from pathlib import Path

import pytest

STATIC = Path(__file__).resolve().parents[1] / "pr7os/static"


@pytest.fixture
def desk(tmp_path, monkeypatch):
    cfg = tmp_path / "config"
    cfg.mkdir()
    monkeypatch.setenv("XDG_CONFIG_HOME", str(cfg))
    monkeypatch.delenv("PARAGON_FAMILY_FILE", raising=False)
    log = tmp_path / "applied.txt"
    tool = tmp_path / "plasma-apply-lookandfeel"
    tool.write_text(f'#!/bin/sh\necho "$2" >> "{log}"\n'
                    f'printf "[General]\\nColorScheme=x\\n\\n[KDE]\\nLookAndFeelPackage=%s\\n" "$2" > "{cfg}/kdeglobals"\n')
    tool.chmod(0o755)
    monkeypatch.setenv("PR7OS_APPLY_LOOKANDFEEL", str(tool))
    spec = importlib.util.spec_from_file_location("finish_sync", STATIC / "finish_sync.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod, cfg, log


def plasma_is(cfg, pkg):
    (cfg / "kdeglobals").write_text(f"[General]\nfont=Inter\n\n[KDE]\nLookAndFeelPackage={pkg}\nother=1\n")


def test_an_app_switching_the_finish_switches_plasma(desk):
    mod, cfg, log = desk
    plasma_is(cfg, "org.paragon.pr7os.obsidian")
    sync = mod.Sync()
    assert mod.family() == "obsidian"                         # at sign-in, Plasma's choice is the family's
    (cfg / "paragon/family-finish").write_text("aurora")       # View > Finish > AURORA in any Paragon app
    assert sync.step() == "plasma"
    assert log.read_text().split() == ["org.paragon.pr7os.aurora"] and mod.plasma() == "aurora"
    assert sync.step() == ""                                   # settled: nothing more to do


def test_picking_a_paragon_theme_in_system_settings_switches_the_apps(desk):
    mod, cfg, log = desk
    plasma_is(cfg, "org.paragon.pr7os.obsidian")
    sync = mod.Sync()
    plasma_is(cfg, "org.paragon.pr7os.aurora")                 # System Settings > Global Theme
    assert sync.step() == "family" and mod.family() == "aurora"
    assert not log.exists()                                    # Plasma was already there: nothing applied


def test_other_global_themes_leave_the_apps_alone(desk):
    mod, cfg, log = desk
    plasma_is(cfg, "org.paragon.pr7os.aurora")
    sync = mod.Sync()
    plasma_is(cfg, "org.kde.breeze.desktop")
    assert sync.step() == "" and mod.family() == "aurora"
    (cfg / "paragon/family-finish").write_text("obsidian")      # but an app's switch still brings Plasma back
    assert sync.step() == "plasma" and mod.plasma() == "obsidian"


def test_a_new_account_without_choices(desk):
    mod, cfg, log = desk
    sync = mod.Sync()                                           # no kdeglobals yet, no family file
    assert mod.family() is None and sync.step() == ""


def test_copied_settings_win_at_the_next_sign_in(desk):
    """Welcome's COPY MY SETTINGS leaves apply-at-sign-in: then the copied finish beats Plasma's old one, once."""
    mod, cfg, log = desk
    plasma_is(cfg, "org.paragon.pr7os.obsidian")               # the remote account's last session was OBSIDIAN
    (cfg / "paragon").mkdir()
    (cfg / "paragon/family-finish").write_text("aurora")       # copied from the owner
    (cfg / "paragon/apply-at-sign-in").write_text("")
    mod.Sync()
    assert log.read_text().split() == ["org.paragon.pr7os.aurora"] and mod.plasma() == "aurora"
    assert mod.family() == "aurora" and not (cfg / "paragon/apply-at-sign-in").exists()
    mod.Sync()                                                 # the sign-in after: Plasma's own choice wins again
    assert log.read_text().split() == ["org.paragon.pr7os.aurora"]


def test_the_paragon_icons_once_from_breeze(desk, tmp_path, monkeypatch):
    mod, cfg, log = desk
    (tmp_path / "icons/Paragon").mkdir(parents=True)
    monkeypatch.setattr(mod, "ICONS", str(tmp_path / "icons"))
    calls = tmp_path / "changeicons.txt"
    tool = tmp_path / "plasma-changeicons"
    tool.write_text(f'#!/bin/sh\necho "$1" >> "{calls}"\n')
    tool.chmod(0o755)
    monkeypatch.setenv("PR7OS_CHANGEICONS", str(tool))
    (cfg / "kdeglobals").write_text("[Icons]\nTheme=breeze-dark\n\n[KDE]\nLookAndFeelPackage=org.paragon.pr7os.obsidian\n")
    mod.Sync()
    assert calls.read_text().split() == ["Paragon-Dark"]              # PR7-OS's old default: switched, once
    mod.Sync()
    assert calls.read_text().split() == ["Paragon-Dark"]
    (cfg / "paragon/icons-paragon").unlink()
    (cfg / "kdeglobals").write_text("[Icons]\nTheme=Papirus\n")      # a theme you chose
    mod.Sync()
    assert calls.read_text().split() == ["Paragon-Dark"] and (cfg / "paragon/icons-paragon").exists()


def test_hidden_apps_in_favourites_become_family_apps(desk, tmp_path, monkeypatch):
    """At sign-in, each hidden KDE app in the launcher's favourites is swapped for its family app through Plasma's
    activity manager (a stand-in qdbus6 that keeps the links as the real one does), the saved order keeps its place,
    once per app: Dolphin added back later stays."""
    mod, cfg, _ = desk
    links = tmp_path / "links"
    links.write_text("applications:org.kde.dolphin.desktop :global\napplications:systemsettings.desktop :global\n"
                     "applications:firefox-esr.desktop :global\n")
    calls = tmp_path / "qdbus.log"
    qdbus = tmp_path / "qdbus6"
    qdbus.write_text(f'''#!/bin/sh
echo "$*" >> "{calls}"
case "$3" in
  *CurrentActivity) echo act-1 ;;
  *.IsResourceLinkedToActivity) grep -qxF "$5 $6" "{links}" && echo true || echo false ;;
  *.UnlinkResourceFromActivity) grep -vxF "$5 $6" "{links}" > "{links}.n"; mv "{links}.n" "{links}" ;;
  *.LinkResourceToActivity) echo "$5 $6" >> "{links}" ;;
esac
''')
    qdbus.chmod(0o755)
    monkeypatch.setattr(mod, "QDBUS", str(qdbus))
    (cfg / "kactivitymanagerd-statsrc").write_text(
        "[Favorites-org.kde.plasma.kickoff.favorites.instance-3-global]\nordering=applications:systemsettings.desktop,"
        "applications:org.kde.dolphin.desktop,applications:firefox-esr.desktop\n")
    swapped = mod.family_favourites()
    assert sorted(swapped) == [("org.kde.dolphin.desktop", "pr7-e.desktop"), ("systemsettings.desktop", "pr7-ss.desktop")]
    have = links.read_text().split("\n")
    assert "applications:pr7-e.desktop :global" in have and "applications:pr7-ss.desktop :global" in have
    assert "applications:org.kde.dolphin.desktop :global" not in have
    assert "applications:firefox-esr.desktop :global" in have                 # Firefox isn't hidden: left alone
    order = (cfg / "kactivitymanagerd-statsrc").read_text()
    assert "ordering=applications:pr7-ss.desktop,applications:pr7-e.desktop,applications:firefox-esr.desktop" in order
    links.write_text(links.read_text() + "applications:org.kde.dolphin.desktop :global\n")   # you put Dolphin back
    assert mod.family_favourites() == []                                       # done once: it stays
    assert "applications:org.kde.dolphin.desktop :global" in links.read_text()


def test_favourites_wait_for_plasma(desk, tmp_path, monkeypatch):
    mod, cfg, _ = desk
    monkeypatch.setattr(mod, "QDBUS", str(tmp_path / "missing"))
    assert mod.family_favourites() == [] and not (cfg / "paragon/favourites-family").exists()   # next sign-in again


def test_plasmas_clipboard_steps_aside_once(desk, tmp_path, monkeypatch):
    """Plasma's clipboard icon goes into the tray's hidden list (Klipper keeps running: PR7-CB reads it) through
    plasmashell's scripting, and its Meta+V popup is switched off so the key opens PR7-CB; once per account."""
    mod, cfg, _ = desk
    calls = tmp_path / "calls"
    qdbus = tmp_path / "qdbus6"
    qdbus.write_text(f'#!/bin/sh\nprintf "%s\\n--\\n" "$*" >> "{calls}"\n'
                     f'case "$3" in *evaluateScript) echo hidden ;; esac\n')
    qdbus.chmod(0o755)
    kw = tmp_path / "kwriteconfig6"
    kw.write_text(f'#!/bin/sh\necho "kwriteconfig6 $*" >> "{calls}"\n')
    kw.chmod(0o755)
    monkeypatch.setattr(mod, "QDBUS", str(qdbus))
    monkeypatch.setattr(mod, "KWRITECONFIG", str(kw))
    assert mod.clipboard_family() == "hidden"
    said = calls.read_text()
    assert "org.kde.plasmashell /PlasmaShell org.kde.PlasmaShell.evaluateScript" in said
    assert 'desktopById(t.readConfig("SystrayContainmentId"))' in said and '"org.kde.plasma.clipboard"' in said
    assert ("kwriteconfig6 --file kglobalshortcutsrc --group plasmashell --key show-on-mouse-pos "
            "none,Meta+V,Show Clipboard Items at Mouse Position") in said
    calls.write_text("")
    assert mod.clipboard_family() == "" and calls.read_text() == ""            # done once
    (cfg / "paragon/clipboard-family").unlink()
    qdbus.write_text('#!/bin/sh\necho "no tray"\n')                             # Plasma's panel not up yet
    assert mod.clipboard_family() == "" and not (cfg / "paragon/clipboard-family").exists()
