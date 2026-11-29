# Paragon PR7-OS: notes for Claude

**Paragon PR7-OS** is the owner's own desktop: **Debian 13 (trixie) with KDE Plasma** in the Paragon family look
(OBSIDIAN and AURORA, the family's colours only, Inter, the PR7 mark), with the Paragon apps that work on Linux. It's
a live ISO with the Calamares installer. The owner writes Python; explain the why of changes.

## How it's built

- **Everything visual is generated** by `pr7os/assets.py` from the family theme (`pr7os/theme.py`, PR7-IS's, and
  `widgets.py` with the PR7-OS mark: PR7's geometry, O = PR7-Q's Q without the tail, S = PR7-IS's) into a tree laid out
  like the system (`python -m pr7os.assets ROOT`): Plasma colour schemes (every role filled: KDE's blues and greens never
  show), an Aurorae window decoration (gradient thread on the active window, gradient close key), the wallpaper (light
  = AURORA, `images_dark` = OBSIDIAN), two global themes (`org.paragon.pr7os.obsidian|aurora`: defaults, the floating
  panel's `layout.js`, KSplash), the panel colours (`/usr/share/paragon/plasma-colors`, put into a copy of Breeze Dark
  by a hook: the panel and launcher stay dark in both finishes, as menus and keys do), SDDM, Plymouth, GRUB, Calamares
  branding, `/etc/xdg` defaults (OBSIDIAN). Hand-written parts (QML, Plymouth script, Calamares, grub-fonts.py) are in
  `pr7os/static/` and carry no colours of their own beyond the family's.
- **The apps** (`pr7os/apps.py`): 20 apps copied from their repositories (checked out next to this one, or
  `PR7OS_FAMILY`) to `/opt/paragon/apps/<repo>/`, one venv `/opt/paragon/venv` built in the image from the merged
  requirements (PySide6 as Essentials + Addons + Pdf: no web engine), launchers `/usr/bin/pr7-<x>`, menu entries,
  icons, `/etc/xdg/mimeapps.list` (folders PR7-E, images PR7-P, PDF PR7-R, media PR7-M, text PR7-W, archives PR7-Z).
  Left out (`LEFT_OUT`): only U (Windows setups; PR7-OS Update does its job). `App.actions`
  (id, name, args, shortcut) become menu actions; with a shortcut the entry is also copied to /usr/share/kglobalaccel
  (Plasma registers X-KDE-Shortcuts from there: PR7-Q owns Print); `App.autostart` -> /etc/xdg/autostart. Other apps'
  keys are taken in `setup_look.py`: Spectacle's kglobalaccel entry diverted away (`spectacle_keys_off`), KRunner's
  diverted and replaced by a copy without Alt+Space (`krunner_keys`; an /etc/xdg/kglobalshortcutsrc default alone
  didn't move it: 0.4.0's first boot test). The look's trigger on /usr/share/kglobalaccel re-applies both.
- **The ISO**: `live/` is a live-build configuration (`auto/config`, `package-lists/paragon.list.chroot`, hooks:
  0100 apps venv + every app imports, 0200 look (Plasma style, GRUB fonts, Plymouth), 0300 system (os-release diverted,
  ID stays debian; Calamares branding; initramfs)). The generated tree goes in as `includes.chroot_after_packages`.
  `live/build.sh` runs in `debian:trixie` (CI: docker --privileged); `tools/live_bootloader.py` themes the ISO's own
  menus (GRUB's live-theme with our fonts, isolinux colours). GRUB finds fonts by their name inside the .pf2:
  `grub-fonts.py` reads them back (SemiBold needs `-n`, or it's named "Inter Regular").
- **Packages and updates** (0.2.0): `pr7os/packages.py` builds paragon-pr7os-{look,apps,updates} (all) and -python
  (amd64; version "1+<hash of its dists>") plus `pr7os-update.json` (versions, SHA-256, sizes); `live/build.sh` builds
  the venv at /opt/paragon/venv in the container, the packages, and live-build installs them (config/packages.chroot).
  The look's postinst runs `static/setup_look.py configure` (idempotent; dpkg triggers on Plasma's lock screen, Breeze
  components and Breeze Dark re-run it); the ISO's hook 0200 re-runs it `--strict`. The updater (`static/updater/`):
  `pr7os-update [--check]` (systemd user timer daily, notify-send actions), `window.py` (PySide6), the root helper
  (pkexec, no arguments, URLs built from the repo + tag, file names checked) installs with apt-get --force-confold.
  Release assets: the packages, the manifest, `paragon-pr7os-updates.deb` (fixed name for the one-time command).
  Tests: tests/test_packages.py, tests/test_updater.py (a stand-in GitHub); CI `update-test` (debian:trixie: old
  updater installed with apt, updated by the helper).
- **paragon-pr7os-system** (0.2.1): what a desktop needs beyond Plasma as Depends (avahi + libnss-mdns, cups +
  print-manager, unattended-upgrades (`etc/apt/apt.conf.d/52paragon-auto-upgrades`), curl / wget / git / unzip / htop,
  ufw + plasma-firewall, flatpak + Discover's backend, mesa-vulkan-drivers, gamemode) and `static/system/setup_system.py`
  (postinst: the firewall once, marker /var/lib/paragon/firewall-configured; Flathub `--if-not-exists`); `pr7os-steam`
  opens Discover on Steam (Flathub) or starts it. Depends names must exist in Debian 13 (the ISO build fails otherwise:
  0.2.0's `kscreenlocker`). The look's `faces()` gives accounts with no picture / Debian's (byte-identical to a file in
  desktop-base or pixmaps) `face.png`; never a chosen one. /etc/skel/.face(.icon) belong to desktop-base: diverted
  (`skel_faces`), never shipped (dpkg refuses another package's file: 0.2.1's first build). The helper's apt-get waits for the lock (DPkg::Lock::Timeout). The updater installs any `paragon-pr7os-<word>` the
  manifest lists (`PACKAGE`; 0.2.1's fixed list skipped -system: test_packages checks every built package passes), and
  after updating paragon-pr7os-updates re-runs its new copy once (PR7OS_UPDATE_RERUN / _DONE). Go back (0.4.1): the
  helper's only accepted word `previous` installs `pr7os_update.previous(current)` (newest older release with a
  manifest, never 0.0.x; no re-run); the window's GO BACK skips the newer version. Every run first takes a Timeshift
  snapshot (`snapshot`: config written once, system only, PR7-OS's three newest kept, skipped below 5 GB or without
  Timeshift: never fatal); PR7OS_TIMESHIFT / _CONFIG / PR7OS_SNAPSHOT_ROOT in tests. CI's update-test also goes back.
- **Welcome's DRIVERS** (0.5.1): `static/welcome/pr7os-drivers-helper` (pkexec, words `state` / `install` only;
  polkit `org.paragon.pr7os.drivers`): Debian's areas on Debian's own sources (one-line and deb822), firmware + microcode,
  NVIDIA = `nvidia-detect <id>` decides the package, headers, /etc/modprobe.d/paragon-nvidia.conf (both module names),
  nvidia-suspend services, `dkms status` checked, Secure Boot: DKMS's /var/lib/dkms/mok.pub queued with `mokutil
  --import --hash-file` and an 8-digit password printed once as `MOK` (the card shows it; never logged). PR7OS_ROOT /
  PR7OS_SIMULATE for tests and CI's install_test (an lspci stand-in, apt-get -s). tests/test_drivers.py.
- **Encrypted installs** (0.5.2): `static/calamares/partition_settings.py` (hook 0300, on Debian's partition.conf; build
  stops if it didn't take): preCheckEncryption, luks2, partitionLayout /boot ext4 noEncrypt 1G + / "unknown" 100%
  (Calamares then skips luksbootkeyfile and writes crypttab "none": the initramfs asks via Plymouth). The ISO has
  cryptsetup-initramfs; the look Depends on plymouth-label and ships `etc/initramfs-tools/hooks/paragon-plymouth-fonts`
  (Bebas Neue + fonts.conf into the initramfs: Plymouth's Image.Text draws nothing without them). Boot test: hook 0300's
  init-premount `paragon-asktest` (only with paragon.asktest) asks with plymouth ask-for-password, marks ttyS0; the
  test screenshots it, types, checks the orange marks (counted at full size: on a shrunk copy they vanished and
  0.10.0-0.14.0 reported "not shown" while the prompt was themed; required again from 0.14.1) and /run/pr7os-asktest.
- **Remote desktop is xrdp** (0.10.1; KRdp's H.264 stream was refused by Remote Desktop Connection and Windows App,
  at any size): system Depends xrdp, xorgxrdp, kwin-x11 (xrdp sessions are Plasma on X11 via Xsession's
  x-session-manager); `static/welcome/pr7os-remote-helper` on / off / state (pkexec, polkit org.paragon.pr7os.remote);
  the card's TURN ON first stops KRdp for the account (`krdp_units` found by name, `krdp_off_commands`); one account
  can't run two Plasma sessions, so the card says sign out first. Boot test: TURN ON, then FreeRDP on the runner through
  QEMU's hostfwd 13389 logs in as a test user `rdptest` and kwin_x11 + plasmashell must run for it.
- **Remote account / controllers** (0.13.4): remote helper word `account` makes `<PKEXEC_UID's user>-remote`
  (useradd, chpasswd from stdin; never sudo); Welcome's REMOTE ACCOUNT asks twice (`ask_password`, tests answer) and
  writes the password to the helper's stdin (`_run(stdin=)`). `packages.RECOMMENDS` (system: steam-devices, contrib);
  STEAM card's BIG PICTURE AT SIGN-IN = ~/.config/autostart/paragon-steam-bigpicture.desktop running `pr7os-steam
  --if-installed -bigpicture`.
  0.13.12: `etc/polkit-1/rules.d/49-paragon-remote-nosleep.rules` (system): login1 suspend / hibernate / hybrid-sleep
  -> NO for users ending in -remote (their idle PowerDevil asked for the owner's password: suspend-multiple-sessions);
  tests run the rule in node with a stand-in polkit.
  0.13.13: remote helper word `settings` (Welcome's COPY MY SETTINGS): reads only WORDS (family-finish, font) and
  welcome.json's show_at_sign_in from the owner's ~/.config/paragon (O_NOFOLLOW), writes them as <user>-remote
  (`as_user`: fork + setuid; in place when not root, as in tests), Plasma's font keys with kwriteconfig6 (FONTS = welcome's),
  and `apply-at-sign-in`: finish_sync's Sync then applies the family finish to Plasma once (else Plasma's wins at
  sign-in). PR7OS_PASSWD / PR7OS_KWRITECONFIG in tests.
- **Welcome 0.14.1**: DISPLAY = `kscreen-doctor -j` (`screens`: connected + enabled, priority order; hdr / wcg keys
  only when capable) and `screen_commands` (output.NAME.mode.ID / scale / hdr / wcg); SOUND = `pactl -f json list
  sinks` + set-default-sink (system Depends pulseaudio-utils); reads through `self.query`, changes through
  `self.configure` (tests: stand-ins). BACKUPS = `backups_view` on PR7-BK's jobs.json (PR7BK_DATA in tests; warn when
  the newest failed or > STALE_DAYS). The cards sit in a QScrollArea. What's new: pr7os_update `notes` / `news` /
  `seen` (~/.config/paragon/seen-version; first run only remembers), `pr7os-update --whats-new` (autostart) starts
  `whats_new.py` only with news; the look ships usr/share/paragon/CHANGELOG.md.
- **0.14.2**: `static/system/pr7os-disk-health` (stdlib): `check` (root, pr7os-disk-health.timer in SERVICES) runs
  `smartctl -j --scan` / `-a`, `judge` (smart_status.passed, NVMe critical_warning / percentage_used >= 90 /
  media_errors, ATA 5 / 197 / 198) -> /var/lib/paragon/disk-health.json (0644); `notify` (user timer, enabled
  --global by setup_system's USER_TIMERS) tells each new problem once (~/.config/paragon/disk-health-told). Welcome:
  DRIVES (`drives_view`), SECURITY (`security_view`: /etc/ufw/ufw.conf ENABLED, apt's unattended-upgrades-stamp,
  /run/reboot-required or a newer /boot/vmlinuz; PR7OS_ROOT in tests; RESTART = org.kde.Shutdown logoutAndReboot),
  PHONE (`kdeconnect-cli -a --name-only`, kdeconnect-app), NIGHT LIGHT (kwinrc [NightColor] via kwriteconfig6 --notify
  + KWin reconfigure; names from KWin 6.3's nightlightsettings.kcfg). Firewall: KDE Connect 1714-1764 from
  HOME_NETWORKS only (`phone_link`, marker phone-link-home; deletes the old from-anywhere rules; retried by
  pr7os-remote-desktop-firewall.service, whose Conditions are |-ORed). System Depends + smartmontools, kdeconnect.
- **0.14.3**: remote helper `state` = on / starting (enabled, not active yet) / failed / off; Welcome's REMOTE
  DESKTOP card shows each and `recheck_remote` (QTimer 5 s, skipped while a TURN ON / OFF runs) follows xrdp: with
  autologin Welcome opened before xrdp was active and said "Off" for good (the owner's report; xrdp was fine).
- **0.14.4**: icons: `setup_look.icon_theme` builds /usr/share/icons/Paragon and Paragon-Dark from breeze / breeze-dark
  (lo_icons.svg recolours SVG text; unchanged files and Breeze's links are symlinks; `.paragon-from` stamp = Breeze's
  index.theme time + size + recipe; look triggers on /usr/share/icons/breeze*); plasma_settings' [Icons] Theme =
  Paragon(-Dark); finish_sync's `paragon_icons` switches an account once (marker icons-paragon) only from breeze /
  breeze-dark / unset, through plasma-changeicons. tests/data/breeze: three real Breeze icons (LGPL). Sound in xrdp
  sessions: system Depends pipewire-module-xrdp. REMOTE FROM ANYWHERE: `static/welcome/pr7os-anywhere-helper` (install:
  Tailscale's key from pkgs.tailscale.com/stable/debian/<codename>.noarmor.gpg, our own source line, apt install
  tailscale tailscale-archive-keyring, tailscaled, `tailscale set --operator=<user>`, ufw 3389 in on tailscale0;
  state: `tailscale status --json`), polkit org.paragon.pr7os.anywhere; Welcome runs `tailscale up` as the operator
  and opens the printed login URL (`login_url`). PR7-E 1.4.9: `places.windows_drives` (~/thinclient_drives).
- **0.14.5, the family everywhere**: `setup_look.HIDE` (KDE's duplicates -> the family app) = entries diverted, a copy
  with NoDisplay=true (`hidden_entry`; menus and KRunner skip it; programs stay). /etc/xdg/kdeglobals [General]
  `assets.DEFAULT_APPS` (TerminalService pr7-tm.desktop: KIO's terminal launcher adds `-e` and sets the folder, PR7-TM
  0.1.1 takes both; BrowserApplication firefox-esr); `apps.WEB` -> Firefox in mimeapps. Style B keys: `assets.key_frame`
  -> usr/share/paragon/key-frame.png, `static/key_icons.py` (venv) draws every shown non-family app's icon duotone
  (greys onyx..pearl, colours red..orange) on it into <Paragon themes>/apps/paragon-keys (Scalable 8-512, in index.theme)
  and removes the theme's own same-named copies; `.stamp` skips unchanged ones. The look's trigger on
  /usr/share/applications runs `setup_look.py triggered $2` -> the light `menus` pass (hide, LibreOffice names, keys; no
  initramfs); Flatpak entries: `pr7os-app-icons.path` (system package). Don't redraw family apps (`key_icons.OURS`).
- **0.14.6, PR7-SS / PR7-SW** (in this repo, like Welcome: Linux-only parts of PR7-OS, system package): `static/ui/
  paragon_ui.py` (the mock-ups' kit: AppWindow sidebar + pages, Card / Switch / Slider / Meter / SignalBars / Dot / Chip,
  `background()` = thread + queued signal, `SYNC` in tests; pr7os/theme.py ships beside it as ui/theme.py; finish
  followed every 2 s). PR7-SS = `static/settings/settings.py` (pages) + `ss_core.py` (no Qt: kscreen-doctor -j and
  display_args / restore_args / snap_beside, pactl + parec peaks, nmcli -t `split_terse`, rfkill, bluetoothctl,
  powerprofilesctl, powerdevilrc [AC][Display|SuspendAndShutdown], kscreenlockerrc, /etc/passwd); imports welcome.py
  for finish / font / night light / remote / Tailscale / backups / drives (Remote access runs Welcome's steps); reads
  `query`, changes `configure`. PR7-SW = `static/software/software.py` + `sw_core.py` (no Qt: our DEP-11 reader for
  /var/lib/swcatalog/yaml (no YAML library in the venv), Flathub appstream.xml.gz, `merge` by id, cache pickle by file
  stamps, search, installed (dpkg-query, flatpak list), updates (apt list --upgradable, flatpak remote-ls), apt history,
  `family_for`), `pr7os-software-helper` (pkexec: install / remove (apt-get -s first, PROTECTED refused) / upgrade
  (snapshot) / refresh). Jobs one at a time (`Window.runner` in tests). Icons 7SS / 7SW / 7OS by assets. HIDE has
  systemsettings / discover. CI: both `--selftest`s, PR7-SW on Debian's real DEP-11, the helper simulated.
- **0.14.8**: `setup_look.AUTOSTART_OFF` (Discover's notifier: diverted, a Hidden=true copy; light pass on its trigger);
  `pr7os-update --check` -> `check_others` (`pr7os_update.other_updates`: apt list --upgradable + flatpak remote-ls,
  told once per new set in ~/.config/paragon/updates-told, UPDATE starts `pr7-sw updates`). finish_sync's
  `family_favourites`: KAMD's ResourcesLinking over qdbus6 (`service path interface.method` as ONE word), agent
  org.kde.plasma.favorites.applications, :global + the current activity; HIDE's ids swapped once each (favourites-family)
  and kactivitymanagerd-statsrc's ordering= rewritten in place. PR7-SS DEFAULT APPS: ss_core `DEFAULT_GROUPS`,
  `installed_entries` (NoDisplay helpers out, X-Paragon-Instead in), `default_for` (mimeapps.list files in Plasma's
  order), `set_default` (your mimeapps.list, other lines kept) + kbuildsycoca6; browser / terminal in kdeglobals.
- **0.14.9**: Welcome = first-run cards only (FINISH, FONT, KEYS, SSH, REMOTE DESKTOP, DRIVERS, STEAM, BACKUPS, ALL
  SETTINGS -> pr7-ss, UPDATES; the boot test presses INTER / BEBAS NEUE / BACK UP TO A DRIVE / TURN ON / REMOTE
  DESKTOP/TURN ON, all kept); its functions stay (PR7-SS imports them); SECURITY on PR7-SS's Updates page, PHONE on its
  Bluetooth page. PR7-SW: ODRS (`sw_core.ODRS`; API read from GNOME/odrs-web's views_api.py: GET ratings = {app_id:
  {total, star0..5}}, POST fetch needs app_id / locale / distro / version / limit, no user_hash = anonymous, review
  rating 0-100), `ratings` cached a day in <cache>/ratings.json, `stars`, `reviews`; `Window(http=)` (tests stand in;
  never the network); App.notes = Flathub's newest release description (CACHE_VERSION 3). CI reads ODRS for real.
- **0.14.11**: Plasma's clipboard (Klipper, inside plasmashell) must keep running (PR7-CB's Linux source): its tray icon
  -> the systray containment's General/hiddenItems (layout.js via desktopById(SystrayContainmentId); existing accounts
  once by finish_sync `clipboard_family` = plasmashell evaluateScript, marker clipboard-family); Meta+V: [plasmashell]
  show-on-mouse-pos=none (SHORTCUT_DEFAULTS; kwriteconfig6 once, effective from the next sign-in), PR7-CB's action
  X-KDE-Shortcuts=Ctrl+`,Meta+V.
- **Remote desktop signed out / awake** (0.11.1): TURN ON runs `welcome.network_for_everyone` in the session (nmcli:
  active Wi-Fi / Ethernet -> connection.permissions "", an agent-owned Wi-Fi psk read with -s and stored with
  psk-flags 0); `static/system/pr7os-remote-awake` (+ .service, enabled by setup_system) holds `systemd-inhibit
  --what=sleep:idle` while `ss` shows established connections to 22 / 3389 (PR7OS_SS in tests).
- **Remote desktop's firewall** (0.6.1): `setup_system.remote_desktop` adds ufw 3389/tcp from
  10/8, 172.16/12, 192.168/16 once (marker /var/lib/paragon/remote-desktop-allowed; never from anywhere), and at
  start-up `pr7os-remote-desktop-firewall.service` until all three are in (a build chroot / container can't: ufw initcaps).
- **Flatpak NVIDIA libraries** (0.6.2): `static/system/pr7os-flatpak-gl` + .service (system package; setup_system
  enables it): /sys/module/{nvidia,nvidia_current}/version -> org.freedesktop.Platform.GL.nvidia-<dashes>; flatpak
  update (Flatpak picks it), else install it by name; stamp /var/lib/paragon/flatpak-gl-nvidia. PR7OS_SYSTEMCTL in tests.
- **The login screen on Wayland** (0.13.2): `etc/sddm.conf.d/20-paragon-wayland.conf` (assets: DisplayServer=wayland,
  kwin_wayland --drm --no-lockscreen --no-global-shortcuts --locale1); `static/system/pr7os-greeter-check` (+ .service
  after sddm, enabled by setup_system): no greeter (3 checks running) or desktop session within 90 s -> writes
  90-paragon-x11-fallback.conf (DisplayServer=x11; the marker) and restarts sddm, once. xserver-xorg-input-libinput stays
  a Depends for that fallback and for xrdp.
- **LibreOffice** (0.13.5): the system package Depends on libreoffice-writer/-calc/-impress/-kf6/-style-breeze; the look
  ships `usr/lib/libreoffice/share/registry/paragon.xcd` (assets.libreoffice_settings: Office.Writer/DefaultFont = Inter,
  Office.Chart/DefaultColor/Series = LO_CHART; names from LibreOffice 25.2's officecfg schema) and the splash art;
  setup_look.libreoffice_look diverts program/intro*.png and /etc/libreoffice/sofficerc (rebuilt from the original with
  LO_PROGRESS), libreoffice_back undoes; the look's trigger watches /usr/lib/libreoffice/program and /etc/libreoffice.
  CI: install_test runs tools/lo_check.py (python3-uno: LibreOffice's own configuration read back).
  0.13.6: `static/lo_icons.py` (venv Pillow) recolours the four images_breeze*.zip found in /usr/{share,lib}/libreoffice/
  share/config (setup_look.libreoffice_icons: diverted, redone only when the original is newer; links skipped), SymbolStyle
  stays "auto" (Breeze / Breeze Dark follow the finish); libreoffice_menu diverts libreoffice-{writer,calc,impress,
  startcenter}.desktop with Icon= our assets icons; Office.Common/Help/StartCenter colours = assets.LO_START.
  0.13.7, Paragon Office: paragon.xcd also sets Setup/Product/ooName = LO_PRODUCT and the factories'
  ooSetupFactoryUIName (LO_FACTORIES: titles "… — Paragon Office PR7-WD"; in paragon-<module>.xcd, one per module
  with a dependency on its writer / calc / impress.xcd, which replaces the factory nodes whole) and AppBackground Light / Dark in
  COLOR_SCHEME_LIBREOFFICE_AUTOMATIC (LO_BACKGROUND; a bitmap there needs LibreOffice's experimental UI theme with a
  full scheme, not used). `setup_look.menu_entry` rewrites the [Desktop Entry] group only (Name PR7-WD/SH/SL/OF, no
  translated names); `assets.libreoffice_icon(letters)` draws "7WD" etc. from `widgets.LETTERS`.
  0.13.8 tried a texture behind PR7-WD's page (LibreOffice's theme switch + a gallery bitmap, Writer only, tiled from
  each repaint's corner); the owner didn't like the grain and 0.13.9 went back to the colour (`libreoffice_leftovers`
  removes its gallery files). Don't offer the picture again: the colour is the choice.
  0.13.11: `pr7os/office_templates.py` (no Qt) writes the ODF templates (letter, report .ott, budget .ots, slides .otp;
  zip with `mimetype` stored first) to LO_TEMPLATES/Paragon; paragon.xcd adds file://LO_TEMPLATES to
  Office.Paths/Paths/Template/InternalPaths (a folder in a template path = a group in the template picker) and
  Common/Misc/ShowTipOfTheDay = false. Impress: a master's background is its "<master>-background" presentation style.
  lo_check opens each template (AsTemplate) and checks Heading 1 / the budget's header and sums / the master.
  0.13.13: new documents start from office_templates.DEFAULTS (document.ott / sheet.ots / presentation.otp in
  LO_DEFAULTS) via paragon-<module>.xcd's ooSetupFactoryTemplateFile; every template file gets TEMPLATE_TIME (a document
  made from a newer template is offered a styles update); lo_check opens private:factory/s{writer,calc,impress}.
  Check locally: this container has LibreOffice 24.2 (`soffice --convert-to pdf`; its schema lacks 25.2's Light/Dark).
- **The lock screen** is Plasma's shell package (org.kde.plasma.desktop/contents/lockscreen), not the global theme,
  and its QML unlocks the session: `pr7os/static/lockscreen.py` (run by hook 0200) only restyles it with anchored edits
  (ParagonClock instead of Breeze's Clock; the password field's / unlock key's backgrounds; UserDelegate's gradient
  ring; MainBlock.qml's `import QtQuick 2.2` raised to 2.15, or Gradient.orientation fails the file), checks all
  of them before writing, diverts the files. `tests/data/plasma-6.3.6` holds Plasma's own files for
  the tests; on a Plasma upgrade, refresh them and re-check the anchors. The boot test locks (Meta+L) and unlocks.
- **CI** (`.github/workflows/build.yml`): tests, update-test, then **packages** on every push: `live/packages.sh`
  (venv + the five .debs, debian:trixie) and `live/install_test.sh` (all five installed with apt into a clean Debian 13,
  then the look / firewall / Flathub / every app import checked); a new non-x.y.0 `__version__` is published from there
  (packages + manifest, no ISO; the notes link the newest release that has one). The **iso** job runs only for x.y.0
  versions, `v*` tags or Run workflow with "iso": `live/build.sh` (calls packages.sh), `tools/boot_test.py` boots it in
  QEMU/KVM (UEFI: boot menu, splash, desktop; direct kernel with `live-config.noautologin`: login screen, password
  "live", desktop, lock / unlock, firewall, Flathub, avahi, Print -> PR7-Q (running from autostart, the screen changes),
  every app started in the session with `in_session` (runuser + the user's Wayland / bus env; alive and a window:
  `apps.png`, `apps.txt` with failures' logs)) and pushes the screenshots to the **ci-boot-screens** branch
  (CI only; fetch it to look: release downloads are blocked from the session). An x.y.0 is published by the iso job
  with its ISO (split into parts over 2 GB); a hand-started ISO of a released version is added to that release.
  **0.0.x versions never publish**.
- This session can't reach deb.debian.org: the ISO is only built in CI. Locally: the assets, the login screen
  (`tools/login_preview.py` renders Main.qml with stand-ins for SDDM), the apps starting, the live menus' theming.

## The look (family rules)

- Colours: the family's only (hues ~318 -> 0 -> 42 deg, pearl and onyx greys); tests check every colour in every
  generated file and sample the pictures. **Font: Bebas Neue everywhere on PR7-OS** (the owner's choice, 0.3.1:
  capitals only, one weight; `assets.UI_FONT`, Plasma's fonts a size up), except the login password field and GRUB's
  command line (Inter) and terminals (fixed-width). The apps keep asking for Inter: PR7-OS packages them without it and
  their launchers set FONTCONFIG_FILE=/etc/paragon/fonts-apps.conf (`apps.FONTS_APPS`: Inter rejected, aliased to
  Bebas Neue); the launcher skips that when ~/.config/paragon/font says inter (Welcome's FONT, which also writes
  Plasma's font keys with kwriteconfig6; login / boot stay Bebas Neue). Mock-up: `tools/mockup.py` (docs/mockup).

## Rules

- Behaviour questions: do what Debian and KDE Plasma do; the look is the family's.
- Tests: `python -m pytest` (offscreen). Never the real settings or system.
- Releases: bump `__version__` in `pr7os/__init__.py` and add a `## x.y.z` section to CHANGELOG.md, then push: CI
  publishes once the packages installed cleanly in Debian 13 (x.y.0 versions: once the ISO built and booted).
- **ISOs only when the owner asks** (the owner's rule, repeated): every release is a package-only x.y.z (z > 0), out in
  ~10 minutes; an x.y.0 (which builds and boot-tests an ISO, ~1 hour) only on request or for a new install image. If
  a change can only be proven by the boot test, say so and let the owner decide.
