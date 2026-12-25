"""From incidents to red areas.

A city's incidents become a smooth density (a Gaussian around each one). The red areas are the smallest part of the city
that holds [SHARE] of that density: the same rule in every city, so a zone means "where this city's serious crime
concentrates", not "more dangerous than a place in another city".
"""
import math
from collections import Counter
from dataclasses import dataclass, field

import numpy as np
from contourpy import FillType, contour_generator
from scipy.ndimage import gaussian_filter
from shapely.geometry import MultiPoint, Point, Polygon, shape
from shapely.prepared import prep

from .cities import GUN, KNIFE

SHARE = 0.25
AREA_SHARE = 0.5  # for whole neighbourhoods, which are too coarse for a quarter to say much
CELL_M = 75
SPREAD_M = 250  # wider than the block that police round places to
MIN_INCIDENTS = 10
MIN_AREA_M2 = 40_000
EARTH_M = 111_320


@dataclass
class Zone:
    polygon: Polygon  # lon, lat
    incidents: int
    weapons: Counter
    pins: list = field(default_factory=list)  # (weapon or None, lon, lat)
    name: str = ""


def clean(incidents, box):
    """Incidents inside [box], one per case. A case keeps the weapon if any of its rows names one."""
    south, west, north, east = box
    cases, loose = {}, []
    for item in incidents:
        if not (south <= item.lat <= north and west <= item.lon <= east):
            continue
        if item.case is None:
            loose.append(item)
        elif item.case not in cases or rank(item) > rank(cases[item.case]):
            cases[item.case] = item
    return list(cases.values()) + loose


def rank(item):
    return {GUN: 2, KNIFE: 1}.get(item.weapon, 0)


def find_zones(incidents, share=SHARE):
    counted = [i for i in incidents if not i.pin_only]
    if len(counted) < 50:
        return []
    lat0 = sum(i.lat for i in counted) / len(counted)
    lon0 = sum(i.lon for i in counted) / len(counted)
    kx, ky = EARTH_M * math.cos(math.radians(lat0)), EARTH_M

    def flat(items):
        return np.array([((i.lon - lon0) * kx, (i.lat - lat0) * ky) for i in items]).reshape(-1, 2)

    points = flat(counted)
    margin = 5 * SPREAD_M
    low, high = points.min(axis=0) - margin, points.max(axis=0) + margin
    xs, ys = (np.arange(low[k], high[k] + CELL_M, CELL_M) for k in (0, 1))

    def density(items):
        grid, _, _ = np.histogram2d(items[:, 1], items[:, 0], bins=(ys, xs))
        return gaussian_filter(grid, SPREAD_M / CELL_M, mode="constant")

    field_ = density(points)
    ranked = np.sort(field_.ravel())[::-1]
    level = ranked[np.searchsorted(np.cumsum(ranked), share * ranked.sum())]

    mid_x, mid_y = (xs[:-1] + xs[1:]) / 2, (ys[:-1] + ys[1:]) / 2
    outlines, offsets = contour_generator(mid_x, mid_y, field_, fill_type=FillType.OuterOffset).filled(level, np.inf)
    shapes = []
    for ring, offset in zip(outlines, offsets):
        parts = [ring[a:b] for a, b in zip(offset[:-1], offset[1:])]
        polygon = Polygon(parts[0], [p for p in parts[1:] if Polygon(p).area > MIN_AREA_M2]).simplify(15).buffer(0)
        if polygon.geom_type == "Polygon" and polygon.area >= MIN_AREA_M2:
            shapes.append(polygon)

    armed = {w: flat([i for i in incidents if i.weapon == w]) for w in (GUN, KNIFE)}
    zones = []
    for polygon in shapes:
        inside = prep(polygon)

        def within(items):
            west, south, east, north = polygon.bounds
            near = items[(items[:, 0] >= west) & (items[:, 0] <= east) & (items[:, 1] >= south) & (items[:, 1] <= north)]
            return np.array([p for p in near if inside.contains(Point(p))]).reshape(-1, 2)

        held = within(points)
        if len(held) < MIN_INCIDENTS:
            continue
        weapons, pins = Counter(), []
        for weapon, items in armed.items():
            found = within(items)
            weapons[weapon] = len(found)
            if len(found) >= 3:
                pins.append((weapon, *middle(found, polygon)))
        if not pins:
            pins.append((None, *middle(held, polygon)))
        if len(pins) == 2:
            pins = apart(sorted(pins, key=lambda p: -weapons[p[0]]), polygon)
        to_map = lambda x, y: (round(lon0 + x / kx, 6), round(lat0 + y / ky, 6))
        outline = Polygon([to_map(*p) for p in polygon.exterior.coords],
                          [[to_map(*p) for p in hole.coords] for hole in polygon.interiors])
        zones.append(Zone(outline, len(held), weapons, [(w, *to_map(x, y)) for w, x, y in pins]))
    return sorted(zones, key=lambda z: -z.incidents)


def middle(points, polygon):
    """The centre of [points], kept inside the zone. Never one incident's own place."""
    centre = MultiPoint(points).centroid
    if not polygon.contains(centre):
        centre = polygon.representative_point()
    return centre.x, centre.y


def apart(pins, polygon, gap=900):
    """Two pins at least [gap] metres from each other, or only the first where the zone has no room for both."""
    (w1, x1, y1), (w2, x2, y2) = pins
    if math.hypot(x1 - x2, y1 - y2) >= gap:
        return pins
    x, y = (x1 + x2) / 2, (y1 + y2) / 2
    for turn in range(0, 180, 30):
        dx, dy = gap / 2 * math.cos(math.radians(turn)), gap / 2 * math.sin(math.radians(turn))
        if polygon.contains(Point(x - dx, y - dy)) and polygon.contains(Point(x + dx, y + dy)):
            return [(w1, x - dx, y - dy), (w2, x + dx, y + dy)]
    return pins[:1]


def neighbourhood_zones(boundaries, counts, share=AREA_SHARE):
    """The densest neighbourhoods (offences per km²) that together reach [share] of a city's offences."""
    def km2(polygon):
        lat = math.radians(polygon.centroid.y)
        return polygon.area * EARTH_M ** 2 * math.cos(lat) / 1e6

    shapes = {name: shape(geometry) for name, geometry in boundaries.items()}
    total, held, zones = sum(counts.values()), 0, []
    for name in sorted(shapes, key=lambda n: -counts[n] / km2(shapes[n])):
        if held >= share * total:
            break
        held += counts[name]
        polygon = shapes[name]
        if polygon.geom_type == "MultiPolygon":
            polygon = max(polygon.geoms, key=lambda p: p.area)
        spot = polygon.representative_point()
        zones.append(Zone(polygon, counts[name], Counter(), [(None, spot.x, spot.y)], name))
    return zones
