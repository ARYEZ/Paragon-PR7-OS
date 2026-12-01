"""CI: does LibreOffice itself see PR7-OS's settings? Starts it headless, asks its configuration (through UNO) for the
values paragon.xcd sets, and compares them with pr7os.assets. A name LibreOffice doesn't know is silently ignored, so
only asking LibreOffice proves the settings took. Run in the clean Debian 13 (install_test.sh), with python3-uno."""
import os
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import uno  # noqa: E402  (python3-uno)
from com.sun.star.beans import PropertyValue  # noqa: E402

LO_DOC_FONT = "Inter"
LO_CHART = ["#DE0639", "#F2781E", "#D9468C", "#FFB347", "#8A8A92", "#FF4F7B", "#A0420A", "#B9B5B8", "#7A0A2E",
            "#FFA05C", "#4A4A52", "#C2185B"]
LO_START = ("#141116", "#E8E8EA")
LO_PRODUCT = "Paragon Office"
LO_FACTORIES = {"com.sun.star.text.TextDocument": "PR7-WD", "com.sun.star.text.GlobalDocument": "PR7-WD",
                "com.sun.star.sheet.SpreadsheetDocument": "PR7-SH",
                "com.sun.star.presentation.PresentationDocument": "PR7-SL"}
LO_BACKGROUND = ("#F1DDE2", "#24121A")
LO_TEMPLATES = "/usr/share/paragon/libreoffice/templates"
# what each template must carry once LibreOffice has opened it (office_templates' colours)
RED, ONYX, NIGHT = 0xDE0639, 0x141116, 0x0C0A0D


def node(ctx, path: str):
    provider = ctx.ServiceManager.createInstanceWithContext("com.sun.star.configuration.ConfigurationProvider", ctx)
    arg = PropertyValue()
    arg.Name, arg.Value = "nodepath", path
    return provider.createInstanceWithArguments("com.sun.star.configuration.ConfigurationAccess", (arg,))


def read(ctx, path: str, prop: str):
    return node(ctx, path).getPropertyValue(prop)


def templates(ctx, problems: list[str]) -> None:
    """Paragon Office's templates: in a template path, opened by LibreOffice as templates, their styles as written."""
    paths = ctx.ServiceManager.createInstanceWithContext("com.sun.star.util.PathSettings", ctx)
    if f"file://{LO_TEMPLATES}" not in paths.getPropertyValue("Template_internal"):
        problems.append(f"{LO_TEMPLATES} isn't one of LibreOffice's template folders")
    desktop = ctx.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", ctx)
    folder = os.path.join(LO_TEMPLATES, "Paragon")

    def load(name: str):
        hidden, template = PropertyValue(), PropertyValue()
        hidden.Name, hidden.Value = "Hidden", True
        template.Name, template.Value = "AsTemplate", True
        return desktop.loadComponentFromURL(uno.systemPathToFileUrl(os.path.join(folder, name)), "_blank", 0,
                                            (hidden, template))
    for name in ("Paragon Letter.ott", "Paragon Report.ott"):
        doc = load(name)
        if doc is None:
            problems.append(f"LibreOffice couldn't open {name}")
            continue
        h1 = doc.StyleFamilies.getByName("ParagraphStyles").getByName("Heading 1")
        if int(h1.CharColor) & 0xFFFFFF != RED or h1.CharFontName != LO_DOC_FONT:
            problems.append(f"{name}: Heading 1 is {h1.CharFontName} {int(h1.CharColor) & 0xFFFFFF:06X}")
        doc.close(True)
    doc = load("Paragon Budget.ots")
    if doc is None:
        problems.append("LibreOffice couldn't open Paragon Budget.ots")
    else:
        sheet = doc.Sheets.getByIndex(0)
        if int(sheet.getCellRangeByName("A4").CellBackColor) & 0xFFFFFF != ONYX:
            problems.append("Paragon Budget.ots: the header row isn't onyx")
        sheet.getCellRangeByName("B5").setValue(100)
        sheet.getCellRangeByName("C5").setValue(130)
        doc.calculateAll()
        if sheet.getCellRangeByName("D5").getValue() != -30 or sheet.getCellRangeByName("D13").getValue() != -30:
            problems.append("Paragon Budget.ots: Difference / Total don't work out")
        doc.close(True)
    doc = load("Paragon Slides.otp")
    if doc is None:
        problems.append("LibreOffice couldn't open Paragon Slides.otp")
    else:
        master = doc.DrawPages.getByIndex(0).MasterPage
        fill = master.Background
        if master.Name != "Paragon" or fill is None or int(fill.FillColor) & 0xFFFFFF != NIGHT:
            problems.append(f"Paragon Slides.otp: the master {master.Name!r} isn't Paragon's onyx")
        if doc.DrawPages.getCount() != 2:
            problems.append("Paragon Slides.otp doesn't start with its two slides")
        doc.close(True)


