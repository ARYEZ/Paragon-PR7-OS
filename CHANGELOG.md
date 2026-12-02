# Changelog

## 0.14.15

- **Paragon Photo keeps its own icon.** PR7-OS puts other apps' icons on the family key, but family apps keep theirs;
  Paragon Photo's icon (io.github.aryez.paragonphoto) wasn't recognised as the family's. Its key is removed again.

## 0.14.14

- **PR7-E 1.4.11: bookmarks as in GNOME Files.** Drag folders (your NAS shares under /mnt/nas, say) onto the sidebar
  and drop them on the **New bookmark** row; drag bookmarks up or down to reorder; right-click folders > **Add to
  Bookmarks**.

## 0.14.13

- **LibreOffice 26.8**: the area round the page is the family's again (AURORA's pink pearl, OBSIDIAN's deep wine).
  26.8 keeps it in a light and a dark colour scheme instead of one automatic one; PR7-OS now sets both layouts.

## 0.14.12

- **PR7-IS leaves network shares out of its index** (a NAS mounted over NFS or SMB), as Everything does: indexing one
  would walk the whole server. Your own drives and home folder are indexed as before.
- The newest family apps: PR7-P 0.3.4, PR7-E 1.4.10 (their "Edit in Paragon Photo" items appear only once Paragon
  Photo is installed) and PR7-IS 0.4.1.

## 0.14.11

