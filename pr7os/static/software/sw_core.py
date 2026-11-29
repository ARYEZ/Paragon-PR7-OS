"""PR7-SW's catalogue and actions (no Qt): Debian's packages and Flathub's apps in one list, from the AppStream data
the PC already has (what Discover and GNOME Software read):

    Debian   DEP-11 YAML that apt downloads (/var/lib/swcatalog/yaml/*.yml.gz, icons in /var/lib/swcatalog/icons)
    Flathub  AppStream XML that Flatpak keeps (/var/lib/flatpak/appstream/flathub/<arch>/active/appstream.xml.gz)

The same app from both is one entry with two sources. Installing from Debian goes through pr7os-software-helper
(pkexec), from Flathub through flatpak itself (which asks Plasma for the password). PR7OS_SWCATALOG,
PR7OS_FLATPAK_APPSTREAM, PR7OS_SW_CACHE point elsewhere in tests; functions that run tools take `run=`."""
from __future__ import annotations

import gzip
import json
import os
import pickle
import re
import subprocess
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field

SWCATALOG = [p for p in os.environ.get("PR7OS_SWCATALOG", "/var/lib/swcatalog:/usr/share/swcatalog:"
                                       "/var/lib/app-info").split(":") if p]
FLATPAK_APPSTREAM = [p for p in os.environ.get(
    "PR7OS_FLATPAK_APPSTREAM", "/var/lib/flatpak/appstream:" +
    os.path.join(os.path.expanduser("~"), ".local/share/flatpak/appstream")).split(":") if p]
CACHE = os.environ.get("PR7OS_SW_CACHE") or os.path.join(
    os.environ.get("XDG_CACHE_HOME") or os.path.join(os.path.expanduser("~"), ".cache"), "paragon", "pr7-sw")
CACHE_VERSION = 3
APP_TYPES = ("desktop-application", "desktop", "console-application", "web-application")


@dataclass
class Source:
    kind: str                       # "debian" | "flathub" (or another Flatpak remote's name)
    ref: str                        # the Debian package, or the Flatpak app id
    version: str = ""
    media_base: str = ""            # Debian: where its screenshots' relative URLs start
    remote: str = "flathub"


@dataclass
class App:
    id: str
    name: str
    summary: str = ""
    description: str = ""
    developer: str = ""
    license: str = ""
    homepage: str = ""
    categories: list[str] = field(default_factory=list)
    keywords: list[str] = field(default_factory=list)
    mediatypes: list[str] = field(default_factory=list)
    icon: str = ""                  # a cached picture on disk
    stock_icon: str = ""            # the icon name an installed app has
    screenshots: list[str] = field(default_factory=list)
    sources: list[Source] = field(default_factory=list)
    notes: str = ""                 # the newest release's notes (what an update brings)

    def source(self, kind: str) -> Source | None:
        return next((s for s in self.sources if s.kind == kind), None)

    @property
    def words(self) -> str:
        return " ".join([self.name, self.summary, self.id, " ".join(self.keywords), " ".join(self.categories),
                         self.developer]).casefold()


def key_of(app_id: str) -> str:
    """One id for an app in both catalogues (some still end in .desktop)."""
    return re.sub(r"\.desktop$", "", app_id.strip()).casefold()


