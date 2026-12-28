#!/usr/bin/env python3
"""Builds the My Maps layers into maps/: "Crime Zones" and "Live Webcams"."""
import argparse
import os
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from html import escape
from pathlib import Path

from layers import icons, kml
from layers.cities import CITIES, GUN, KNIFE, VANCOUVER, a_year_ago, vancouver_neighbourhoods
from layers.webcams import SOURCES, one_per_place
from layers.zones import clean, find_zones, neighbourhood_zones

OUT = Path(__file__).parent / "maps"
CAUTION = ("Where this city's reported serious crime concentrates. Busy places have more reports because more people "
           "are there. It isn't a prediction or advice on where it is safe.")


SHRUNK = 0.5  # a source with less than this share of last time's data is broken or half uploaded, not suddenly calm


KEPT, LOST = "Kept last time's.", "Nothing to keep: it's missing."


def attempt(job):
    """(result, None) or (None, error), so one portal being down doesn't stop the others."""
    try:
        return job(), None
    except Exception as error:  # noqa: BLE001 - reported at the end
        return None, f"{type(error).__name__}: {str(error)[:200]}"


def city_zones(city, since):
    if city is VANCOUVER:
        shapes, counts, first, last = vancouver_neighbourhoods(since)
        return neighbourhood_zones(shapes, counts), first, last
    incidents = clean(city.fetch(since), city.box)
    days = [i.day for i in incidents]
    zones = find_zones(incidents)
    if not zones:
        raise RuntimeError(f"only {len(incidents)} incidents, no zones")
    return zones, min(days), max(days)


def zone_text(city, zone, first, last):
    # A year of months for data that only has the month, else the real days.
    def when(day):
        return f"{day:%B %Y}" if city.country == "UK" else f"{day:%B} {day.day}, {day.year}"
    lines = [f"<b>{zone.incidents:,} serious incidents reported</b>, {when(first)} to {when(last)}"]
    armed = [f"{zone.weapons[w]:,} with a {w}" for w in (GUN, KNIFE) if zone.weapons[w]]
    if armed:
        lines.append("Recorded: " + ", ".join(armed))
    if city.note:
        lines.append(escape(city.note))
    lines += [CAUTION, f'Source: <a href="{city.url}">{escape(city.source)}</a>']
    return "<br><br>".join(lines)


def crime_zones(only):
    since = a_year_ago()
    cities = [c for c in [VANCOUVER, *CITIES] if not only or c.name in only]
    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(lambda c: attempt(lambda: city_zones(c, since)), cities))
    areas, pins, failed = [], [], []
    path = OUT / "Crime Zones.kmz"
    earlier = kml.saved(path)
    for city, (found, error) in zip(cities, results):
        old = kml.of_city(earlier, city.name)
        if not error:
            now, before = sum(z.incidents for z in found[0]), kml.incidents_in(old)
            if now < SHRUNK * before:
                error = f"only {now} incidents in its zones, {before} last time"
        if error:
            failed.append(f"{city.name}: {error}. " + (KEPT if old else LOST))
            areas += [m for m in old if "<Polygon>" in m]
            pins += [m for m in old if "<Polygon>" not in m]
            continue
        zones, first, last = found
        print(f"{city.name}: {len(zones)} zones, {first} to {last}")
        for number, zone in enumerate(zones, 1):
            text = zone_text(city, zone, first, last)
            areas.append(kml.area(f"{zone.name or f'Zone {number}'}, {city.name}", text, zone.polygon))
            for weapon, lon, lat in zone.pins:
                title = {GUN: "Gun crime", KNIFE: "Knife crime"}.get(weapon, "Serious crime")
                pins.append(kml.pin(f"{title}, {city.name}", text, weapon or "warning", lon, lat))
    if areas:
        kml.write(path, "Crime Zones", CAUTION, areas + pins,
                  {n: icons.png(n) for n in (GUN, KNIFE, "warning")})
    return failed


def live_webcams():
    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(lambda s: attempt(lambda: one_per_place(s.fetch())), SOURCES))
    layers, failed = defaultdict(list), []
    for source, (cameras, error) in zip(SOURCES, results):
        old = kml.of_source(kml.saved(OUT / f"Live Webcams {source.layer}.kmz"), source.name)
        if not error and (not cameras or len(cameras) < SHRUNK * len(old)):
            error = f"only {len(cameras)} cameras, {len(old)} last time"
        if error:
            failed.append(f"{source.name}: {error}. " + (KEPT if old else LOST))
            layers[source.layer] += old
            continue
        print(f"{source.name}: {len(cameras)} cameras")
        for camera in cameras:
            picture = f'<img src="{escape(camera.picture)}" width="320"><br><br>' if camera.picture else ""
            text = (f'{picture}<a href="{escape(camera.link)}">Watch</a><br><br>{camera.kind}<br><br>'
                    f'Source: <a href="{source.url}">{escape(source.name)}</a>')
            layers[source.layer].append(kml.pin(camera.name, text, "camera", camera.lon, camera.lat))
    for layer, pins in layers.items():
        title = f"Live Webcams {layer}"
        kml.write(OUT / f"{title}.kmz", title, "Public cameras published by cities and road authorities.", pins,
                  {"camera": icons.png("camera")})
    return failed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("layer", nargs="?", choices=["all", "crime", "webcams"], default="all")
    parser.add_argument("--city", action="append", help="only this city's crime zones, for trying things out")
    options = parser.parse_args()
    OUT.mkdir(exist_ok=True)
    failed = []
    if options.layer != "webcams":
        failed += crime_zones(options.city)
    if options.layer != "crime":
        failed += live_webcams()
    for line in failed:
        print("::warning::" + line if os.environ.get("GITHUB_ACTIONS") else "PROBLEM " + line)
    if os.environ.get("GITHUB_OUTPUT"):  # for the workflow, which alerts after saving what did work
        with open(os.environ["GITHUB_OUTPUT"], "a") as output:
            output.write(f"problems={len(failed)}\n")
    return 1 if any(line.endswith(LOST) for line in failed) else 0


if __name__ == "__main__":
    sys.exit(main())
