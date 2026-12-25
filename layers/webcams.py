"""Cameras that cities and road authorities publish for everyone to watch.

Only official feeds are listed. Never add a source that lists private or unsecured cameras: those people didn't choose
to be watched.
"""
from dataclasses import dataclass
from typing import Callable, Iterable

from .net import arcgis, get_json, socrata

VIDEO, CLIP, PICTURE = "Live video", "Short video clips, renewed every few minutes", "Live picture, renewed every few minutes"


@dataclass(frozen=True)
class Camera:
    name: str
    lat: float
    lon: float
    link: str  # what to open to watch it
    picture: str = ""  # a still that can be shown in the map's card
    kind: str = PICTURE


@dataclass(frozen=True)
class Source:
    name: str
    layer: str
    fetch: Callable[[], Iterable[Camera]]
    url: str


def vancouver():
    base = "https://opendata.vancouver.ca/api/explore/v2.1/catalog/datasets/web-cam-url-links/exports/json"
    for row in get_json(base):
        place = row["geo_point_2d"]
        yield Camera(row["name"], place["lat"], place["lon"], row["url"])


def drivebc():
    for row in get_json("https://www.drivebc.ca/api/webcams/"):
        if row["is_on"] and row["should_appear"]:
            lon, lat = row["location"]["coordinates"]
            yield Camera(row["name"], lat, lon, f"https://www.drivebc.ca/cameras/{row['id']}",
                         f"https://www.drivebc.ca/images/{row['id']}.jpg")


def toronto():
    package = get_json("https://ckan0.cf.opendata.inter.prod-toronto.ca/api/3/action/package_show",
                       {"id": "traffic-cameras"})
    url = next(r["url"] for r in package["result"]["resources"] if r["name"].endswith("4326.geojson"))
    for feature in get_json(url)["features"]:
        row, spot = feature["properties"], feature["geometry"]["coordinates"]
        while isinstance(spot[0], list):  # each camera is a MultiPoint of one
            spot = spot[0]
        yield Camera(f"{row['MAINROAD']} at {row['CROSSROAD']}".title(), spot[1], spot[0], row["IMAGEURL"],
                     row["IMAGEURL"])


def calgary():
    for row in socrata("data.calgary.ca", "k7p9-kppz", "point IS NOT NULL", "camera_url,camera_location,point"):
        lon, lat = row["point"]["coordinates"]
        yield Camera(row["camera_location"], lat, lon, row["camera_url"]["url"], row["camera_url"]["url"])


def seattle():
    for spot in get_json("https://web.seattle.gov/Travelers/api/Map/Data", {"zoomId": 13, "type": 2})["Features"]:
        lat, lon = spot["PointCoordinate"]
        for row in spot["Cameras"]:
            if row["Type"] == "sdot":
                url = "https://www.seattle.gov/trafficcams/images/" + row["ImageUrl"]
                yield Camera(row["Description"], lat, lon, url, url)


def caltrans(district):
    def fetch():
        url = f"https://cwwp2.dot.ca.gov/data/d{district}/cctv/cctvStatusD{district:02d}.json"
        for item in get_json(url)["data"]:
            row = item["cctv"]
            if row["inService"] != "true":
                continue
            place, images = row["location"], row["imageData"]
            still = images["static"]["currentImageURL"]
            stream = images.get("streamingVideoURL", "")
            if stream or still:
                yield Camera(place["locationName"], float(place["latitude"]), float(place["longitude"]),
                             stream or still, still, VIDEO if stream else PICTURE)
    return fetch


def austin():
    rows = socrata("data.austintexas.gov", "b4k4-adkb", "camera_status='TURNED_ON' AND location IS NOT NULL",
                   "location_name,screenshot_address,location")
    for row in rows:
        lon, lat = row["location"]["coordinates"]
        yield Camera(row["location_name"].strip().title(), lat, lon, row["screenshot_address"],
                     row["screenshot_address"])


def new_york():
    for row in get_json("https://webcams.nyctmc.org/api/cameras"):
        if row["isOnline"] == "true":
            yield Camera(row["name"], row["latitude"], row["longitude"], row["imageUrl"], row["imageUrl"])


def chicago():
    layer = ("https://services2.arcgis.com/aIrBD8yn1TDTEXoz/arcgis/rest/services/TrafficCamerasTM_Public/"
             "FeatureServer/0")
    where = "TooOld='false' AND y>41.6 AND y<42.1 AND x>-88.0 AND x<-87.5"
    for row in arcgis(layer, where, "ImgPath,CameraLocation,SnapShot"):
        yield Camera(row["CameraLocation"], row["_lat"], row["_lon"], row["ImgPath"], row["SnapShot"])


def maryland():
    url = "https://chartexp1.sha.maryland.gov/CHARTExportClientService/getCameraMapDataJSON.do"
    for row in get_json(url)["data"]:
        if row["commMode"] == "ONLINE" and row["opStatus"] == "OK":
            yield Camera(row["description"], row["lat"], row["lon"], row["publicVideoURL"], kind=VIDEO)


def london():
    for row in get_json("https://api.tfl.gov.uk/Place/Type/JamCam"):
        facts = {p["key"]: p["value"] for p in row["additionalProperties"]}
        if facts.get("available") == "true" and facts.get("videoUrl"):
            yield Camera(row["commonName"], row["lat"], row["lon"], facts["videoUrl"], facts.get("imageUrl", ""), CLIP)


CANADA, WEST, CENTRAL, EAST, UK = "Canada", "US West", "US Central", "US East", "UK"
SOURCES = [
    Source("City of Vancouver", CANADA, vancouver, "https://trafficcams.vancouver.ca/"),
    Source("DriveBC", CANADA, drivebc, "https://www.drivebc.ca/cameras"),
    Source("City of Toronto", CANADA, toronto, "https://open.toronto.ca/dataset/traffic-cameras/"),
    Source("City of Calgary", CANADA, calgary, "https://trafficcam.calgary.ca/"),
    Source("Seattle Department of Transportation", WEST, seattle, "https://web.seattle.gov/Travelers/"),
    Source("Caltrans, San Francisco Bay Area", WEST, caltrans(4), "https://cwwp2.dot.ca.gov/vm/streamlist.htm"),
    Source("Caltrans, Los Angeles", WEST, caltrans(7), "https://cwwp2.dot.ca.gov/vm/streamlist.htm"),
    Source("New York City DOT", EAST, new_york, "https://webcams.nyctmc.org/"),
    Source("Travel Midwest (Chicago)", CENTRAL, chicago, "https://travelmidwest.com/"),
    Source("Maryland CHART", EAST, maryland, "https://chart.maryland.gov/"),
    Source("Austin Transportation", CENTRAL, austin, "https://data.mobility.austin.gov/traffic-cameras"),
    Source("Transport for London", UK, london, "https://tfl.gov.uk/traffic/status/"),
]


def one_per_place(cameras):
    """The first camera at each spot (~10 m): cameras of one pole would hide each other, and a layer holds 2,000."""
    seen = {}
    for camera in cameras:
        if camera.lat and camera.lon and camera.link:
            seen.setdefault((round(camera.lat, 4), round(camera.lon, 4)), camera)
    return list(seen.values())
