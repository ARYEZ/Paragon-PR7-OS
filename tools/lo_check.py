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
LO_SCHEME = "Paragon"
LO_BITMAP = "paragon-${PARAGON_FINISH}.png;tiled"


def node(ctx, path: str):
    provider = ctx.ServiceManager.createInstanceWithContext("com.sun.star.configuration.ConfigurationProvider", ctx)
    arg = PropertyValue()
    arg.Name, arg.Value = "nodepath", path
    return provider.createInstanceWithArguments("com.sun.star.configuration.ConfigurationAccess", (arg,))


def read(ctx, path: str, prop: str):
    return node(ctx, path).getPropertyValue(prop)


def main() -> int:
    profile = tempfile.mkdtemp(prefix="lo-profile-")
    env = dict(os.environ, PARAGON_FINISH="aurora")                    # as pr7os-office sets it
    office = subprocess.Popen(["soffice", "--headless", "--invisible", "--norestore", "--nologo",
                               f"-env:UserInstallation=file://{profile}", "--accept=pipe,name=pr7oscheck;urp;"],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env)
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
    got = tuple(int(back.getPropertyValue(k)) & 0xFFFFFF for k in ("Light", "Dark"))
    if got != tuple(int(c[1:], 16) for c in LO_BACKGROUND):
        problems.append(f"the background round the page is {[hex(v) for v in got]}")
    if read(ctx, "/org.openoffice.Office.Common/Appearance", "LibreOfficeTheme") is not True:
        problems.append("LibreOffice's theme switch is off")
    if read(ctx, "/org.openoffice.Office.UI/ColorScheme", "CurrentColorScheme") != LO_SCHEME:
        problems.append(f"the colour scheme isn't {LO_SCHEME!r}")
    schemes = node(ctx, "/org.openoffice.Office.UI/ColorScheme/ColorSchemes")
    if not schemes.hasByName(LO_SCHEME):
        problems.append(f"there's no scheme {LO_SCHEME!r} (LibreOffice would fall back to Automatic)")
    else:
        app = schemes.getByName(LO_SCHEME).getByName("AppBackground")
        if app.getPropertyValue("BackgroundType") is not True or app.getPropertyValue("Bitmap") != LO_BITMAP:
            problems.append(f"PR7-WD's texture isn't set: {app.getPropertyValue('Bitmap')!r}")
        # what LibreOffice reads: $BRAND_BASE_DIR/share/gallery/backgrounds/<name>, the name's ${...} from the environment
        expander = ctx.getValueByName("/singletons/com.sun.star.util.theMacroExpander")
        name = LO_BITMAP.split(";")[0]
        url = expander.expandMacros("$BRAND_BASE_DIR/share/gallery/backgrounds/" + name)
        path = uno.fileUrlToSystemPath(url)
        if not path.endswith("/paragon-aurora.png") or not os.path.exists(path):
            problems.append(f"PR7-WD's texture for AURORA isn't where LibreOffice looks: {path}")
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
              "colours, the start page, the background round the page, PR7-WD's texture")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
