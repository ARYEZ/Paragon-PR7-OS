"""Paragon Office's templates: a letter and a report (PR7-WD), a budget (PR7-SH) and a slide master (PR7-SL), in the
family's colours, documents in Inter (Bebas Neue has capitals only). No Qt.

They are OpenDocument templates (.ott / .ots / .otp: a zip of XML), written here from the family's colours like the rest
of PR7-OS's look. assets.build puts them in /usr/share/paragon/libreoffice/templates/Paragon, a folder paragon.xcd adds
to LibreOffice's template paths, so they show as the "Paragon" group in File > New > Templates.

    python -m pr7os.office_templates OUT_DIR      write the four files (to look at them)
"""
from __future__ import annotations

import io
import sys
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

FONT = "Inter"
INK = "#26252A"          # body text on white paper (AURORA's text)
DIM = "#6B6569"          # quiet text (AURORA's inactive text)
RED = "#DE0639"          # the family gradient's ends: red ...
ORANGE = "#CD6619"       # ... to orange
ONYX = "#141116"         # dark fills (the start page's onyx)
NIGHT = "#0C0A0D"        # slide background (the splash's)
PEARL = "#E8E8EA"        # text on dark
RULE = "#E4D9DD"         # hairlines on white (a pink pearl)
BAND = "#F6EEF1"         # every other row in the budget (pink pearl)

NS = {
    "office": "urn:oasis:names:tc:opendocument:xmlns:office:1.0",
    "style": "urn:oasis:names:tc:opendocument:xmlns:style:1.0",
    "text": "urn:oasis:names:tc:opendocument:xmlns:text:1.0",
    "table": "urn:oasis:names:tc:opendocument:xmlns:table:1.0",
    "draw": "urn:oasis:names:tc:opendocument:xmlns:drawing:1.0",
    "fo": "urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0",
    "xlink": "http://www.w3.org/1999/xlink",
    "dc": "http://purl.org/dc/elements/1.1/",
    "meta": "urn:oasis:names:tc:opendocument:xmlns:meta:1.0",
    "number": "urn:oasis:names:tc:opendocument:xmlns:datastyle:1.0",
    "presentation": "urn:oasis:names:tc:opendocument:xmlns:presentation:1.0",
    "svg": "urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0",
    "of": "urn:oasis:names:tc:opendocument:xmlns:of:1.2",
    "loext": "urn:org:documentfoundation:names:experimental:office:xmlns:loext:1.0",
}
XMLNS = " ".join(f'xmlns:{k}="{v}"' for k, v in NS.items())
MIME = {"ott": "application/vnd.oasis.opendocument.text-template",
        "ots": "application/vnd.oasis.opendocument.spreadsheet-template",
        "otp": "application/vnd.oasis.opendocument.presentation-template"}
FONTS = (f'<office:font-face-decls><style:font-face style:name="{FONT}" svg:font-family="{FONT}" '
         'style:font-family-generic="swiss" style:font-pitch="variable"/></office:font-face-decls>')
TEXT_FONT = (f'style:font-name="{FONT}" style:font-name-asian="{FONT}" style:font-name-complex="{FONT}"')


def package(kind: str, title: str, content: str, styles: str) -> bytes:
    """An OpenDocument package: `mimetype` first and stored (the format's rule), then the parts and the manifest."""
    meta = (f'<?xml version="1.0" encoding="UTF-8"?>\n<office:document-meta {XMLNS} office:version="1.3">'
            f'<office:meta><dc:title>{escape(title)}</dc:title><meta:generator>Paragon PR7-OS</meta:generator>'
            '</office:meta></office:document-meta>')
    manifest = ('<?xml version="1.0" encoding="UTF-8"?>\n<manifest:manifest '
                'xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.3">'
                f'<manifest:file-entry manifest:full-path="/" manifest:version="1.3" manifest:media-type="{MIME[kind]}"/>'
                + "".join(f'<manifest:file-entry manifest:full-path="{p}" manifest:media-type="text/xml"/>'
                          for p in ("content.xml", "styles.xml", "meta.xml"))
                + "</manifest:manifest>")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(zipfile.ZipInfo("mimetype"), MIME[kind], compress_type=zipfile.ZIP_STORED)
        for name, data in (("content.xml", content), ("styles.xml", styles), ("meta.xml", meta),
                           ("META-INF/manifest.xml", manifest)):
            z.writestr(name, data, compress_type=zipfile.ZIP_DEFLATED)
    return buf.getvalue()


