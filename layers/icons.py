"""The map's pins, drawn here so nothing needs a licence: a white drop with a gun, a knife, a warning or a camera."""
import io

from PIL import Image, ImageDraw

SIZE, DETAIL = (64, 80), 8


def _drop(rim):
    image = Image.new("RGBA", (SIZE[0] * DETAIL, SIZE[1] * DETAIL), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)

    def shape(grow, colour):
        d = DETAIL
        draw.polygon([((12 - grow) * d, 46 * d), ((52 + grow) * d, 46 * d), (32 * d, (76 + grow * 1.5) * d)], colour)
        draw.ellipse([(4 - grow) * d, (4 - grow) * d, (60 + grow) * d, (60 + grow) * d], colour)

    shape(2, rim)
    shape(0, "white")
    return image, draw


def _scaled(points):
    return [(x * DETAIL, y * DETAIL) for x, y in points]


def _gun(draw):
    steel, wood = "#37474F", "#6D4C41"
    draw.polygon(_scaled([(40, 30), (50, 30), (54, 48), (45, 49)]), wood)
    draw.rounded_rectangle([p for q in _scaled([(10, 20), (49, 27)]) for p in q], 1.5 * DETAIL, steel)
    draw.rectangle([p for q in _scaled([(12, 17), (14, 21)]) for p in q], steel)
    draw.rounded_rectangle([p for q in _scaled([(27, 18), (41, 33)]) for p in q], 2 * DETAIL, "#546E7A")
    draw.polygon(_scaled([(40, 20), (50, 20), (52, 32), (40, 32)]), steel)
    draw.arc([p for q in _scaled([(31, 29), (43, 41)]) for p in q], 0, 180, steel, 2 * DETAIL)


def _knife(draw):
    draw.polygon(_scaled([(27, 25), (33, 19.5), (48, 36), (52, 47), (41, 41)]), "#90A4AE")
    draw.polygon(_scaled([(27, 25), (30, 22.2), (52, 47), (41, 41)]), "#CFD8DC")
    draw.line(_scaled([(15, 13), (28, 24)]), "#212121", 8 * DETAIL)
    for x, y in ((17, 14.8), (22, 19), (26, 22.4)):
        draw.ellipse([p for q in _scaled([(x - 1, y - 1), (x + 1, y + 1)]) for p in q], "#ECEFF1")


def _warning(draw):
    draw.polygon(_scaled([(32, 12), (52, 47), (12, 47)]), "#D32F2F")
    draw.rounded_rectangle([p for q in _scaled([(30, 24), (34, 36)]) for p in q], 2 * DETAIL, "white")
    draw.ellipse([p for q in _scaled([(29.7, 38.5), (34.3, 43.1)]) for p in q], "white")


def _camera(draw):
    blue = "#1565C0"
    draw.rounded_rectangle([p for q in _scaled([(12, 21), (40, 43)]) for p in q], 4 * DETAIL, blue)
    draw.polygon(_scaled([(42, 30), (53, 22), (53, 42), (42, 34)]), blue)


def png(name):
    rim, paint = {"gun": ("#B71C1C", _gun), "knife": ("#B71C1C", _knife), "warning": ("#B71C1C", _warning),
                  "camera": ("#0D47A1", _camera)}[name]
    image, draw = _drop(rim)
    paint(draw)
    out = io.BytesIO()
    image.resize(SIZE, Image.LANCZOS).save(out, "PNG", optimize=True)
    return out.getvalue()
