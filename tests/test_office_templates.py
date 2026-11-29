"""Paragon Office's templates: valid OpenDocument packages, family colours only, Inter, where LibreOffice looks.
(tools/lo_check.py opens them in LibreOffice itself in CI.)"""
import colorsys
import re
import xml.etree.ElementTree as ET
import zipfile
from io import BytesIO

import pytest

from pr7os import office_templates as t

MIMES = {"ott": "application/vnd.oasis.opendocument.text-template",
         "ots": "application/vnd.oasis.opendocument.spreadsheet-template",
         "otp": "application/vnd.oasis.opendocument.presentation-template"}


def family(hex_colour: str) -> bool:
    r, g, b = (int(hex_colour[i:i + 2], 16) / 255 for i in (1, 3, 5))
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    if max(r, g, b) - min(r, g, b) < 0.12:                              # pearl / onyx greys
        return True
    deg = h * 360
    return deg >= 315 or deg <= 45


ALL = {**t.TEMPLATES, **t.DEFAULTS}


@pytest.mark.parametrize("name", sorted(ALL))
def test_a_valid_package_in_family_colours(name):
    data = ALL[name]()
    z = zipfile.ZipFile(BytesIO(data))
    first = z.infolist()[0]
    kind = name.rsplit(".", 1)[1]
    assert first.filename == "mimetype" and first.compress_type == zipfile.ZIP_STORED   # the format's rule
    assert z.read("mimetype").decode() == MIMES[kind]
    manifest = z.read("META-INF/manifest.xml").decode()
    assert MIMES[kind] in manifest
    for part in ("content.xml", "styles.xml", "meta.xml"):
        text = z.read(part).decode()
        ET.fromstring(text)                                              # well formed
        assert part in manifest
        for colour in re.findall(r"#[0-9A-Fa-f]{6}", text):
            assert family(colour), (name, part, colour)
        for font in re.findall(r'font-name(?:-asian|-complex)?="([^"]+)"', text):
            assert font == "Inter", (name, font)
    title = ET.fromstring(z.read("meta.xml")).find(".//{http://purl.org/dc/elements/1.1/}title").text
    assert title == name.rsplit(".", 1)[0] or name in t.DEFAULTS


def test_the_defaults_are_blank():
    """What File > New starts from: the family's styles and nothing written in them."""
    doc = zipfile.ZipFile(BytesIO(t.document())).read("content.xml").decode()
    assert "text:placeholder" not in doc and doc.count("<text:p") == 1
    sheet = zipfile.ZipFile(BytesIO(t.sheet())).read("content.xml").decode()
    assert "office:value" not in sheet and "<text:p" not in sheet
    deck = zipfile.ZipFile(BytesIO(t.presentation())).read("content.xml").decode()
    assert deck.count("<draw:page ") == 1 and deck.count('presentation:placeholder="true"') == 2


def test_templates_keep_one_time(tmp_path):
    """A fixed file time, so LibreOffice never offers to update documents' styles after a PR7-OS update."""
    for p in t.write(tmp_path / "a") + t.write(tmp_path / "b", t.DEFAULTS):
        assert int(p.stat().st_mtime) == t.TEMPLATE_TIME


def test_slides_master_and_budget_formulas():
    slides = zipfile.ZipFile(BytesIO(t.slides()))
    styles = slides.read("styles.xml").decode()
    assert 'style:name="Paragon-background"' in styles and t.NIGHT in styles   # the master's onyx
    assert 'draw:fill-gradient-name="Paragon"' in styles                       # the gradient is a fill, never text
    assert styles.count("<office:styles>") == 1
    budget = zipfile.ZipFile(BytesIO(t.budget())).read("content.xml").decode()
    assert 'table:formula="of:=[.B5]-[.C5]"' in budget
    assert 'table:formula="of:=SUM([.D5:.D12])"' in budget


def test_templates_ship_where_paragon_xcd_points(built):
    root, _ = built
    from pr7os import assets
    folder = root / assets.LO_TEMPLATES.lstrip("/") / "Paragon"
    assert sorted(p.name for p in folder.iterdir()) == sorted(t.TEMPLATES)
    xcd = (root / "usr/lib/libreoffice/share/registry/paragon.xcd").read_text()
    assert f'oor:name="file://{assets.LO_TEMPLATES}"' in xcd
    assert '<prop oor:name="ShowTipOfTheDay" oor:op="fuse"><value>false</value></prop>' in xcd
    defaults = root / assets.LO_DEFAULTS.lstrip("/")
    assert sorted(p.name for p in defaults.iterdir()) == sorted(t.DEFAULTS)
    assert all(int(p.stat().st_mtime) == t.TEMPLATE_TIME for p in defaults.iterdir())
    for module, name in (("writer", "document.ott"), ("calc", "sheet.ots"), ("impress", "presentation.otp")):
        layer = (root / f"usr/lib/libreoffice/share/registry/paragon-{module}.xcd").read_text()
        assert f"<value>file://{assets.LO_DEFAULTS}/{name}</value>" in layer