def _doc(root: str, body: str) -> str:
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<office:{root} {XMLNS} office:version="1.3">{body}</office:{root}>'


def _hold(text: str) -> str:
    """A click-to-replace placeholder (Writer's own kind: one click selects it, typing replaces it)."""
    return f'<text:placeholder text:placeholder-type="text">&lt;{escape(text)}&gt;</text:placeholder>'


# ----------------------------------------------------------------------------------------------- PR7-WD (Writer)
def _writer_styles() -> str:
    def para(name, display, parent, text="", paragraph="", extra=""):
        return (f'<style:style style:name="{name}" style:display-name="{display}" style:family="paragraph" '
                f'style:parent-style-name="{parent}" style:class="text"{extra}>'
                + (f"<style:paragraph-properties {paragraph}/>" if paragraph else "")
                + (f"<style:text-properties {text}/>" if text else "") + "</style:style>")
    styles = (
        '<style:default-style style:family="paragraph"><style:paragraph-properties fo:line-height="135%"/>'
        f'<style:text-properties {TEXT_FONT} fo:font-size="11pt" style:font-size-asian="11pt" '
        f'style:font-size-complex="11pt" fo:color="{INK}"/></style:default-style>'
        '<style:style style:name="Standard" style:family="paragraph" style:class="text"/>'
        + para("Text_20_body", "Text Body", "Standard", paragraph='fo:margin-top="0cm" fo:margin-bottom="0.28cm"')
        + para("Heading", "Heading", "Standard",
               text=f'fo:font-weight="600" style:font-weight-asian="600" style:font-weight-complex="600" fo:color="{RED}"',
               paragraph='fo:margin-top="0.7cm" fo:margin-bottom="0.25cm" fo:keep-with-next="always"',
               extra=' style:next-style-name="Text_20_body"')
        + para("Heading_20_1", "Heading 1", "Heading", text='fo:font-size="19pt"',
               extra=' style:default-outline-level="1" style:next-style-name="Text_20_body"')
        + para("Heading_20_2", "Heading 2", "Heading", text=f'fo:font-size="14pt" fo:color="{INK}"',
               extra=' style:default-outline-level="2" style:next-style-name="Text_20_body"')
        + para("Heading_20_3", "Heading 3", "Heading", text=f'fo:font-size="11.5pt" fo:color="{ORANGE}"',
               extra=' style:default-outline-level="3" style:next-style-name="Text_20_body"')
        + para("Title", "Title", "Standard",
               text=f'fo:font-size="30pt" fo:font-weight="700" style:font-weight-asian="700" fo:color="{ONYX}" '
                    'fo:letter-spacing="-0.02cm"',
               paragraph=f'fo:margin-bottom="0.2cm" fo:padding-bottom="0.25cm" fo:border-bottom="0.09cm solid {RED}"',
               extra=' style:next-style-name="Subtitle"')
        + para("Subtitle", "Subtitle", "Standard", text=f'fo:font-size="13pt" fo:color="{DIM}"',
               paragraph='fo:margin-top="0.2cm" fo:margin-bottom="0.9cm"', extra=' style:next-style-name="Text_20_body"')
        + para("Paragon_20_Label", "Paragon Label", "Standard",
               text=f'fo:font-size="8pt" fo:font-weight="600" fo:letter-spacing="0.06cm" fo:color="{RED}" '
                    'fo:text-transform="uppercase"',
               paragraph='fo:margin-bottom="0.1cm"')
        + para("Paragon_20_Quiet", "Paragon Quiet", "Standard", text=f'fo:font-size="9.5pt" fo:color="{DIM}"')
        + para("Footer", "Footer", "Standard",
               text=f'fo:font-size="8.5pt" fo:color="{DIM}"',
               paragraph=f'fo:text-align="end" fo:padding-top="0.2cm" fo:border-top="0.02cm solid {RULE}"')
    )
    auto = ('<style:page-layout style:name="pm1"><style:page-layout-properties fo:margin-top="2cm" '
            'fo:margin-bottom="1.6cm" fo:margin-left="2.2cm" fo:margin-right="2.2cm"/><style:footer-style>'
            '<style:header-footer-properties fo:min-height="0cm" fo:margin-top="0.6cm"/></style:footer-style>'
            '</style:page-layout>')
    master = ('<style:master-page style:name="Standard" style:page-layout-name="pm1"><style:footer>'
              '<text:p text:style-name="Footer"><text:page-number text:select-page="current">1</text:page-number>'
              '</text:p></style:footer></style:master-page>')
    return _doc("document-styles", f"{FONTS}<office:styles>{styles}</office:styles>"
                f"<office:automatic-styles>{auto}</office:automatic-styles>"
                f"<office:master-styles>{master}</office:master-styles>")