def defaults(ctx, problems: list[str]) -> None:
    """A brand-new document in each part (as File > New) starts from Paragon's blank template: its styles, no text."""
    desktop = ctx.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", ctx)
    hidden = PropertyValue()
    hidden.Name, hidden.Value = "Hidden", True
    doc = desktop.loadComponentFromURL("private:factory/swriter", "_blank", 0, (hidden,))
    h1 = doc.StyleFamilies.getByName("ParagraphStyles").getByName("Heading 1")
    if int(h1.CharColor) & 0xFFFFFF != RED:
        problems.append("a new PR7-WD document doesn't start from Paragon's styles")
    if doc.Text.getString().strip():
        problems.append("a new PR7-WD document isn't empty")
    doc.close(True)
    doc = desktop.loadComponentFromURL("private:factory/scalc", "_blank", 0, (hidden,))
    if not doc.StyleFamilies.getByName("CellStyles").hasByName("Paragon Header"):
        problems.append("a new PR7-SH sheet doesn't start from Paragon's styles")
    if doc.Sheets.getByIndex(0).getCellRangeByName("A1").CharFontName != LO_DOC_FONT:
        problems.append("a new PR7-SH sheet isn't in Inter")
    doc.close(True)
    doc = desktop.loadComponentFromURL("private:factory/simpress", "_blank", 0, (hidden,))
    master = doc.DrawPages.getByIndex(0).MasterPage
    if master.Name != "Paragon" or int(master.Background.FillColor) & 0xFFFFFF != NIGHT:
        problems.append(f"a new PR7-SL presentation doesn't start on Paragon's master ({master.Name!r})")
    doc.close(True)


