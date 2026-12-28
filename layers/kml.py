"""Writes layers as KMZ files (a zip with the KML and its icons) that Google My Maps can import."""
import io
import re
import zipfile
from xml.sax.saxutils import escape

MAX_FEATURES = 2000  # My Maps' limit for one layer
MAX_BYTES = 5_000_000  # and for one KML file

ICON = ('<Style id="{id}"><IconStyle><scale>1.1</scale><Icon><href>icons/{id}.png</href></Icon>'
        '<hotSpot x="0.5" y="0.0" xunits="fraction" yunits="fraction"/></IconStyle>'
        '<LabelStyle><scale>0</scale></LabelStyle></Style>')
# KML colours are alpha, blue, green, red.
ZONE = ('<Style id="zone"><LineStyle><color>ff2036e8</color><width>3</width></LineStyle>'
        '<PolyStyle><color>661c1cc6</color></PolyStyle></Style>')


def _ring(ring):
    return ("<LinearRing><coordinates>" + " ".join(f"{x:.6f},{y:.6f}" for x, y, *_ in ring.coords)
            + "</coordinates></LinearRing>")


def _mark(name, html, style, geometry):
    html = html.replace("]]>", "")
    return (f"<Placemark><name>{escape(name)}</name><description><![CDATA[{html}]]></description>"
            f"<styleUrl>#{style}</styleUrl>{geometry}</Placemark>")


def area(name, html, polygon):
    holes = "".join(f"<innerBoundaryIs>{_ring(r)}</innerBoundaryIs>" for r in polygon.interiors)
    return _mark(name, html, "zone",
                 f"<Polygon><outerBoundaryIs>{_ring(polygon.exterior)}</outerBoundaryIs>{holes}</Polygon>")


def pin(name, html, icon, lon, lat):
    return _mark(name, html, icon, f"<Point><coordinates>{lon:.6f},{lat:.6f}</coordinates></Point>")


def saved(path):
    """The marks in a layer written earlier, as text, or none when there's no such file."""
    if not path.exists():
        return []
    with zipfile.ZipFile(path) as pack:
        return re.findall(r"<Placemark>.*?</Placemark>", pack.read("doc.kml").decode(), re.S)


def of_city(marks, city):
    return [m for m in marks if m.split("</name>")[0].endswith(f", {escape(city)}")]


def of_source(marks, source):
    return [m for m in marks if f">{escape(source)}</a>]]>" in m]


def incidents_in(marks):
    """How many incidents these areas say they hold (pins repeat their area's number, so they don't count)."""
    found = (re.search(r"<b>([\d,]+) serious incidents", m) for m in marks if "<Polygon>" in m)
    return sum(int(f[1].replace(",", "")) for f in found if f)


def write(path, title, about, marks, icons):
    """Writes [marks] as the layer [title]. [icons] is {name: png bytes}. Fails if My Maps would refuse the file."""
    if len(marks) > MAX_FEATURES:
        raise ValueError(f"{title}: {len(marks)} features, My Maps takes {MAX_FEATURES}")
    styles = "".join(ICON.format(id=name) for name in icons)
    text = ('<?xml version="1.0" encoding="UTF-8"?>\n<kml xmlns="http://www.opengis.net/kml/2.2"><Document>'
            f"<name>{escape(title)}</name><description>{escape(about)}</description>{ZONE}{styles}\n"
            + "\n".join(marks) + "\n</Document></kml>\n").encode()
    if len(text) > MAX_BYTES:
        raise ValueError(f"{title}: {len(text)} bytes, My Maps takes {MAX_BYTES}")
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as pack:
        def put(name, data):  # a fixed time, so the same data makes the same file
            pack.writestr(zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0)), data, zipfile.ZIP_DEFLATED)
        put("doc.kml", text)
        for name, data in icons.items():
            put(f"icons/{name}.png", data)
    path.write_bytes(out.getvalue())