DATE = '<text:date style:data-style-name="date" text:fixed="false">Date</text:date>'   # today, when opened
DATE_STYLE = ('<number:date-style style:name="date" number:automatic-order="true"><number:day/><number:text> '
              '</number:text><number:month number:textual="true" number:style="long"/><number:text> </number:text>'
              '<number:year number:style="long"/></number:date-style>')


def _writer(paragraphs: list[tuple[str, str]]) -> str:
    body = "".join(f'<text:{"h" if s.startswith("Heading") else "p"} text:style-name="{s}"'
                   + (f' text:outline-level="{s[-1]}"' if s.startswith("Heading_20_") else "")
                   + f'>{t}</text:{"h" if s.startswith("Heading") else "p"}>' for s, t in paragraphs)
    return _doc("document-content", f"{FONTS}<office:automatic-styles>{DATE_STYLE}</office:automatic-styles>"
                f"<office:body><office:text>{body}</office:text></office:body>")


def letter() -> bytes:
    content = _writer([
        ("Paragon_20_Label", "From"),
        ("Paragon_20_Quiet", _hold("Your name")),
        ("Paragon_20_Quiet", _hold("Street and number")),
        ("Paragon_20_Quiet", _hold("Town and postcode")),
        ("Standard", ""),
        ("Paragon_20_Label", "To"),
        ("Standard", _hold("Their name")),
        ("Standard", _hold("Street and number")),
        ("Standard", _hold("Town and postcode")),
        ("Standard", ""),
        ("Paragon_20_Quiet", DATE),
        ("Heading_20_2", _hold("Subject")),
        ("Text_20_body", f"Dear {_hold('name')},"),
        ("Text_20_body", _hold("Your letter")),
        ("Text_20_body", "Kind regards,"),
        ("Standard", ""),
        ("Standard", _hold("Your name")),
    ])
    return package("ott", "Paragon Letter", content, _writer_styles())


def report() -> bytes:
    content = _writer([
        ("Paragon_20_Label", "Report"),
        ("Title", _hold("Title")),
        ("Subtitle", f"{_hold('What it is about')} · {DATE}"),
        ("Heading_20_1", "Summary"),
        ("Text_20_body", _hold("The short version: what you found and what should happen next")),
        ("Heading_20_1", "Background"),
        ("Text_20_body", _hold("Why this report exists")),
        ("Heading_20_2", _hold("A part of it")),
        ("Text_20_body", _hold("Details")),
        ("Heading_20_3", _hold("A smaller point")),
        ("Text_20_body", _hold("Details")),
        ("Heading_20_1", "Next steps"),
        ("Text_20_body", _hold("Who does what, and by when")),
    ])
    return package("ott", "Paragon Report", content, _writer_styles())