def plain(html: str) -> str:
    """An AppStream description (<p>, <ul><li>) as text: paragraphs apart, list items with a dot."""
    text = re.sub(r"<li>\s*", "• ", html)
    text = re.sub(r"</(p|li|ul|ol)>", "\n", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = (text.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"')
            .replace("&#39;", "'"))
    lines = [re.sub(r"\s+", " ", l).strip() for l in text.splitlines()]
    return "\n".join(l for l in lines if l)


# ------------------------------------------------------------------ DEP-11 (Debian's YAML), read without a YAML library
def _scalar(text: str):
    t = text.strip()
    if t in ("", "~", "null"):
        return None
    if t == "[]":
        return []
    if t == "{}":
        return {}
    if len(t) >= 2 and t[0] == t[-1] == "'":
        return t[1:-1].replace("''", "'")
    if len(t) >= 2 and t[0] == t[-1] == '"':
        try:
            return json.loads(t)
        except ValueError:
            return t[1:-1]
    return t


def _block(lines: list[str], i: int, indent: int, style: str) -> tuple[str, int]:
    """A | or > block scalar starting at line i (lines deeper than indent)."""
    body = []
    while i < len(lines) and (not lines[i].strip() or len(lines[i]) - len(lines[i].lstrip(" ")) > indent):
        body.append(lines[i])
        i += 1
    while body and not body[-1].strip():
        body.pop()
    cut = min((len(l) - len(l.lstrip(" ")) for l in body if l.strip()), default=0)
    body = [l[cut:] for l in body]
    if style.startswith(">"):
        out, para = [], []
        for l in body:
            if l.strip():
                para.append(l.strip())
            else:
                out.append(" ".join(para))
                para = []
        out.append(" ".join(para))
        return "\n".join(out), i
    return "\n".join(body), i


def _parse(lines: list[str], i: int, indent: int):
    """The node whose lines start at i, indented at least `indent`: a mapping, a list, or a scalar."""
    while i < len(lines) and not lines[i].strip():
        i += 1
    if i >= len(lines):
        return None, i
    first = lines[i]
    here = len(first) - len(first.lstrip(" "))
    if here < indent:
        return None, i
    if first.lstrip().startswith("- ") or first.strip() == "-":
        items = []
        while i < len(lines):
            line = lines[i]
            if not line.strip():
                i += 1
                continue
            ind = len(line) - len(line.lstrip(" "))
            if ind != here or not (line.lstrip().startswith("- ") or line.strip() == "-"):
                break
            rest = line.lstrip()[2:] if line.strip() != "-" else ""
            if not rest.strip():
                node, i = _parse(lines, i + 1, here + 1)
            elif re.match(r"^[^'\"\[{][^:]*:(\s|$)", rest):     # "- key: value": a mapping item
                lines[i] = " " * (here + 2) + rest
                node, i = _parse(lines, i, here + 2)
            else:
                node, i = _scalar(rest), i + 1
            items.append(node)
        return items, i
    mapping = {}
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        ind = len(line) - len(line.lstrip(" "))
        if ind != here:
            break
        m = re.match(r"^\s*('(?:[^']|'')*'|\"[^\"]*\"|[^:]+?):(?:\s+(.*))?$", line)
        if not m:
            i += 1
            continue
        key, value = _scalar(m.group(1)), (m.group(2) or "")
        if value.strip() in ("|", "|-", "|+", ">", ">-", ">+"):
            mapping[key], i = _block(lines, i + 1, here, value.strip())
        elif value.strip():
            mapping[key], i = _scalar(value), i + 1
        else:
            node, i = _parse(lines, i + 1, here + 1)
            if node is None and i < len(lines) and lines[i].lstrip().startswith("- ") and \
                    len(lines[i]) - len(lines[i].lstrip(" ")) == here:
                node, i = _parse(lines, i, here)              # a list at the same indent as its key
            mapping[key] = node
    return mapping, i


def dep11_documents(text: str):
    """Each YAML document of a DEP-11 file (the header first)."""
    doc: list[str] = []
    for line in text.splitlines():
        if line.startswith("---"):
            if doc:
                yield _parse(doc, 0, 0)[0] or {}
            doc = []
        elif not line.startswith("#") and not line.startswith("%"):
            doc.append(line.rstrip("\n"))
    if doc:
        yield _parse(doc, 0, 0)[0] or {}


def _c(value) -> str:
    """The untranslated text of a translatable field ({C: ...})."""
    if isinstance(value, dict):
        return str(value.get("C") or next(iter(value.values()), "") or "")
    return str(value or "")


def dep11_apps(path: str, icons_roots: list[str]) -> list[App]:
    with (gzip.open(path, "rt", encoding="utf-8", errors="replace") if path.endswith(".gz")
          else open(path, encoding="utf-8", errors="replace")) as fh:
        text = fh.read()
    docs = dep11_documents(text)
    header = next(docs, {}) or {}
    origin, base = str(header.get("Origin", "")), str(header.get("MediaBaseUrl", ""))
    apps = []
    for d in docs:
        if not isinstance(d, dict) or d.get("Type") not in APP_TYPES or not d.get("Package") or not d.get("ID"):
            continue
        icon, stock = "", ""
        ic = d.get("Icon") or {}
        if isinstance(ic, dict):
            stock = str(ic.get("stock") or "")
            cached = ic.get("cached") or []
            for c in sorted([c for c in cached if isinstance(c, dict)], key=lambda c: -int(c.get("width") or 0)):
                size = f"{c.get('width')}x{c.get('height')}"
                for root in icons_roots:
                    p = os.path.join(root, origin, size, str(c.get("name", "")))
                    if os.path.exists(p):
                        icon = p
                        break
                if icon:
                    break
        shots = []
        for s in d.get("Screenshots") or []:
            if not isinstance(s, dict):
                continue
            src = s.get("source-image") or {}
            url = src.get("url") if isinstance(src, dict) else ""
            if url:
                shots.append(url if "://" in url else base.rstrip("/") + "/" + url)
        kw = d.get("Keywords") or {}
        kw = kw.get("C", []) if isinstance(kw, dict) else kw
        url = d.get("Url") or {}
        dev = d.get("Developer") or {}
        apps.append(App(
            id=str(d["ID"]), name=_c(d.get("Name")), summary=_c(d.get("Summary")),
            description=plain(_c(d.get("Description"))),
            developer=(_c(dev.get("name")) if isinstance(dev, dict) and dev else "") or _c(d.get("DeveloperName")),
            license=str(d.get("ProjectLicense") or ""), homepage=str(url.get("homepage", "")) if isinstance(url, dict)
            else "", categories=[str(c) for c in d.get("Categories") or []], keywords=[str(k) for k in kw or []],
            mediatypes=[str(m) for m in ((d.get("Provides") or {}).get("mediatypes") or [])]
            if isinstance(d.get("Provides"), dict) else [],
            icon=icon, stock_icon=stock, screenshots=shots[:4],
            sources=[Source("debian", str(d["Package"]), media_base=base)]))
    return apps


# ------------------------------------------------------------------ AppStream XML (Flathub's)
def _text(el, tag: str) -> str:
    for child in el.findall(tag):
        if not child.get("{http://www.w3.org/XML/1998/namespace}lang"):
            return (child.text or "").strip()
    return ""


def appstream_xml_apps(path: str, remote: str) -> list[App]:
    opener = gzip.open if path.endswith(".gz") else open
    with opener(path, "rb") as fh:
        root = ET.parse(fh).getroot()
    icons = os.path.join(os.path.dirname(path), "icons")
    apps = []
    for c in root.iter("component"):
        if c.get("type") not in APP_TYPES:
            continue
        app_id = _text(c, "id")
        bundle = next((b.text for b in c.findall("bundle") if b.get("type") == "flatpak"), "") or ""
        ref = bundle.split("/")[1] if bundle.count("/") >= 3 else app_id
        if not app_id:
            continue
        icon = ""
        for ic in sorted((i for i in c.findall("icon") if i.get("type") == "cached"),
                         key=lambda i: -int(i.get("width") or 0)):
            p = os.path.join(icons, f"{ic.get('width')}x{ic.get('height')}", (ic.text or "").strip())
            if os.path.exists(p):
                icon = p
                break
        desc = c.find("description")
        description = plain("".join(ET.tostring(e, encoding="unicode") for e in desc)) if desc is not None else ""
        shots = []
        for s in c.iter("screenshot"):
            img = next((i for i in s.findall("image") if i.get("type") == "source"), None)
            if img is None:                                  # (an element with no children is "false": test None)
                img = s.find("image")
            if img is not None and img.text:
                shots.append(img.text.strip())
        rel = c.find("releases/release")
        rel_desc = rel.find("description") if rel is not None else None
        notes = plain("".join(ET.tostring(e, encoding="unicode") for e in rel_desc)) if rel_desc is not None else ""
        dev = c.find("developer")
        apps.append(App(
            id=app_id, name=_text(c, "name"), summary=_text(c, "summary"), description=description,
            developer=(_text(dev, "name") if dev is not None else "") or _text(c, "developer_name"),
            license=_text(c, "project_license"),
            homepage=next(((u.text or "").strip() for u in c.findall("url") if u.get("type") == "homepage"), ""),
            categories=[(x.text or "").strip() for x in c.findall("categories/category")],
            keywords=[(x.text or "").strip() for x in c.findall("keywords/keyword")
                      if not x.get("{http://www.w3.org/XML/1998/namespace}lang")],
            mediatypes=[(x.text or "").strip() for x in c.findall("provides/mediatype")],
            icon=icon, screenshots=shots[:4], notes=notes,
            sources=[Source("flathub" if remote == "flathub" else remote, ref,
                            rel.get("version", "") if rel is not None else "", remote=remote)]))
    return apps


# ------------------------------------------------------------------ the catalogue
def catalogue_files() -> list[tuple[str, str]]:
    """[(path, how to read it)]: every DEP-11 file and every Flatpak remote's appstream."""
    found = []
    for root in SWCATALOG:
        for sub in ("yaml", "."):
            d = os.path.join(root, sub)
            try:
                names = sorted(os.listdir(d))
            except OSError:
                continue
            for n in names:
                if re.search(r"\.ya?ml(\.gz)?$", n):
                    found.append((os.path.join(d, n), "dep11"))
    for root in FLATPAK_APPSTREAM:
        try:
            remotes = sorted(os.listdir(root))
        except OSError:
            continue
        for remote in remotes:
            base = os.path.join(root, remote)
            for arch in sorted(os.listdir(base)) if os.path.isdir(base) else []:
                for n in ("appstream.xml.gz", "appstream.xml"):
                    p = os.path.join(base, arch, "active", n)
                    if os.path.exists(p):
                        found.append((p, "flatpak:" + remote))
                        break
    return found


STALE = 24 * 3600


def flatpak_catalogue_stale(now: float | None = None) -> bool:
    """Flathub's catalogue missing, or older than a day (Flatpak only fetches it when asked: Discover used to)."""
    import time
    now = now or time.time()
    files = [p for p, how in catalogue_files() if how.startswith("flatpak:")]
    if not files:
        return True
    return now - max(os.path.getmtime(p) for p in files) > STALE


def refresh_flatpak_catalogue(run=subprocess.run) -> bool:
    """`flatpak update --appstream`: every remote's catalogue fetched again (no password: Flatpak's own polkit rules
    let the signed-in person do it)."""
    try:
        return run(["flatpak", "update", "--appstream", "--noninteractive"], capture_output=True, text=True,
                   timeout=600).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def merge(apps: list[App]) -> dict[str, App]:
    """One entry per app: Debian's text first (the PC's own language of packaging), both sources kept."""
    out: dict[str, App] = {}
    for a in apps:
        k = key_of(a.id)
        have = out.get(k)
        if have is None:
            out[k] = a
            continue
        for s in a.sources:
            if not have.source(s.kind):
                have.sources.append(s)
        for f in ("summary", "description", "developer", "license", "homepage", "icon", "stock_icon"):
            if not getattr(have, f) and getattr(a, f):
                setattr(have, f, getattr(a, f))
        if not have.screenshots:
            have.screenshots = a.screenshots
        have.categories = have.categories or a.categories
        have.keywords = list(dict.fromkeys(have.keywords + a.keywords))
        have.mediatypes = list(dict.fromkeys(have.mediatypes + a.mediatypes))
    return out


def load(use_cache: bool = True) -> dict[str, App]:
    """Every app, from the cache while the catalogue files haven't changed."""
    files = catalogue_files()
    stamp = [CACHE_VERSION] + [(p, os.path.getmtime(p), os.path.getsize(p)) for p, _ in files]
    cache = os.path.join(CACHE, "catalogue.pickle")
    if use_cache:
        try:
            with open(cache, "rb") as fh:
                saved = pickle.load(fh)
            if saved.get("stamp") == stamp:
                return saved["apps"]
        except (OSError, pickle.PickleError, EOFError, AttributeError, KeyError, ImportError):
            pass
    icon_roots = [os.path.join(r, "icons") for r in SWCATALOG]
    found: list[App] = []
    for path, how in files:
        try:
            found += dep11_apps(path, icon_roots) if how == "dep11" else appstream_xml_apps(path, how.split(":", 1)[1])
        except (OSError, ET.ParseError, ValueError, EOFError) as e:      # one bad file doesn't empty the shop
            print(f"PR7-SW: couldn't read {path}: {e}")
    apps = merge(found)
    try:
        os.makedirs(CACHE, exist_ok=True)
        with open(cache + ".part", "wb") as fh:
            pickle.dump({"stamp": stamp, "apps": apps}, fh)
        os.replace(cache + ".part", cache)
    except OSError:
        pass
    return apps


def search(apps, query: str, limit: int = 200) -> list[App]:
    """Every word in the name, summary, keywords, id or categories; names that start with it first."""
    words = query.casefold().split()
    if not words:
        return []
    hits = [a for a in apps.values() if all(w in a.words for w in words)]

    def rank(a: App):
        n = a.name.casefold()
        return (0 if n == query.casefold() else 1 if n.startswith(words[0]) else 2 if words[0] in n else 3,
                not a.icon, n)
    return sorted(hits, key=rank)[:limit]


CATEGORIES = [("games", "GAMES", ("Game",)), ("office", "OFFICE", ("Office",)),
              ("graphics", "GRAPHICS AND PHOTOS", ("Graphics",)), ("internet", "INTERNET", ("Network",)),
              ("media", "MUSIC AND VIDEO", ("AudioVideo", "Audio", "Video")),
              ("development", "DEVELOPMENT", ("Development",)), ("system", "SYSTEM", ("System", "Settings")),
              ("utilities", "UTILITIES", ("Utility",)), ("education", "EDUCATION AND SCIENCE", ("Education", "Science"))]


def in_category(apps, cats: tuple[str, ...]) -> list[App]:
    return sorted((a for a in apps.values() if any(c in a.categories for c in cats)),
                  key=lambda a: (not a.icon, a.name.casefold()))


def from_source(apps, kind: str) -> list[App]:
    return sorted((a for a in apps.values() if a.source(kind)), key=lambda a: (not a.icon, a.name.casefold()))


POPULAR = ["com.valvesoftware.Steam", "org.mozilla.firefox", "com.spotify.Client", "com.discordapp.Discord",
           "org.videolan.VLC", "org.gimp.GIMP", "com.obsproject.Studio", "org.kde.krita", "org.inkscape.Inkscape",
           "org.blender.Blender", "org.audacityteam.Audacity", "net.lutris.Lutris", "org.signal.Signal",
           "org.telegram.desktop", "com.visualstudio.code", "org.keepassxc.KeePassXC", "org.darktable.Darktable",
           "com.heroicgameslauncher.hgl", "org.libreoffice.LibreOffice", "org.kde.kdenlive", "org.shotcut.Shotcut",
           "net.retrodeck.retrodeck", "org.prismlauncher.PrismLauncher", "com.github.tchx84.Flatseal"]


def popular(apps, n: int = 12) -> list[App]:
    """Well-known apps the catalogue has, then others with pictures, to n."""
    out = [apps[key_of(i)] for i in POPULAR if key_of(i) in apps]
    if len(out) < n:
        out += [a for a in sorted(apps.values(), key=lambda a: a.name.casefold())
                if a.icon and a not in out and "Game" not in a.categories][:n - len(out)]
    return out[:n]


# ------------------------------------------------------------------ what's installed
def installed_debs(run=subprocess.run) -> dict[str, str]:
    """{package: version} of what dpkg has installed."""
    try:
        text = run(["dpkg-query", "-W", "-f", "${Package}\t${Version}\t${db:Status-Abbrev}\n"],
                   capture_output=True, text=True, timeout=60).stdout
    except (OSError, subprocess.SubprocessError):
        return {}
    out = {}
    for line in text.splitlines():
        f = line.split("\t")
        if len(f) >= 3 and f[2].startswith("ii"):
            out[f[0].split(":")[0]] = f[1]
    return out


def installed_flatpaks(run=subprocess.run) -> dict[str, str]:
    """{app id: version} of installed Flatpak apps (system and yours)."""
    try:
        text = run(["flatpak", "list", "--app", "--columns=application,version"], capture_output=True, text=True,
                   timeout=60).stdout
    except (OSError, subprocess.SubprocessError):
        return {}
    out = {}
    for line in text.splitlines():
        f = line.split("\t")
        if f and f[0] and f[0] != "Application ID":
            out[f[0]] = f[1] if len(f) > 1 else ""
    return out


def installed_from(app: App, debs: dict, flatpaks: dict) -> str:
    """"debian" / the Flatpak remote / "" for an app."""
    for s in app.sources:
        if s.kind == "debian" and s.ref in debs:
            return "debian"
        if s.kind != "debian" and s.ref in flatpaks:
            return s.kind
    return ""


def installed_apps(apps, debs, flatpaks) -> list[App]:
    return sorted((a for a in apps.values() if installed_from(a, debs, flatpaks)), key=lambda a: a.name.casefold())


# ------------------------------------------------------------------ what each action runs
PACKAGE_NAME = re.compile(r"^[a-z0-9][a-z0-9+.-]+$")
FLATPAK_ID = re.compile(r"^[A-Za-z0-9_-]+(\.[A-Za-z0-9_-]+){2,}$")
HELPER = os.environ.get("PR7OS_SOFTWARE_HELPER", "/usr/libexec/paragon/pr7os-software-helper")


def install_command(src: Source) -> list[str]:
    if src.kind == "debian":
        assert PACKAGE_NAME.match(src.ref), src.ref
        return ["pkexec", HELPER, "install", src.ref]
    assert FLATPAK_ID.match(src.ref), src.ref
    return ["flatpak", "install", "--system", "-y", "--noninteractive", src.remote, src.ref]


def remove_command(src: Source) -> list[str]:
    if src.kind == "debian":
        assert PACKAGE_NAME.match(src.ref), src.ref
        return ["pkexec", HELPER, "remove", src.ref]
    assert FLATPAK_ID.match(src.ref), src.ref
    return ["flatpak", "uninstall", "-y", "--noninteractive", src.ref]


def open_command(app: App, src_kind: str) -> list[str]:
    if src_kind and src_kind != "debian":
        return ["flatpak", "run", app.source(src_kind).ref]
    for d in ("/usr/share/applications", "/usr/local/share/applications"):
        p = os.path.join(d, app.id if app.id.endswith(".desktop") else app.id + ".desktop")
        if os.path.exists(p):
            return ["kioclient", "exec", p]
    return ["kioclient", "exec", app.id]


# ------------------------------------------------------------------ updates
@dataclass
class Update:
    name: str
    old: str
    new: str
    where: str                      # "PR7-OS" | "DEBIAN" | "FLATHUB"
    size: str = ""


def apt_upgradable(run=subprocess.run) -> list[Update]:
    """`apt list --upgradable` (lists apt's own daily refresh keeps current)."""
    try:
        text = run(["apt", "list", "--upgradable"], capture_output=True, text=True, timeout=120,
                   env=dict(os.environ, LANG="C")).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    out = []
    for line in text.splitlines():
        m = re.match(r"^([^/\s]+)/\S+\s+(\S+)\s+\S+\s+\[upgradable from:\s*([^\]]+)\]", line)
        if m:
            out.append(Update(m.group(1), m.group(3).strip(), m.group(2), "DEBIAN"))
    return out


def flatpak_updates(run=subprocess.run) -> list[Update]:
    try:
        text = run(["flatpak", "remote-ls", "--updates", "--app", "--columns=application,version,download-size"],
                   capture_output=True, text=True, timeout=120).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    out = []
    for line in text.splitlines():
        f = line.split("\t")
        if f and f[0] and f[0] != "Application ID":
            out.append(Update(f[0], "", f[1] if len(f) > 1 else "", "FLATHUB", f[2] if len(f) > 2 else ""))
    return out


def history(path: str = "/var/log/apt/history.log", n: int = 5) -> list[tuple[str, str]]:
    """[(when, what)] of apt's last runs, newest first ("Upgrade: firefox-esr ..." -> "FIREFOX-ESR …")."""
    try:
        text = open(path, encoding="utf-8", errors="replace").read()
    except OSError:
        return []
    out = []
    for block in text.split("\n\n"):
        when = re.search(r"Start-Date:\s*(\S+\s+\S+)", block)
        what = re.search(r"^(Install|Upgrade|Remove|Purge):\s*(.*)$", block, re.M)
        if when and what:
            names = [p.split(":")[0].split(" ")[0] for p in re.split(r"\),\s*", what.group(2)) if p.strip()]
            shown = ", ".join(names[:3]) + (f" +{len(names) - 3}" if len(names) > 3 else "")
            out.append((when.group(1), f"{what.group(1).upper()}: {shown}"))
    return list(reversed(out))[:n]


# ------------------------------------------------------------------ the family app that does the same job
FAMILY_BY_ID = {"org.keepassxc.keepassxc": "PM", "org.kde.dolphin": "E", "org.gnome.nautilus": "E",
                "org.kde.kate": "W", "org.kde.kwrite": "W", "org.gnome.texteditor": "W", "org.kde.konsole": "TM",
                "org.gnome.console": "TM", "org.kde.okular": "R", "org.gnome.evince": "R", "org.kde.gwenview": "P",
                "org.gnome.loupe": "P", "org.kde.ark": "Z", "org.gnome.fileroller": "Z", "org.kde.elisa": "M",
                "org.videolan.vlc": "M", "io.mpv.mpv": "M", "org.kde.spectacle": "Q", "org.flameshot.flameshot": "Q",
                "org.filezillaproject.filezilla": "F", "fr.handbrake.ghb": "HB", "org.freefilesync.freefilesync": "FS",
                "org.kde.filelight": "DU", "org.gnome.baobab": "DU", "org.kde.plasma-systemmonitor": "SM",
                "io.missioncenter.missioncenter": "SM", "org.sqlitebrowser.sqlitebrowser": "DB",
                "org.kde.okteta": "HX", "org.gnome.meld": "WM", "org.kde.kompare": "WM",
                "com.github.tchx84.flatseal": "", "org.kde.kfind": "IS", "io.github.cboxdoerfer.fsearch": "IS",
                "com.borgbase.vorta": "BK", "org.gnome.deja-dup": "BK", "org.kde.discover": "SW",
                "org.kde.systemsettings": "SS", "org.kde.kid3": "L", "org.kde.kid3-qt": "L"}
FAMILY_BY_CATEGORY = [("TerminalEmulator", "TM"), ("FileManager", "E"), ("TextEditor", "W"), ("Archiving", "Z"),
                      ("Compression", "Z"), ("FileTransfer", "F")]
FAMILY_NAMES = {"E": "files", "W": "text", "TM": "the terminal", "R": "PDFs", "P": "pictures", "Z": "archives",
                "M": "music and video", "Q": "screenshots", "F": "file transfers", "HB": "video conversion",
                "FS": "folder sync", "DU": "disk space", "SM": "the system monitor", "DB": "databases",
                "HX": "hex editing", "WM": "comparing files", "IS": "file search", "BK": "backups",
                "PM": "passwords", "L": "music tags", "SW": "software", "SS": "settings"}


def family_for(app: App) -> str:
    """The family app's letters (PR7-<letters>) for an app that does the same job, else ""."""
    hit = FAMILY_BY_ID.get(key_of(app.id))
    if hit is not None:
        return hit
    for cat, letters in FAMILY_BY_CATEGORY:
        if cat in app.categories:
            return letters
    return ""


def deb_info(package: str, run=subprocess.run) -> dict:
    """{candidate, installed, size_mb} from apt-cache (what Debian would install, and its size on disk)."""
    info = {"candidate": "", "installed": "", "size_mb": 0}
    try:
        pol = run(["apt-cache", "policy", package], capture_output=True, text=True, timeout=30,
                  env=dict(os.environ, LANG="C")).stdout
        show = run(["apt-cache", "show", "--no-all-versions", package], capture_output=True, text=True, timeout=30,
                   env=dict(os.environ, LANG="C")).stdout
    except (OSError, subprocess.SubprocessError):
        return info
    m = re.search(r"Candidate:\s*(\S+)", pol)
    info["candidate"] = m.group(1) if m and m.group(1) != "(none)" else ""
    m = re.search(r"Installed:\s*(\S+)", pol)
    info["installed"] = m.group(1) if m and m.group(1) != "(none)" else ""
    m = re.search(r"^Installed-Size:\s*(\d+)", show, re.M)
    info["size_mb"] = round(int(m.group(1)) / 1024, 1) if m else 0
    return info


def family_apps(apps_dir: str = "/usr/share/applications") -> list[App]:
    """The family's own apps (PR7-OS installs them all and keeps them up to date), from their menu entries."""
    out = []
    try:
        names = sorted(n for n in os.listdir(apps_dir) if re.match(r"^pr7-[a-z]+\.desktop$", n))
    except OSError:
        return out
    for n in names:
        keys = {}
        for line in open(os.path.join(apps_dir, n), encoding="utf-8", errors="replace"):
            if line.startswith("[") and keys:
                break
            if "=" in line:
                k, v = line.rstrip("\n").split("=", 1)
                keys.setdefault(k, v)
        out.append(App(id=n[:-8], name=keys.get("Name", n[:-8]), summary=keys.get("Comment", ""),
                       stock_icon=keys.get("Icon", ""), categories=["Paragon"],
                       sources=[Source("pr7os", n[:-8])]))
    return out


# ------------------------------------------------------------------ reviews and stars (ODRS, GNOME Software's server)
ODRS = os.environ.get("PR7OS_ODRS", "https://odrs.gnome.org/1.0/reviews/api")
USER_AGENT = "Paragon-PR7-SW"                         # names only the program; no identifier is ever sent


def _http(url: str, body: dict | None = None, timeout: float = 30) -> bytes:
    import urllib.request
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"User-Agent": USER_AGENT, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(50_000_000)


def ratings(fetch=_http, max_age: float = 24 * 3600) -> dict[str, dict]:
    """Every app's stars ({app_id: {total, star0..star5}}), one download a day, cached; {} offline."""
    import time
    path = os.path.join(CACHE, "ratings.json")
    try:
        if time.time() - os.path.getmtime(path) < max_age:
            with open(path, encoding="utf-8") as fh:
                return json.load(fh)
    except (OSError, ValueError):
        pass
    try:
        data = json.loads(fetch(f"{ODRS}/ratings"))
    except (OSError, ValueError):
        try:                                            # offline: yesterday's, if any
            with open(path, encoding="utf-8") as fh:
                return json.load(fh)
        except (OSError, ValueError):
            return {}
    if isinstance(data, dict):
        os.makedirs(CACHE, exist_ok=True)
        with open(path + ".part", "w", encoding="utf-8") as fh:
            json.dump(data, fh)
        os.replace(path + ".part", path)
        return data
    return {}


def stars(rating: dict | None) -> tuple[float, int]:
    """(average 1..5, how many) from ODRS's buckets (star1..star5; star0 is a review without stars)."""
    if not rating:
        return 0.0, 0
    counts = [int(rating.get(f"star{i}", 0) or 0) for i in range(1, 6)]
    n = sum(counts)
    return (sum((i + 1) * c for i, c in enumerate(counts)) / n if n else 0.0), n


def rating_names(app: App) -> list[str]:
    """The names ODRS may keep an app's ratings under: its id, with / without .desktop, the id's last part
    (org.mozilla.firefox -> firefox.desktop: older apps' first ids), and its Debian package's."""
    base = app.id[:-8] if app.id.endswith(".desktop") else app.id
    names = [base, base + ".desktop", base.split(".")[-1] + ".desktop"]
    names += [s.ref + ".desktop" for s in app.sources if s.kind == "debian"]
    return list(dict.fromkeys(n.casefold() for n in names))


_lower_cache: dict[int, dict] = {}


def rating_for(app: App, table: dict) -> tuple[float, int]:
    """The app's stars: the first of its names the table has (case doesn't matter; the most reviewed if several)."""
    if not table:
        return 0.0, 0
    lower = _lower_cache.get(id(table))
    if lower is None or len(lower) != len(table):
        lower = {k.casefold(): v for k, v in table.items()}
        _lower_cache.clear()
        _lower_cache[id(table)] = lower
    found = [lower[n] for n in rating_names(app) if n in lower]
    if not found:
        return 0.0, 0
    return stars(max(found, key=lambda r: int(r.get("total", 0) or 0)))


@dataclass
class Review:
    summary: str
    text: str
    stars: int                      # 1..5
    who: str
    when: float                     # epoch seconds
    version: str


def reviews(app: App, fetch=_http, limit: int = 5, locale: str = "en") -> list[Review]:
    """The app's best reviews, read anonymously (no user_hash: ODRS answers the anonymous way)."""
    body = {"app_id": app.id, "locale": locale, "distro": "Debian", "version": "unknown", "limit": limit,
            "compat_ids": [app.id + ".desktop"] if not app.id.endswith(".desktop") else [app.id[:-8]]}
    try:
        items = json.loads(fetch(f"{ODRS}/fetch", body))
    except (OSError, ValueError):
        return []
    out = []
    for it in items if isinstance(items, list) else []:
        if not isinstance(it, dict) or not it.get("summary"):
            continue                                    # (the placeholder an identified reader gets)
        out.append(Review(str(it.get("summary", "")), str(it.get("description", "")),
                          max(1, min(5, round(int(it.get("rating", 0) or 0) / 20))),
                          str(it.get("user_display") or "Someone"), float(it.get("date_created") or 0),
                          str(it.get("version") or "")))
    return out


def release_notes(app: App | None, lines: int = 2) -> str:
    """The newest release's notes, its first lines (what an update brings), for the Updates list."""
    if app is None or not app.notes:
        return ""
    return " ".join(app.notes.splitlines()[:lines])[:160]
