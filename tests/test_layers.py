import math
import random
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile
from datetime import date
from pathlib import Path

from shapely.geometry import Point

from layers import icons, kml
from layers.cities import GUN, KNIFE, Incident, rows_to_incidents, weapon_in
from layers.webcams import Camera, one_per_place
from layers.zones import apart, clean, find_zones, neighbourhood_zones

DAY = date(2026, 6, 1)


def cluster(n, lat, lon, spread, seed, **more):
    rng = random.Random(seed)
    return [Incident(DAY, rng.gauss(lat, spread), rng.gauss(lon, spread), **more) for _ in range(n)]


class Weapons(unittest.TestCase):
    def test_reads_the_weapon(self):
        self.assertEqual(weapon_in("AGGRAVATED - HANDGUN"), GUN)
        self.assertEqual(weapon_in("Robbery, W/ Knife"), KNIFE)
        self.assertEqual(weapon_in("KNIFE CUTTING I"), KNIFE)

    def test_no_weapon(self):
        for text in ("Aggravated Assault No Firearm", "STRONG ARM - NO WEAPON", None, "",
                     "Weapon, Deadly, Imitation or Laser Scope, Exhibiting"):
            self.assertIsNone(weapon_in(text), text)


class Cleaning(unittest.TestCase):
    def test_one_per_case_keeping_the_weapon(self):
        rows = [Incident(DAY, 1, 1, None, "a"), Incident(DAY, 1, 1, GUN, "a"), Incident(DAY, 1, 1, None, "b")]
        kept = clean(rows, (0, 0, 2, 2))
        self.assertEqual(sorted(str(i.weapon) for i in kept), ["None", "gun"])

    def test_drops_places_outside_the_city(self):
        self.assertEqual(clean([Incident(DAY, 0, 0)], (40, -80, 41, -79)), [])

    def test_skips_rows_without_a_place(self):
        rows = [{"d": "2026-01-02T00:00", "y": None, "x": "1"}, {"d": "2026-01-02", "y": "4", "x": "1"}]
        self.assertEqual(len(list(rows_to_incidents(rows, "d", "y", "x"))), 1)


class Zones(unittest.TestCase):
    def setUp(self):
        self.spread_out = cluster(600, 49.25, -123.10, 0.03, 1)
        self.hot = cluster(300, 49.28, -123.10, 0.002, 2, weapon=GUN)

    def test_the_hot_spot_is_red_and_the_rest_is_not(self):
        zones = find_zones(self.spread_out + self.hot)
        self.assertTrue(zones[0].polygon.contains(Point(-123.10, 49.28)))
        self.assertFalse(any(z.polygon.contains(Point(-123.16, 49.21)) for z in zones))
        self.assertGreater(zones[0].weapons[GUN], 200)
        self.assertEqual(zones[0].pins[0][0], GUN)

    def test_pins_are_inside_their_zone(self):
        for zone in find_zones(self.spread_out + self.hot):
            for _, lon, lat in zone.pins:
                self.assertTrue(zone.polygon.buffer(1e-5).contains(Point(lon, lat)))

    def test_two_pins_only_where_there_is_room(self):
        pins = [(GUN, 0, 0), (KNIFE, 50, 0)]
        self.assertEqual(apart(pins, Point(0, 0).buffer(300)), pins[:1])
        (_, x1, y1), (_, x2, y2) = apart(pins, Point(0, 0).buffer(1000))
        self.assertAlmostEqual(math.hypot(x1 - x2, y1 - y2), 900)

    def test_pin_only_rows_are_not_counted(self):
        extra = cluster(300, 49.28, -123.10, 0.002, 3, weapon=GUN, pin_only=True)
        plain = find_zones(self.spread_out + self.hot)
        more = find_zones(self.spread_out + self.hot + extra)
        self.assertEqual([z.incidents for z in plain], [z.incidents for z in more])

    def test_too_few_incidents_make_no_zones(self):
        self.assertEqual(find_zones(self.hot[:20]), [])

    def test_neighbourhoods_by_density(self):
        def square(x, size):
            return {"type": "Polygon", "coordinates": [[[x, 49], [x + size, 49], [x + size, 49 + size], [x, 49]]]}
        zones = neighbourhood_zones({"small": square(0, .01), "big": square(1, .1)}, {"small": 60, "big": 50})
        self.assertEqual([z.name for z in zones], ["small"])


class Files(unittest.TestCase):
    def test_kmz_is_valid(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "a.kmz"
            kml.write(path, "A & B", "about", [kml.pin("x < y", "<b>hi</b>", "gun", 1, 2)], {"gun": icons.png("gun")})
            with zipfile.ZipFile(path) as pack:
                self.assertEqual(pack.namelist(), ["doc.kml", "icons/gun.png"])
                self.assertIn("A & B", [e.text for e in ET.fromstring(pack.read("doc.kml")).iter()])

    def test_too_many_for_my_maps(self):
        with self.assertRaises(ValueError):
            kml.write(Path("/nonexistent"), "t", "", ["x"] * 2001, {})

    def test_an_old_layer_gives_back_a_city(self):
        square = Point(0, 0).buffer(1)
        text = "<b>1,234 serious incidents reported</b>"
        marks = [kml.area("Zone 1, York", text, square), kml.pin("Gun crime, York", text, "gun", 1, 2),
                 kml.area("Zone 1, New York", "<b>5 serious incidents reported</b>", square)]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "a.kmz"
            self.assertEqual(kml.saved(path), [])
            kml.write(path, "t", "", marks, {"gun": icons.png("gun")})
            self.assertEqual(kml.saved(path), marks)
        self.assertEqual(kml.of_city(marks, "York"), marks[:2])
        self.assertEqual(kml.incidents_in(kml.of_city(marks, "York")), 1234)

    def test_an_old_layer_gives_back_a_source(self):
        mark = kml.pin("a", 'Source: <a href="u">Caltrans, Los Angeles</a>', "camera", 1, 2)
        self.assertEqual(kml.of_source([mark], "Caltrans, Los Angeles"), [mark])
        self.assertEqual(kml.of_source([mark], "Los Angeles"), [])

    def test_one_camera_per_place(self):
        a, b = Camera("a", 1, 2, "u"), Camera("b", 1.00001, 2, "u")
        self.assertEqual(one_per_place([a, b]), [a])


if __name__ == "__main__":
    unittest.main()