# ----------------------------------------------------------------------------------------------- PR7-SH (Calc)
def _calc_styles() -> str:
    return _doc("document-styles", FONTS + (
        '<office:styles>'
        '<number:number-style style:name="money"><number:number number:decimal-places="2" '
        'number:min-decimal-places="2" number:min-integer-digits="1" number:grouping="true"/></number:number-style>'
        f'<number:number-style style:name="money-neg"><style:text-properties fo:color="{RED}"/>'
        '<number:text>-</number:text><number:number number:decimal-places="2" number:min-decimal-places="2" '
        'number:min-integer-digits="1" number:grouping="true"/>'
        '<style:map style:condition="value()&gt;=0" style:apply-style-name="money"/></number:number-style>'
        '<style:default-style style:family="table-cell">'
        f'<style:text-properties {TEXT_FONT} fo:font-size="10pt" fo:color="{INK}"/></style:default-style>'
        '<style:style style:name="Default" style:family="table-cell"/>'
        '<style:style style:name="Paragon_20_Title" style:display-name="Paragon Title" style:family="table-cell" '
        'style:parent-style-name="Default"><style:table-cell-properties style:vertical-align="bottom"/>'
        f'<style:text-properties fo:font-size="20pt" fo:font-weight="700" fo:color="{ONYX}"/></style:style>'
        '<style:style style:name="Paragon_20_Note" style:display-name="Paragon Note" style:family="table-cell" '
        f'style:parent-style-name="Default"><style:text-properties fo:font-size="9pt" fo:color="{DIM}"/></style:style>'
        '<style:style style:name="Paragon_20_Header" style:display-name="Paragon Header" style:family="table-cell" '
        f'style:parent-style-name="Default"><style:table-cell-properties fo:background-color="{ONYX}" '
        f'fo:padding="0.1cm" fo:border-bottom="0.06cm solid {RED}" style:vertical-align="middle"/>'
        f'<style:text-properties fo:font-size="9pt" fo:font-weight="600" fo:color="{PEARL}" '
        'fo:text-transform="uppercase"/></style:style>'
        '<style:style style:name="Paragon_20_Header_20_Money" style:display-name="Paragon Header Money" '
        'style:family="table-cell" style:parent-style-name="Paragon_20_Header">'
        '<style:paragraph-properties fo:text-align="end"/></style:style>'
        '<style:style style:name="Paragon_20_Item" style:display-name="Paragon Item" style:family="table-cell" '
        f'style:parent-style-name="Default"><style:table-cell-properties fo:padding="0.08cm" '
        f'fo:border-bottom="0.02cm solid {RULE}"/></style:style>'
        '<style:style style:name="Paragon_20_Money" style:display-name="Paragon Money" style:family="table-cell" '
        'style:parent-style-name="Paragon_20_Item" style:data-style-name="money-neg">'
        '<style:paragraph-properties fo:text-align="end"/></style:style>'
        '<style:style style:name="Paragon_20_Total" style:display-name="Paragon Total" style:family="table-cell" '
        f'style:parent-style-name="Default"><style:table-cell-properties fo:background-color="{BAND}" '
        f'fo:padding="0.1cm" fo:border-top="0.06cm solid {RED}"/>'
        f'<style:text-properties fo:font-weight="700" fo:color="{ONYX}"/></style:style>'
        '<style:style style:name="Paragon_20_Total_20_Money" style:display-name="Paragon Total Money" '
        'style:family="table-cell" style:parent-style-name="Paragon_20_Total" style:data-style-name="money-neg">'
        '<style:paragraph-properties fo:text-align="end"/></style:style>'
        '</office:styles>'))