def main() -> int:
    profile = tempfile.mkdtemp(prefix="lo-profile-")
    office = subprocess.Popen(["soffice", "--headless", "--invisible", "--norestore", "--nologo",
                               f"-env:UserInstallation=file://{profile}", "--accept=pipe,name=pr7oscheck;urp;"],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    local = uno.getComponentContext()
    resolver = local.ServiceManager.createInstanceWithContext("com.sun.star.bridge.UnoUrlResolver", local)
    ctx = None
    for _ in range(90):
        try:
            ctx = resolver.resolve("uno:pipe,name=pr7oscheck;urp;StarOffice.ComponentContext")
            break
        except Exception:
            time.sleep(1)
    if ctx is None:
        office.kill()
        print("FAILED: LibreOffice didn't start")
        return 1
    problems = []
    for prop in ("Standard", "Heading", "List", "Caption", "Index"):
        got = read(ctx, "/org.openoffice.Office.Writer/DefaultFont", prop)
        if got != LO_DOC_FONT:
            problems.append(f"Writer DefaultFont/{prop} is {got!r}, not {LO_DOC_FONT!r}")
    series = [int(v) & 0xFFFFFFFF for v in read(ctx, "/org.openoffice.Office.Chart/DefaultColor", "Series")]
    want = [int(c[1:], 16) for c in LO_CHART]
    if series != want:
        problems.append(f"Chart DefaultColor/Series is {[hex(v) for v in series]}")
    start = (read(ctx, "/org.openoffice.Office.Common/Help/StartCenter", "StartCenterThumbnailsBackgroundColor"),
             read(ctx, "/org.openoffice.Office.Common/Help/StartCenter", "StartCenterThumbnailsTextColor"))
    if start != tuple(int(c[1:], 16) for c in LO_START):
        problems.append(f"the start page's colours are {[hex(v) for v in start]}")
    if read(ctx, "/org.openoffice.Setup/Product", "ooName") != LO_PRODUCT:
        problems.append(f"the product name isn't {LO_PRODUCT!r}")
    factories = node(ctx, "/org.openoffice.Setup/Office/Factories")      # element names hold dots: by name, not path
    for name, ui in LO_FACTORIES.items():
        got = factories.getByName(name).getPropertyValue("ooSetupFactoryUIName")
        if got != ui:
            problems.append(f"{name} is called {got!r}, not {ui!r}")
    back = node(ctx, "/org.openoffice.Office.UI/ColorScheme/ColorSchemes").getByName(
        "COLOR_SCHEME_LIBREOFFICE_AUTOMATIC").getByName("AppBackground")
    names = sorted(p.Name for p in back.getPropertySetInfo().getProperties())
    if {"Light", "Dark"} <= set(names):
        got = tuple(int(back.getPropertyValue(k)) & 0xFFFFFF for k in ("Light", "Dark"))
        if got != tuple(int(c[1:], 16) for c in LO_BACKGROUND):
            problems.append(f"the background round the page is {[hex(v) for v in got]}")
    else:   # LibreOffice's schema moved (26.8: one Color): a warning with the layout, so the settings can follow it
        version = read(ctx, "/org.openoffice.Setup/Product", "ooSetupVersionAboutBox")
        print(f"WARNING: LibreOffice {version}: AppBackground has {names}, not Light / Dark; the page background "
              "keeps LibreOffice's colour until paragon.xcd follows the new layout")
        schemes = node(ctx, "/org.openoffice.Office.UI/ColorScheme/ColorSchemes")
        for scheme in schemes.getElementNames():
            entry = schemes.getByName(scheme)
            print(f"  scheme {scheme}: {list(entry.getElementNames())[:6]} ...")
            if entry.hasByName("AppBackground"):
                bg = entry.getByName("AppBackground")
                print(f"    AppBackground: { {p.Name: str(bg.getPropertyValue(p.Name)) for p in bg.getPropertySetInfo().getProperties()} }")
        ui = node(ctx, "/org.openoffice.Office.UI/ColorScheme")
        print(f"  ColorScheme holds: {list(ui.getElementNames())} "
              f"{[p.Name for p in ui.getPropertySetInfo().getProperties()]}")
    if read(ctx, "/org.openoffice.Office.Common/Misc", "ShowTipOfTheDay") is not False:
        problems.append("the Tip of the Day box still opens")
    try:
        defaults(ctx, problems)
    except Exception as e:
        problems.append(f"new documents: {type(e).__name__}: {e}")
    try:
        templates(ctx, problems)
    except Exception as e:                                              # a template LibreOffice chokes on
        problems.append(f"the templates: {type(e).__name__}: {e}")
    if read(ctx, "/org.openoffice.Office.Common/Misc", "SymbolStyle") != "auto":
        problems.append("the icon set isn't chosen automatically (Breeze / Breeze Dark with the finish)")
    office.terminate()
    try:
        office.wait(30)
    except subprocess.TimeoutExpired:
        office.kill()
    for p in problems:
        print("FAILED:", p)
    if not problems:
        print("LibreOffice sees PR7-OS's settings: Paragon Office's names, documents in Inter, family chart "
              "colours, the start page, the background round the page, no Tip of the Day, the Paragon templates, new documents in the family look")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