- **Plasma's clipboard steps aside for PR7-CB.** Its tray icon moves into the tray's hidden list (under the arrow),
  and Meta+V (Windows' Win+V) opens PR7-CB instead of Plasma's clipboard menu (Ctrl+` still works). Plasma's clipboard
  keeps running out of sight: PR7-CB reads its history from it (on Wayland only Plasma may watch the clipboard).
  Your account switches once at sign-in; Meta+V moves from the sign-in after that.

## 0.14.10

- PR7-SW finds the stars of apps the review server keeps under an older name (Firefox's are under firefox.desktop, not
  org.mozilla.firefox), so long-lived apps show their ratings too.

## 0.14.9

- **Welcome is a first-run guide again.** Finish, font, keys, SSH, remote desktop, drivers, Steam, backups and
  updates, plus ALL SETTINGS (PR7-SS). Display, night light, sound, phone, drives, security, printers and remote access
  from anywhere live in PR7-SS only now: one place for each setting. PR7-SS gained SECURITY (on its Updates page, with
  RESTART when an update needs one) and PHONE (on its Bluetooth page).
- **Stars and reviews in PR7-SW**, from the review server GNOME Software uses (ODRS): stars on every app, the best
  reviews on an app's page, read anonymously (PR7-SW sends no identifier). The Updates list says what a Flathub update
  brings (its release notes).

## 0.14.8

- **One update notice.** Discover's update notifier no longer starts at sign-in; PR7-OS's daily check now also counts
  Debian's and Flathub's updates and tells you once per new set (UPDATE opens PR7-SW's Updates page).
- **Your launcher's favourites follow the family.** Hidden KDE apps in your favourites (Dolphin, System Settings,
  Konsole …) become their family apps (PR7-E, PR7-SS, PR7-TM …) in the same place, once: one you add back yourself stays.
- **DEFAULT APPS in PR7-SS.** What opens web links, email, folders, text, pictures, music, video, PDFs and archives,
  and which terminal Plasma uses: every installed app that can, the family's first. Your choice wins over PR7-OS's.

## 0.14.7

- PR7-SW fetches Flathub's catalogue itself (once a day, and with CHECK NOW): Discover used to, and with it out of
  the menu Flathub's apps didn't show. No password: Flatpak lets you refresh its catalogues.

## 0.14.6

- **PR7-SS, the family's settings.** Display (your screens as they sit: drag to arrange, resolution, refresh rate,
  size, rotation, HDR, main screen; changes undo themselves after 15 s unless you keep them; night light with its
  warmth), Sound (outputs and microphone with volume and live level bars), Network (Wi-Fi, cable, hotspot, airplane
  mode, what the firewall lets in, Tailscale), Bluetooth (pair, connect, battery), Power (power mode, screen off,
  sleep, the power button), Users (accounts, lock the screen after, sign-in), Updates, and the Paragon pages:
  Appearance (finish and font), Remote access (SSH, remote desktop and its account, from anywhere), Backups and drives.
  Plasma's own pages (keyboard, mouse, shortcuts, language, time, printers, accessibility) open from its MORE list.
- **PR7-SW, the family's software centre.** Debian's packages and Flathub's apps in one list, every icon on the family
  key: Explore, categories, search, Installed, and an app's page (Debian 13 or Flathub, what each gives, screenshots,
  and the family app that already does the same job). Updates puts PR7-OS, Debian and Flathub in one list with UPDATE
  ALL (a snapshot first). Removing something that would take PR7-OS or the desktop with it is refused.
- System Settings and Discover are out of the menu (PR7-SS and PR7-SW do their jobs); Steam's page opens in PR7-SW.

## 0.14.5

- **The family's apps everywhere.** KDE's own file manager, editors, viewers, players, terminal, system monitor, disk
  usage and search (Dolphin, Kate, KWrite, Okular, Gwenview, Elisa, Dragon Player, Ark, Spectacle, Konsole, System
  Monitor, Filelight, KFind) are out of the menu and search: PR7-E, W, R, P, M, Z, Q, TM, SM, DU and IS do their jobs.
  They're hidden, not removed, so anything that calls them still works, and they stay hidden when Debian updates them.
- **PR7-TM is Plasma's terminal**: Run in terminal, Open Terminal Here and apps that need a terminal open PR7-TM (in the
  right folder; a program run that way stays on screen when it ends, R runs it again).
- **Firefox is the browser**: web links and web pages open in Firefox; Konqueror is out of the menu. PR7-W is still
  offered for .html files under Open with.
- **Every other app's icon on the family key**: System Settings, Discover, Firefox and any app you install (Debian or
  Flatpak) are drawn the way the family's are: their own picture in pearl and the family red and orange, on the black
  key with the gradient rim.

## 0.14.4

- **Every icon in the family's colours.** Plasma's icons (Breeze) are recoloured on the PC into two new icon themes,
  Paragon (AURORA) and Paragon Dark (OBSIDIAN): blues become the family red, greens and yellows orange, cyans and
  purples pink, greys stay, so Konqueror, Discover and the rest match. Icons with nothing to change are Breeze's own
  (no second copy). When Debian updates Breeze, they're made again. Your account switches to them once at sign-in,
  unless you'd chosen an icon theme of your own.
- **Sound in remote desktop sessions**: what plays in a remote session from Windows now plays on Windows
  (pipewire-module-xrdp).
- **REMOTE FROM ANYWHERE in Welcome**: SET UP installs Tailscale (a private, encrypted link between your own computers,
  from Tailscale's own signed packages), SIGN IN opens its page in your browser, and the card then shows the name to
  use in Remote Desktop Connection from anywhere. Remote desktop is let in over Tailscale's link only; nothing is
  opened to the internet. Windows needs Tailscale too, signed in with the same account.
- PR7-E 1.4.9 shows **WINDOWS DRIVES** in its sidebar during a remote session (the drives Windows shares into it).

## 0.14.3

- **Welcome no longer says remote desktop is off right after a restart.** Remote desktop was on all along (switched
  on, running, and taking connections), but Welcome opens as you sign in, often a moment before the remote desktop
  server is up, and it looked only once. The card now says "starting" while it starts, follows it every few seconds
  while Welcome is open, and says so plainly if it ever fails to start.

## 0.14.2

- **Drive health warnings.** Every drive's own health report (SMART) is checked daily. When one says it's failing,
  or is wearing out (sectors moved aside or unreadable, media errors, 90% of an SSD's rated life used), you get a
  notification once for that problem, and Welcome's new DRIVES card says it in orange, while there's still time to
  copy your files off.
- **PHONE in Welcome** (KDE Connect, installed now): pair your phone to send files both ways, see its notifications
  here, and use it as a remote for the TV. Its network ports are open to home networks only now (before, PR7-OS's
  firewall let them in from anywhere; those two rules are replaced on your PC once).
- **SECURITY in Welcome**: whether the firewall is on, when Debian's automatic security updates last ran, and a
  RESTART key when an update (a new kernel) needs one.
- **NIGHT LIGHT in Welcome**: Plasma's own night light, on or off, from sunset or a set hour, in a warm 3500 K.

## 0.14.1

- **DISPLAY in Welcome**: what your screen runs at (for example "HDMI-A-2: 1920 × 1080 at 60 Hz, text at 100%"),
  and what it could do. SHARPEST PICTURE picks its highest resolution at its fastest refresh (4K at 60 Hz rather than
  30), TEXT sets the scaling, and HDR appears when the screen and driver can do it. These are Plasma's own display
  settings (`kscreen-doctor`), the same ones System Settings writes.
- **SOUND in Welcome**: choose where sound plays (the TV, speakers, headphones).
- **BACKUPS in Welcome** now says when the last backup ran and whether it worked, and warns in orange when one
  failed or none has run for more than three days (a drive unplugged, the PC off at 03:00). Its key opens PR7-BK.
- **What's new**: after PR7-OS Update installs a version, its notes show once at your next sign-in (or with the
  update window's WHAT'S NEW key).
- Welcome's cards now scroll, so it fits smaller screens.

## 0.14.0

- **A new install image (ISO).** The newest one was 0.10.0; this one installs everything since: remote desktop
  through xrdp with its own account, the stay-awake and no-sleep rules for it, the login screen on Wayland (and its
  keyboard fix), Paragon Office (PR7-WD, PR7-SH, PR7-SL, PR7-OF) with its templates and family defaults, and the
  smooth thread along the active window's top.
- The boot test signs its remote desktop user out before the sleep check and requires remote desktop's stay-awake
  hold to let go (it checks every 30 s); last time the check ran while the hold was still on.

## 0.13.13

- **New documents start in the family look.** File > New in PR7-WD, PR7-SH and PR7-SL now starts from Paragon's own
  blank templates: Inter, red headings, the budget's cell styles in PR7-SH, the dark slide master in PR7-SL. (Before,
  only the templates in File > New > Templates had them.) All the templates keep one fixed file date, so documents
  made from them aren't asked to "update styles" after every PR7-OS update.
- **COPY MY SETTINGS** on Welcome's REMOTE DESKTOP card: your finish (OBSIDIAN / AURORA), font (Bebas Neue / Inter)
  and whether Welcome opens at sign-in go to your remote account (`<you>-remote`), which starts with PR7-OS's
  defaults. Its next sign-in uses them. Only those known choices are read from your files, and they're written as
  the remote account itself.

## 0.13.12

- **No more password prompt after the remote desktop's lock screen.** When the remote session (`<you>-remote`) sat
  idle, Plasma tried to put the PC to sleep; with your own session also signed in, Linux asks for an administrator's
  password for that, so "Authentication is required to suspend the system while other users are logged in" waited
  behind the lock screen. A system rule now says remote accounts never put the PC to sleep (it would cut the remote
  connection anyway), so Plasma doesn't try. Your own account sleeps the PC as before.

## 0.13.11

- **Paragon Office's templates**, in File > New > Templates as the "Paragon" group: a letter and a report for PR7-WD,
  a budget sheet for PR7-SH and a slide master for PR7-SL. In Inter with the family's colours: red headings and rules,
  an onyx header row in the budget (Difference and Total work themselves out, negatives in red), dark slides with the
  family gradient as a thin bar at the foot. The letter and report have click-to-fill fields and today's date.
- **No Tip of the Day box** when LibreOffice starts.
- (The Save / Open dialogs are already Plasma's own, in the family colours: nothing to change there.)
- CI opens each template in LibreOffice and checks its styles, the budget's sums and the slides' master.

## 0.13.10

- **The line along the top of every active window** is one smooth red-to-orange gradient again. It showed as a dashed
  red / orange line because Plasma repeated the 8-pixel top piece of the window frame, gradient and all, across the
  window; the frame now tells Plasma to stretch its edges instead (`hint-stretch-borders`).

## 0.13.9

- **PR7-WD back to 0.13.7's look**: the solid deep wine around the page on OBSIDIAN and pink pearl on AURORA. 0.13.8's
  grain is gone, and with it LibreOffice's theme switch, the `pr7os-office` launcher and the `breeze_dark` icon theme:
  LibreOffice starts from the menu exactly as in 0.13.7.
- The two texture pictures 0.13.8 copied into LibreOffice's backgrounds folder are removed by the update.

## 0.13.8

- **PR7-WD's texture behind the page**: a fine wine-and-onyx grain on OBSIDIAN, a pink-pearl grain on AURORA, in place
  of the flat colour. LibreOffice can only show a picture there in Writer, and it restarts the picture at every strip
  it repaints, so the texture is fine grain where those restarts can't show (the desktop wallpaper itself would tear
  into strips while scrolling). PR7-SH and PR7-SL keep 0.13.7's colours.
- It needs LibreOffice's theme switch, which PR7-OS now turns on with a theme of its own, "Paragon": colours it doesn't
  set come from Plasma's, disabled text is the family's dim colour, and a small hidden icon theme makes LibreOffice's
  name for Breeze Dark ("breeze_dark") lead to Debian's (`breeze-dark`), so its Qt icons stay right on OBSIDIAN.
- The menu entries start LibreOffice through `pr7os-office`, which tells it the family's finish, so the texture
  matches it. A finish switch shows in PR7-WD the next time LibreOffice starts.
- CI asks LibreOffice for the theme, the picture's name and where that name leads for AURORA.

## 0.13.7

- **Paragon Office**: LibreOffice is now PR7-WD (documents, Writer), PR7-SH (sheets, Calc), PR7-SL (slides, Impress)
  and PR7-OF (the suite's start centre). Their menu entries carry the new names and family icons ("7WD", "7SH", "7SL",
  "7OF", drawn like every family app's), and so does the taskbar, which takes a window's icon from its entry. Window
  titles read "Untitled 1 — Paragon Office PR7-WD". The splash says "Paragon Office · based on LibreOffice".
- **The area round the page** is no longer the purple-grey LibreOffice works out from Plasma's colours: a deep wine
  on OBSIDIAN and a pink pearl on AURORA, switching with the finish.
- CI asks LibreOffice itself for the names and the background, and checks the menu entries are valid.

## 0.13.6

- **LibreOffice's icons in the family's colours**: its Breeze icon sets (light and dark: LibreOffice picks them by
  itself on Plasma, the dark one on OBSIDIAN) are recoloured on the PC: blues, greens, cyans, yellows and purples move
  into pink / red / orange with their lightness kept, greys stay. LibreOffice's own sets are set aside, and when Debian
  updates them the recolouring runs again.
- **The start page**: its recent-documents area in onyx with pearl text.
- **The menu**: Writer, Calc, Impress and the start centre with Paragon icons.
- CI recolours them in a clean Debian 13, checks a sample of the icons pixel by pixel, and asks LibreOffice itself for
  the start page's colours.

## 0.13.5

- **LibreOffice for everyone, in the family look** (Writer, Calc, Impress): its KDE integration draws menus, toolbars,
  dialogs and the sidebar with Plasma's style, so they take PR7-OS's colours and follow OBSIDIAN / AURORA; new
  documents start in Inter (Bebas Neue has capitals only: no good for text); charts start in the family's colours
  (LibreOffice's own include blue and green); a Paragon splash, and its progress bar in the family's orange on onyx.
  Its settings are a system layer (paragon.xcd: your own choices in LibreOffice still win); its splash pictures and
  sofficerc are set aside and come back if the look is removed. CI asks LibreOffice itself for the settings.
- Next: a Paragon icon set for LibreOffice, its start page and the menu icons.

## 0.13.4

- **Game controllers for Steam**: the system package recommends Debian's steam-devices, Valve's access rules that let
  Steam (from Flathub, which can't add them itself) see Xbox, PlayStation and Steam controllers. Installed where
  Debian's contrib area is on (DRIVERS turns it on), skipped where it isn't.
- **Steam Big Picture at sign-in**: a switch on Welcome's STEAM card; Steam starts in its TV and controller mode when
  you sign in (nothing happens if Steam isn't installed: no Discover at every sign-in).
- **Remote desktop while signed in at the PC**: REMOTE DESKTOP's new REMOTE ACCOUNT key makes `<you>-remote`, an account
  of its own for Windows (Plasma can't run one account twice; two accounts run side by side). Its password goes to the
  helper through a pipe, never on a command line; it gets no administrator rights. Pressing it again sets a new password.

## 0.13.3

- **KRdp can't take remote desktop's port back**: after a restart, KRdp (Plasma's own remote desktop, which Windows
  can't use) started again with the desktop from its start-at-login entry, held port 3389, and xrdp failed: Windows
  then got KRdp's "authentication error". TURN ON now also removes KRdp's start-at-login entries in your autostart
  folder, and turning xrdp on checks who listens on 3389: if it's not xrdp, the card says which program it is.

## 0.13.2

- **The login screen runs on Wayland** (KWin, as KDE recommends for Plasma 6): the same input stack as the desktop, so
  no X server and no X input driver behind it to go missing (0.10.1's locked-out keyboard).
- **A safety net**: pr7os-greeter-check runs after the login screen starts; if neither a login screen nor a desktop
  session appears within 90 seconds, it switches the login screen back to X11 once (it works there now: 0.12.1's input
  driver) and restarts it. Delete /etc/sddm.conf.d/90-paragon-x11-fallback.conf to try Wayland again.
- Takes effect at the next restart.

## 0.13.1

- No changes for installed PCs (the same packages as 0.12.1). The version moves past 0.13.0 so that later pushes are
  package-only releases: an x.y.0 version builds an ISO on every push, and ISOs are made only when asked for.

## 0.13.0

A new ISO with the login screen's input driver (0.12.1), remote desktop through xrdp, the network made the PC's on
TURN ON, and awake while connected. Its boot test checks the live user signs in at the login screen again, and the RDP
login, Welcome's keys, sleep / wake and every app as before.

## 0.12.1

- **The login screen's keyboard and mouse**: the login screen (SDDM) runs on an X server, and that server had no input
  driver ("No input driver specified, ignoring this device" for the keyboard, the mouse and the tablet): the login
  screen ignored them, so nobody could sign in at the PC itself. 0.12.0's boot test found it (its saved X server log).
  The system package now depends on xserver-xorg-input-libinput, and the ISO carries it.

## 0.12.0

A new ISO with remote desktop through xrdp, the network made the PC's on TURN ON, and awake while connected (0.10.1,
0.11.1). 0.11.0's boot test proved remote desktop (TURN ON from Welcome, then a real RDP client logged in as a user of
its own and got a Plasma session), but the live user's own login never happened: the password typed at the login
screen didn't reach it (no attempt in SDDM's log), as if the key presses were lost. The test now checks the login took
(SDDM's LoginSucceeded or a logind session), tries once more if it didn't, and keeps SDDM's and the X server's logs.

## 0.11.1

- **Remote desktop works signed out**: Plasma keeps a network for the account that set it up (the Wi-Fi password in its
  wallet), so a signed-out PC dropped off the network and Windows couldn't reach it. Welcome's REMOTE DESKTOP TURN ON
  now makes each active network the PC's (every account, and the login screen): a Wi-Fi password kept in your wallet is
  stored for the system instead (NetworkManager's own root-only file), and the card says which networks changed.
- **Awake while you're connected**: pr7os-remote-awake.service keeps the PC from sleeping while anyone is connected over
  SSH (port 22) or remote desktop (3389), and lets go when the last connection closes. Typing in an SSH session or a
  remote desktop doesn't count as using the PC, so Plasma put it to sleep mid-session.

## 0.11.0

A new ISO with remote desktop through xrdp (0.10.1). Its boot test turns REMOTE DESKTOP on from Welcome (Plasma's
password dialog), then a real RDP client (FreeRDP, on the test machine, through the virtual network: a home network to
the firewall) logs in to it as a user of its own, and a Plasma session must start for that user.

## 0.10.1

- **Remote desktop through xrdp**: Plasma's KRdp sent a video stream (H.264) that both of Microsoft's clients refused
  (Remote Desktop Connection: protocol error 0xd06; Windows App: "Invalid packet format"), at 4K and at 1080p alike.
  PR7-OS now uses xrdp, the remote desktop server Windows' own client works with: Welcome's REMOTE DESKTOP card turns
  it on and off (your password once); Windows logs in with your PR7-OS user name and password and gets a Plasma
  session of its own, so sign out on the PC first (one account can't run two desktops at once). Turning it on stops
  KRdp for your account (both want port 3389). The firewall still lets 3389 in from home networks only.
- Welcome's `--press` takes "CARD/KEY" (SSH and REMOTE DESKTOP both have TURN ON).

## 0.10.0

A new ISO with everything since 0.5.0 (DRIVERS, an encrypted disk by default, remote desktop from Windows, Steam's
NVIDIA libraries, updates that always go forward, pr7os-update over SSH). 0.9.0's boot test found why the encrypted
disk's question showed in text: the startup image had everything (Plymouth running, the theme, its plugins, Bebas
Neue, the graphics device), but the test's own serial console (console=ttyS0, for its log) makes Plymouth fall back to
text unless the kernel line also says `plymouth.ignore-serial-consoles`. A PC has no serial console; the test now says
so. The question being asked and its answer arriving are required for the ISO; its themed look is reported, not
required (the owner's choice).

## 0.9.0

A new ISO. 0.8.0's boot test passed everything (remote desktop's rules included) except the encrypted disk's
question in the theme: it was asked, typed into and answered, but in Plymouth's text mode. This ISO's boot test
records what the splash has at that moment (theme, plugins, fonts, graphics devices) to find out why.

## 0.8.1

0.8.0's packages, without waiting for its ISO (its boot test passed everything but one: see 0.9.0):
- `plymouth.use-simpledrm` on the kernel line (installed systems' GRUB);
- pr7os-remote-desktop-firewall.service: remote desktop's three home-network rules at start-up (0.8.0's boot test:
  all three in, the port from nowhere else).

## 0.8.0

A new ISO (0.7.0's boot test found two more things, now fixed; everything else it checked passed: SSH from Welcome,
sleep and wake with the lock screen, Print, PR7-IS and the apps after waking):
- **The encrypted disk's question in the theme**: Plymouth ignores the firmware's framebuffer (simpledrm) unless the
  kernel line says `plymouth.use-simpledrm`, and waits for a real graphics driver, which isn't in the initramfs
  (NVIDIA's included): so it asked in plain text. PR7-OS's kernel line (installed systems' GRUB, the ISO's menu) now
  has it: the splash, and the question with its dots, from the first moment.
- **Remote desktop's firewall rules at start-up**: built into the ISO, only the first of the three home-network rules
  went in. pr7os-remote-desktop-firewall.service adds them at start-up on the running system, until all three are in
  (then never again); ufw's own message goes to its log.

## 0.7.1

- **pr7os-update over SSH**: with no screen (an SSH session) it no longer tries to open its window (Qt aborted: "could
  not connect to display"); it runs the update in the terminal instead: your password, then each step.
  `pr7os-update --back` goes back to the release before, the window's GO BACK.

## 0.7.0

A new ISO with everything since 0.5.0: DRIVERS (0.5.1), an encrypted disk by default with the splash asking for its
password (0.5.2), remote desktop from Windows (0.6.1), Steam's NVIDIA libraries (0.6.2), updates that always go
forward (0.6.3). Its boot test checks the encrypted disk's question, Welcome's keys (FONT, BACKUPS, SSH, REMOTE
DESKTOP, DRIVERS) and sleep / wake. 0.6.0's run showed the machine, not PR7-OS, in the way, so the login run now boots:
- with UEFI firmware, as a real PC: its framebuffer is there from the first moment, so Plymouth draws the unlock
  question in the theme (under BIOS it asked in text until the graphics driver loaded: the question and the five
  stars showed, the dots in the family orange didn't);
- with QEMU's standard graphics: the virtio graphics driver doesn't survive sleep (KWin: "Pageflip timed out! This is
  a bug in the virtio_gpu kernel driver"), so the screen stayed dark after waking, though the lock screen asked for
  and took the password;
- and Welcome is started as Plasma starts an app (the user's own service manager): started from the guest agent it
  belonged to a system service, polkit found no password agent for it, and SSH's TURN ON got no password dialog.

## 0.6.3

- **Updates always go forward**: PR7-OS Update took GitHub's "latest" release, which is only the last one published;
  a release with an ISO takes an hour to build and could be published after a newer one, and every PC would then have
  been "updated" back to it. The updater now takes the highest version that carries packages, an update never
  installs an older version than the one you have (going back is GO BACK's job alone), and CI marks a release "latest"
  only when nothing newer is out.

## 0.6.2

- **Steam's games on the NVIDIA driver**: Flatpak apps (Steam from Flathub) don't use the system's NVIDIA libraries but a
  Flathub extension built for the exact driver version; without it games fall back to slow software rendering.
  pr7os-flatpak-gl.service runs at every start and, once per driver version, has Flatpak install the matching one:
  after the restart that follows DRIVERS, and again whenever Debian updates the driver. It does nothing without the
  NVIDIA driver running or without Flatpak runtimes, and tries again at the next start when offline.

## 0.6.1

- **Remote desktop from Windows**: Plasma's own RDP server (KRdp) is installed, and Welcome has a REMOTE DESKTOP card:
  SET UP opens its settings (choose a user name and password, switch it on), and the card then says what to type in
  Windows' Remote Desktop Connection (this PC's name.local, and its home-network address). Nothing to install on
  Windows. The firewall lets port 3389 in from home networks only (10.x, 172.16-31.x, 192.168.x), never from the
  internet, where RDP is a favourite target; added once on its own, so installed PCs get it too and keep your changes.
- CI checks KRdp installs in a clean Debian 13; the boot test presses SET UP and checks the firewall's three rules.

## 0.6.0

A new ISO with 0.5.1 (DRIVERS) and 0.5.2 (an encrypted disk by default), and a boot test that now also checks:
- **the encrypted disk's question**: asked from the initramfs as cryptsetup asks it, typed into, the dots shown and the
  answer passed on;
- **Welcome, pressed for real** (`pr7os-welcome --press KEY` clicks a key as the mouse does): FONT -> Inter (your
  account's fonts change and an app started afterwards no longer gets Bebas Neue), BACK UP TO A DRIVE (PR7-BK opens
  the home backup), SSH -> TURN ON (Plasma's password dialog, the password, Debian's SSH server installed and running),
  DRIVERS (this machine's graphics card read through lspci);
- **sleep and wake**: the PC suspends (S3), wakes to the lock screen, unlocks, and Print still opens PR7-Q, the PR7-IS
  service still runs and apps still start.

## 0.5.2

- **An encrypted disk by default** (the installer, from the next ISO): "Encrypt system" is ticked from the start, with
  LUKS2 (Argon2id: far harder to guess than LUKS1's), a small /boot that isn't encrypted and the system in one
  encrypted partition. The password is asked once, by the boot splash, in the family look; nothing on the plain /boot
  can unlock the disk (Calamares writes no key file there). The ISO now carries cryptsetup-initramfs, which unlocks it.
- **The splash can ask**: its words (an encrypted disk's question, the dots as you type, boot messages) need Plymouth's
  text plugin and the font inside the initramfs: paragon-pr7os-look now depends on plymouth-label and copies Bebas
  Neue and fontconfig's settings in. Until now the question would have been invisible.
- The ISO's boot test asks that question from the initramfs, as cryptsetup does, types into it, and checks the dots
  showed and the answer arrived.
- 0.5.1's notes corrected: the ISO already has the common firmware; DRIVERS adds the rest.

## 0.5.1

- **DRIVERS in Welcome**: firmware for any PC (Wi-Fi, Bluetooth, sound, graphics, and the processor's microcode with
  its security fixes; the ISO has the common ones, this adds Atheros, Broadcom and MediaTek Wi-Fi, Bluetooth and sound), and on a PC with an NVIDIA card the NVIDIA driver: the package Debian's
  own nvidia-detect names for that card (a card Debian 13 has no driver for is said plainly, nothing is installed),
  built for your kernel, with modesetting and video memory kept over sleep (Plasma on Wayland needs both). With Secure
  Boot on, the driver's signing key is queued and Welcome shows a one-time password: at the next start, a blue screen
  asks for it once (Enroll MOK, Continue, Yes, the password, Reboot). Turns on Debian's contrib, non-free and
  non-free-firmware areas first (only on Debian's own sources).
- CI installs the packages into a clean Debian 13 and runs the drivers helper there for an RTX 4070: the real
  nvidia-detect chooses, apt resolves every firmware and driver package.

## 0.5.0

A new ISO with everything since 0.4.0, booted and checked in CI like every x.y.0:
- Go back to the release before (PR7-OS Update), with a Timeshift snapshot before every update (0.4.1).
- Welcome's FONT (Bebas Neue or Inter for your account) and PR7-AR (startup items) and PR7-UN (uninstaller) on
  PR7-OS (0.4.2).
- Welcome's BACKUPS: your home folder every night to a drive, with PR7-BK 0.2.0 (0.4.3).
The boot test now also starts PR7-AR and PR7-UN in the session.

## 0.4.3

- **Backups out of the box**: Welcome has a BACKUPS card. BACK UP TO A DRIVE opens PR7-BK (0.2.0) with your home folder
  already chosen, every night at 03:00, caches and the Trash left out; you pick the drive and the password. The
  schedule is a systemd user timer, so a backup missed while the PC was off runs when it's next on.

## 0.4.2

- **PR7-AR Startup** and **PR7-UN Uninstaller** join PR7-OS (both now run on Linux): every Paragon app is here but PR7-U
  (it installs Windows setups; PR7-OS Update does that job here). PR7-AR shows what starts with the system and with you
  (autostart entries, systemd services and timers, cron, modules) and switches each off its own way; PR7-UN uninstalls
  apt and Flatpak programs, asks apt first what a removal would take with it, and cleans up the leftovers.
- **A font switch in Paragon Welcome**: Bebas Neue (PR7-OS's) or Inter, for your account: Plasma's fonts, every Paragon
  app, Welcome and PR7-OS Update. Sign out and back in to see it everywhere. The login screen and the boot stay in Bebas
  Neue (they're every account's).

## 0.4.1

- **Undo an update.** PR7-OS Update has GO BACK: it installs the release before the one you have again (its own
  packages, checked against its manifest, as an update is), and the newer one isn't offered by the daily check until
  something newer still comes out. Over SSH: `sudo /usr/libexec/paragon/pr7os-update-helper previous`.
- **A snapshot before every update.** Each update (and each going back) starts with a Timeshift snapshot of the system
  (your home folder is left out: that's PR7-BK's job). Snapshots share what didn't change, so after the first one
  they're small; PR7-OS keeps its three newest and never touches snapshots of your own. Timeshift (in the menu) restores
  one if anything else ever goes wrong. No snapshot is taken with less than 5 GB free; the update goes ahead anyway.

## 0.4.0

- **Bebas Neue everywhere**: Plasma's fonts, the login and lock screens, the boot splash and boot menu, the installer,
  Welcome, the updater and every Paragon app (through its launcher; the Windows apps keep Inter). The login password
  field keeps Inter, terminals and monospaced text keep their fixed-width font. Bebas Neue has capitals only and one
  weight.
- **PR7-IS Search** (Ctrl+Alt+Space; its index service starts at sign-in, kept up to date by Linux's change notices),
  **PR7-LN Launcher** (Alt+Space; Plasma's KRunner keeps Alt+F2 and the Search key) and **PR7-CB Clipboard** (Ctrl+`;
  Plasma's Klipper feeds its history; choose a clip, then Ctrl+V) join PR7-OS: every Paragon app that works on Linux is
  here now.
- **One finish for the whole desktop**: OBSIDIAN / AURORA in any Paragon app switches Plasma's global theme too, and
  picking a Paragon theme in System Settings switches the apps.
- **Paragon Welcome** at sign-in (until you switch it off): the finish, the keys, SSH on / off, printers, Steam, updates.
- **Print belongs to PR7-Q**: Spectacle (still installed, still in the menu) no longer takes the Print keys.
- Links between the apps work on PR7-OS (Edit in PR7-W, Open in PR7-E ...): the apps find each other's launchers.
- The boot test checks more for real: no Spectacle on Print, Alt+Space opens PR7-LN, PR7-IS's service runs, and every
  app's window is photographed in an awake session (a locked or blank screen no longer counts).

## 0.3.0

A new ISO with everything since 0.2.0 (the update channel, names on the network, printing, security updates, the
firewall, Flatpak and Flathub, games, the Paragon account picture, PR7-Q Screenshots), checked in a real Plasma
session before it was published:
- the boot test now presses Print and sees PR7-Q answer through Plasma's shortcut, and starts every Paragon app in the
  live session and photographs its window (`apps.png` in this release);
- installed machines get the same through PR7-OS Update (nothing new to install since 0.2.3 apart from the version).

## 0.2.3

- **PR7-Q Screenshots joins PR7-OS** (PR7-Q 0.4.0, which now runs on Plasma's Wayland desktop): Print captures a
  region, Shift+Print the last region, Alt+Print a window (Plasma's dialog: pick the window), Ctrl+Print the full
  screen; then PR7-Q's after-capture menu and editor, as on Windows. It starts at sign-in in the panel's tray (switch
  that off in its Preferences). The first capture may ask once whether PR7-Q may take screenshots: allow it.
- PR7-PM 0.2.4 (from the previous update): copied passwords stay out of Plasma's clipboard history; locking the screen
  locks PR7-PM.

## 0.2.2

- **0.2.1's additions now actually install.** The updater only installed the four packages it knew by name, so the
  new paragon-pr7os-system (names on the network, printing, security updates, the firewall, Flatpak, Vulkan) was
  skipped. It now installs every PR7-OS package the release lists. Already on 0.2.1? Run the update twice this once
  (`sudo /usr/libexec/paragon/pr7os-update-helper` over SSH, or UPDATE in PR7-OS Update): the first run brings the
  fixed updater, the second the rest.
- When an update includes the updater itself, its new copy now looks again in the same run, so a fix like this one
  won't need a second run in future.

## 0.2.1

What a desktop needs beyond Plasma, in a new package (paragon-pr7os-system) that the updater brings to installed
machines too: open PR7-OS Update, or wait for the notification.

- **Names on the network**: every PR7-OS machine answers as `<its name>.local` (avahi), so `ssh you@outpost.local`
  works from Windows without looking up the address. The SSH server itself stays your choice
  (`sudo apt install openssh-server`).
- **Printing**: CUPS and Plasma's Printers page; network printers are found by themselves.
- **Security fixes by themselves**: Debian's security and stable fixes install quietly once a day (unattended-upgrades,
  Debian's own rules: no new versions). PR7-OS's own updates wait for it if it's busy.
- **Command-line basics**: curl, wget, git, unzip, htop.
- **Firewall on**: incoming connections blocked except SSH (port 22) and KDE Connect; names on the network and printers
  still work. Set up once: change it in System Settings > Firewall and updates leave it as you set it.
- **Flatpak with Flathub in Discover**: apps Debian doesn't carry, one click away.
- **Games**: Vulkan drivers and GameMode; "Get Steam" in the menu installs Steam from Flathub (its own 32-bit libraries,
  nothing added to Debian) and starts it afterwards. NVIDIA cards need NVIDIA's driver from Debian's non-free section.
- **Paragon account picture**: the gradient 7 instead of Debian's swirl on the lock screen, for accounts that still had
  Debian's (a picture you chose is never touched).
- From the next version on, updates are published without a new ISO (they come out in minutes instead of an hour);
  x.y.0 versions still come with one, booted and checked.

## 0.2.0

**Updates come to you.** Once a day PR7-OS checks for a new release and says so; "PR7-OS Update" (in the menu, or
from the notification) shows what's new, asks for your password once and installs it. Only what changed is
downloaded, and every package is checked against the release's checksums first. Debian's own updates keep coming
through Discover as before.

- **Already installed PR7-OS 0.1.x?** Get the updater once, in a terminal (Konsole or PR7-TM):

      python3 -c "import urllib.request; urllib.request.urlretrieve('https://github.com/ARYEZ/Paragon-PR7-OS/releases/latest/download/paragon-pr7os-updates.deb', '/tmp/pr7os-updates.deb')"
      sudo apt install /tmp/pr7os-updates.deb
      pr7os-update

  then UPDATE, and log out and back in. From then on, updates arrive by themselves. (PR7-OS has no wget: Python is
  always there. Over SSH, with no screen for the window, run `sudo /usr/libexec/paragon/pr7os-update-helper` instead
  of `pr7os-update`.)
- The lock screen in the login screen's look, for real this time: 0.1.1's showed KDE's built-in emergency lock screen on
  KDE's purple wallpaper (Plasma's password block imports an old QtQuick version that rejected the gradient). Its
  wallpaper is now Paragon's too.
- PR7-OS is now built from its own Debian packages (paragon-pr7os-look, -apps, -python, -updates): the ISO and the
  updates install the same files. When Debian updates Plasma, the look is applied to the new version by itself; if a
  future Plasma isn't recognised, the lock screen keeps Plasma's own design rather than breaking.

## 0.1.1

- The lock screen (Meta+L, or after a while idle) in the login screen's look: the large clock and the date in capitals,
  the gradient ring around your picture, the dark password field with the family gradient under it, the gradient
  unlock key. Plasma's own lock screen does the unlocking; only its look changes.
- No kernel warnings flashing past during boot (such as Intel SGX's "disabled by BIOS", which is harmless): the boot
  options add loglevel=3, which still shows real errors. An installed 0.1.0 gets it by adding loglevel=3 to
  GRUB_CMDLINE_LINUX_DEFAULT in /etc/default/grub and running sudo update-grub.

## 0.1.0

The first Paragon PR7-OS: **Debian 13 with KDE Plasma in the Paragon look**, as a live ISO you can try from a USB stick
and install with "Install Paragon PR7-OS" on its desktop.

- The look from power-on: the PR7-OS boot menu, the boot splash, the login screen, the desktop (OBSIDIAN wallpaper,
  the dark floating panel with the 7 start button, Paragon window title bars), Inter everywhere, the family's colours
  only. System Settings > Global Theme switches between Paragon Obsidian and Paragon Aurora.
- 19 Paragon apps in the menu: Files (PR7-E), Text (PR7-W), Terminal (PR7-TM), Media (PR7-M), Images (PR7-P),
  PDF (PR7-R), Archives (PR7-Z), Transfers (PR7-F), Passwords (PR7-PM), Video (PR7-HB), Tags (PR7-L), Backups (PR7-BK),
  Sync (PR7-FS), Disk usage (PR7-DU), Hardware (PR7-HW), System (PR7-SM), Database (PR7-DB), Hex (PR7-HX),
  Compare (PR7-WM). Folders, images, PDFs, media, text and archives open in them.
- Live session: user "paragon", password "live".
- Not yet: PR7-CB, PR7-LN, PR7-Q and PR7-IS (they need Linux work for global keys, Wayland screenshots and search);
  the lock screen is still KDE's own design.

## 0.0.1

- First build: Debian 13 with KDE Plasma in the Paragon look (OBSIDIAN and AURORA global themes, window decoration,
  wallpaper, login screen, boot splash, boot menu, installer branding) and 19 Paragon apps. Development build: CI builds
  and boot-tests the ISO, nothing is published yet.