def budget() -> bytes:
    styles = _calc_styles()
    rows = ["Home", "Bills", "Food", "Transport", "Health", "Going out", "Savings", "Other"]
    first, last = 5, 4 + len(rows)

    def cell(style, value=None, formula=None, text=None):
        a = f'table:style-name="{style}"'
        if formula:
            a += f' table:formula="of:={formula}" office:value-type="float" office:value="0"'
        elif value is not None:
            a += f' office:value-type="float" office:value="{value}"'
        inner = f"<text:p>{escape(text)}</text:p>" if text is not None else ""
        if text is not None and value is None and not formula:
            a += ' office:value-type="string"'
        return f"<table:table-cell {a}>{inner}</table:table-cell>"

    body = ['<table:table-column table:style-name="co1"/>',
            '<table:table-column table:style-name="co2" table:number-columns-repeated="3"/>',
            '<table:table-row table:style-name="ro1">' + cell("Paragon_20_Title", text="Budget")
            + cell("Default") * 3 + "</table:table-row>",
            '<table:table-row>' + cell("Paragon_20_Note", text="Fill in Planned and Actual; Difference works itself out")
            + cell("Default") * 3 + "</table:table-row>",
            '<table:table-row>' + cell("Default") * 4 + "</table:table-row>",
            '<table:table-row table:style-name="ro2">' + cell("Paragon_20_Header", text="Category")
            + "".join(cell("Paragon_20_Header_20_Money", text=t) for t in ("Planned", "Actual", "Difference"))
            + "</table:table-row>"]
    for i, name in enumerate(rows):
        r = first + i
        body.append('<table:table-row table:style-name="ro3">' + cell("Paragon_20_Item", text=name)
                    + cell("Paragon_20_Money", 0) + cell("Paragon_20_Money", 0)
                    + cell("Paragon_20_Money", formula=f"[.B{r}]-[.C{r}]") + "</table:table-row>")
    body.append('<table:table-row table:style-name="ro2">' + cell("Paragon_20_Total", text="Total")
                + "".join(cell("Paragon_20_Total_20_Money", formula=f"SUM([.{c}{first}:.{c}{last}])") for c in "BCD")
                + "</table:table-row>")
    auto = ('<style:style style:name="co1" style:family="table-column"><style:table-column-properties '
            'style:column-width="5.2cm"/></style:style><style:style style:name="co2" style:family="table-column">'
            '<style:table-column-properties style:column-width="3.4cm"/></style:style>'
            '<style:style style:name="ro1" style:family="table-row"><style:table-row-properties '
            'style:row-height="1.1cm" style:use-optimal-row-height="false"/></style:style>'
            '<style:style style:name="ro2" style:family="table-row"><style:table-row-properties '
            'style:row-height="0.75cm" style:use-optimal-row-height="false"/></style:style>'
            '<style:style style:name="ro3" style:family="table-row"><style:table-row-properties '
            'style:row-height="0.62cm" style:use-optimal-row-height="false"/></style:style>'
            '<style:style style:name="ta1" style:family="table" style:master-page-name="Default">'
            '<style:table-properties table:display="true"/></style:style>')
    content = _doc("document-content", f"{FONTS}<office:automatic-styles>{auto}</office:automatic-styles>"
                   '<office:body><office:spreadsheet><table:table table:name="Budget" table:style-name="ta1">'
                   + "".join(body) + "</table:table></office:spreadsheet></office:body>")
    return package("ots", "Paragon Budget", content, styles)


# ----------------------------------------------------------------------------------------------- PR7-SL (Impress)
SLIDE_W, SLIDE_H = 28.0, 15.75          # 16:9


