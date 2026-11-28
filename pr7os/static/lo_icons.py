"""LibreOffice's Breeze icons in the family's colours (run by setup_look with the apps' Python: Pillow).

    python lo_icons.py SOURCE.zip TARGET.zip

Every colour outside the family's hues (blue, green, cyan, yellow, purple) is moved into pink / red / orange with its
lightness and saturation kept, so the icons read the same, in the family's colours; greys stay. PNGs pixel by pixel
(each distinct colour mapped once: icons use few), SVGs by their colour literals. Anything else is copied as it is."""
import colorsys
import io
import re
import sys
import zipfile

LOW_CHROMA = 0.12           # greys and near-greys: pearl and onyx, left alone (the family rule's own threshold)


def family_hue(deg: float) -> float:
    """Where a hue goes: blues to the family red, greens and yellows to orange, cyans and purples to pink."""
    if deg >= 315 or deg <= 45:
        return deg                                  # already the family's
    if deg < 80:                                    # yellow
        return 38
    if deg < 165:                                   # green
        return 24
    if deg < 200:                                   # cyan
        return 330
    if deg < 265:                                   # blue (Breeze's accent)
        return 350
    return 322                                      # purple


def recolour(r: int, g: int, b: int) -> tuple[int, int, int]:
    if (max(r, g, b) - min(r, g, b)) / 255 < LOW_CHROMA:
        return r, g, b
    h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    nh = family_hue(h * 360) / 360
    nr, ng, nb = colorsys.hls_to_rgb(nh, l, s)
    return round(nr * 255), round(ng * 255), round(nb * 255)


def png(data: bytes) -> bytes:
    from PIL import Image
    img = Image.open(io.BytesIO(data))
    mode = img.mode
    img = img.convert("RGBA")
    cache: dict[tuple[int, int, int], tuple[int, int, int]] = {}
    out = []
    pixels = img.get_flattened_data() if hasattr(img, "get_flattened_data") else img.getdata()   # Pillow 14 drops getdata
    for r, g, b, a in pixels:
        key = (r, g, b)
        if key not in cache:
            cache[key] = recolour(r, g, b)
        out.append(cache[key] + (a,))
    img.putdata(out)
    if mode in ("RGB", "L"):
        img = img.convert(mode)
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=False)
    return buf.getvalue()


HEX = re.compile(r"#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b")


def svg(data: bytes) -> bytes:
    def swap(m: re.Match) -> str:
        v = m.group(1)
        if len(v) == 3:
            v = "".join(c * 2 for c in v)
        r, g, b = (int(v[i:i + 2], 16) for i in (0, 2, 4))
        return "#%02x%02x%02x" % recolour(r, g, b)
    return HEX.sub(swap, data.decode("utf-8", "replace")).encode("utf-8")


def convert(source: str, target: str) -> int:
    count = 0
    with zipfile.ZipFile(source) as zin, zipfile.ZipFile(target + ".part", "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item)
            name = item.filename.lower()
            try:
                if name.endswith(".png"):
                    data, count = png(data), count + 1
                elif name.endswith(".svg"):
                    data, count = svg(data), count + 1
            except Exception:                       # an icon Pillow can't read stays LibreOffice's own
                pass
            zout.writestr(item, data)
    import os
    os.replace(target + ".part", target)
    return count


if __name__ == "__main__":
    print(f"{convert(sys.argv[1], sys.argv[2])} icons in the family's colours")