def _slide_styles() -> str:
    """The 16:9 master "Paragon": the splash's onyx, the title in pearl, the family gradient as a thin bar at the foot
    (a fill, never text)."""
    w, h = SLIDE_W, SLIDE_H
    # Impress's presentation styles are named after the master ("Paragon-title" ...); the master's background is
    # "Paragon-background"'s fill (not the master page's own style)
    pres = lambda name, text, extra="", fill='draw:fill="none"': (            # noqa: E731
        f'<style:style style:name="Paragon-{name}" style:family="presentation">'
        f'<style:graphic-properties draw:stroke="none" {fill}{extra}/>'
        f'<style:text-properties {TEXT_FONT} {text}/></style:style>')
    presentation = (pres("title", f'fo:font-size="36pt" fo:font-weight="700" fo:color="{PEARL}"',
                         ' draw:textarea-vertical-align="bottom"')
                    + pres("subtitle", 'fo:font-size="18pt" fo:color="#8A8A92"')        # OBSIDIAN's quiet text
                    + "".join(pres(f"outline{n}", f'fo:font-size="{22 - 2 * min(n - 1, 4)}pt" fo:color="{PEARL}"')
                              for n in range(1, 10))
                    + pres("notes", f'fo:font-size="14pt" fo:color="{INK}"')
                    + pres("background", "", "", f'draw:fill="solid" draw:fill-color="{NIGHT}"')
                    + pres("backgroundobjects", ""))
    return _doc("document-styles", FONTS + (
        '<office:styles>'
        f'<draw:gradient draw:name="Paragon" draw:display-name="Paragon" draw:style="linear" draw:start-color="{RED}" '
        f'draw:end-color="{ORANGE}" draw:start-intensity="100%" draw:end-intensity="100%" draw:angle="90deg" '
        'draw:border="0%"/>'
        '<style:default-style style:family="graphic">'
        f'<style:text-properties {TEXT_FONT} fo:color="{PEARL}"/></style:default-style>'
        + presentation + '</office:styles>'
        '<office:automatic-styles>'
        '<style:style style:name="dp1" style:family="drawing-page"><style:drawing-page-properties '
        f'draw:background-size="full" draw:fill="solid" draw:fill-color="{NIGHT}"/></style:style>'
        '<style:style style:name="gr1" style:family="graphic"><style:graphic-properties draw:stroke="none" '
        'draw:fill="gradient" draw:fill-gradient-name="Paragon"/></style:style>'
        '<style:page-layout style:name="PM1"><style:page-layout-properties fo:margin-top="0cm" fo:margin-bottom="0cm" '
        f'fo:margin-left="0cm" fo:margin-right="0cm" fo:page-width="{w}cm" fo:page-height="{h}cm" '
        'style:print-orientation="landscape"/></style:page-layout>'
        '</office:automatic-styles>'
        '<office:master-styles>'
        '<style:master-page style:name="Paragon" style:page-layout-name="PM1" draw:style-name="dp1">'
        f'<draw:frame presentation:style-name="Paragon-title" draw:layer="backgroundobjects" svg:width="{w - 3.6}cm" '
        f'svg:height="2.4cm" svg:x="1.8cm" svg:y="1.2cm" presentation:class="title" presentation:placeholder="true">'
        '<draw:text-box/></draw:frame>'
        f'<draw:frame presentation:style-name="Paragon-outline1" draw:layer="backgroundobjects" '
        f'svg:width="{w - 3.6}cm" svg:height="{h - 6.2}cm" svg:x="1.8cm" svg:y="4.2cm" presentation:class="outline" '
        'presentation:placeholder="true"><draw:text-box/></draw:frame>'
        f'<draw:rect draw:style-name="gr1" draw:layer="backgroundobjects" svg:width="{w}cm" svg:height="0.22cm" '
        f'svg:x="0cm" svg:y="{h - 0.22}cm"/>'
        '</style:master-page></office:master-styles>'))


SLIDE_AUTO = ('<style:style style:name="dp2" style:family="drawing-page"><style:drawing-page-properties '
              'presentation:display-footer="false" presentation:display-page-number="false" '
              'presentation:display-date-time="false"/></style:style>')


def _title_slide(title: str, subtitle: str) -> str:
    w, h = SLIDE_W, SLIDE_H
    return (f'<draw:page draw:name="Title" draw:style-name="dp2" draw:master-page-name="Paragon" '
            'presentation:presentation-page-layout-name="AL1T0">'
            f'<draw:frame presentation:style-name="Paragon-title" svg:width="{w - 3.6}cm" svg:height="3.2cm" '
            f'svg:x="1.8cm" svg:y="{h / 2 - 3.4}cm" presentation:class="title"'
            + (' presentation:placeholder="true"><draw:text-box/>' if not title else
               f'><draw:text-box><text:p>{title}</text:p></draw:text-box>') + '</draw:frame>'
            f'<draw:frame presentation:style-name="Paragon-subtitle" svg:width="{w - 3.6}cm" svg:height="1.6cm" '
            f'svg:x="1.8cm" svg:y="{h / 2 + 0.1}cm" presentation:class="subtitle"'
            + (' presentation:placeholder="true"><draw:text-box/>' if not subtitle else
               f'><draw:text-box><text:p>{subtitle}</text:p></draw:text-box>') + '</draw:frame></draw:page>')


def slides() -> bytes:
    """The master and two slides to start from: a title slide and a content slide."""
    w, h = SLIDE_W, SLIDE_H
    styles = _slide_styles()
    slide_auto = SLIDE_AUTO
    title_slide = _title_slide("Title", "What it is about")
    content_slide = (f'<draw:page draw:name="Content" draw:style-name="dp2" draw:master-page-name="Paragon" '
                     'presentation:presentation-page-layout-name="AL2T1">'
                     f'<draw:frame presentation:style-name="Paragon-title" svg:width="{w - 3.6}cm" svg:height="2.4cm" '
                     'svg:x="1.8cm" svg:y="1.2cm" presentation:class="title">'
                     '<draw:text-box><text:p>A heading</text:p></draw:text-box></draw:frame>'
                     f'<draw:frame presentation:style-name="Paragon-outline1" svg:width="{w - 3.6}cm" '
                     f'svg:height="{h - 6.2}cm" svg:x="1.8cm" svg:y="4.2cm" presentation:class="outline">'
                     '<draw:text-box><text:list><text:list-item><text:p>A point</text:p></text:list-item>'
                     '<text:list-item><text:p>Another point</text:p></text:list-item></text:list></draw:text-box>'
                     '</draw:frame></draw:page>')
    content = _doc("document-content", f"{FONTS}<office:automatic-styles>{slide_auto}</office:automatic-styles>"
                   f"<office:body><office:presentation>{title_slide}{content_slide}</office:presentation></office:body>")
    return package("otp", "Paragon Slides", content, styles)


# ----------------------------------------------------------------------------------------------- the defaults
# What File > New starts from in PR7-WD / PR7-SH / PR7-SL (paragon-<module>.xcd's ooSetupFactoryTemplateFile): the
# family's styles with nothing written in them.
def document() -> bytes:
    return package("ott", "Paragon Document", _writer([("Text_20_body", "")]), _writer_styles())


def sheet() -> bytes:
    content = _doc("document-content", f"{FONTS}<office:automatic-styles/><office:body><office:spreadsheet>"
                   '<table:table table:name="Sheet1"><table:table-column/><table:table-row><table:table-cell/>'
                   "</table:table-row></table:table></office:spreadsheet></office:body>")
    return package("ots", "Paragon Sheet", content, _calc_styles())


def presentation() -> bytes:
    content = _doc("document-content", f"{FONTS}<office:automatic-styles>{SLIDE_AUTO}</office:automatic-styles>"
                   f"<office:body><office:presentation>{_title_slide('', '')}</office:presentation></office:body>")
    return package("otp", "Paragon Presentation", content, _slide_styles())


TEMPLATES = {"Paragon Letter.ott": letter, "Paragon Report.ott": report, "Paragon Budget.ots": budget,
             "Paragon Slides.otp": slides}
DEFAULTS = {"document.ott": document, "sheet.ots": sheet, "presentation.otp": presentation}
# Every template file carries this time, whatever the build's: a document made from a template remembers the
# template's time, and LibreOffice offers to update its styles whenever the file is newer, which a fresh time in every
# PR7-OS update would do. Change it only to offer that on purpose.
TEMPLATE_TIME = 1_793_000_000           # 2026-10-26


def write(folder: Path, which: dict | None = None) -> list[Path]:
    import os
    folder.mkdir(parents=True, exist_ok=True)
    out = []
    for name, make in (TEMPLATES if which is None else which).items():
        (folder / name).write_bytes(make())
        os.utime(folder / name, (TEMPLATE_TIME, TEMPLATE_TIME))
        out.append(folder / name)
    return out


if __name__ == "__main__":
    for p in write(Path(sys.argv[1])) + write(Path(sys.argv[1]), DEFAULTS):
        print(p)
