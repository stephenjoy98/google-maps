"""Downloads, with retries, for open data portals."""
import json
import time
import urllib.error
import urllib.parse
import urllib.request

AGENT = "Mozilla/5.0 (compatible; crime-zones-layer)"


def get(url, params=None, timeout=180, tries=4):
    """The bytes at [url]. Retries server errors and timeouts, not refusals (4xx other than 429)."""
    if params:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    for attempt in range(tries):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": AGENT})
            with urllib.request.urlopen(request, timeout=timeout) as reply:
                return reply.read()
        except urllib.error.HTTPError as error:
            if (error.code < 500 and error.code != 429) or attempt == tries - 1:
                raise
        except OSError:
            if attempt == tries - 1:
                raise
        time.sleep(3 * 2 ** attempt)


def get_json(url, params=None, **more):
    return json.loads(get(url, params, **more).decode("utf-8-sig"))


def socrata(domain, dataset, where, columns, page=50000):
    """Every row of a Socrata dataset (most US city portals) that matches [where]."""
    offset = 0
    while True:
        rows = get_json(f"https://{domain}/resource/{dataset}.json", {
            "$select": columns, "$where": where, "$order": ":id", "$limit": page, "$offset": offset})
        yield from rows
        if len(rows) < page:
            return
        offset += page


def arcgis(layer, where, columns, page=1000):
    """Every feature's attributes, plus `_lon` and `_lat` in WGS 84, from an ArcGIS layer."""
    # Paging needs a fixed order. The id column's name differs per layer and changes when a city republishes its table
    # (Detroit's did on 2026-12-28), so ask for it.
    about = get_json(layer, {"f": "json"})
    order = about.get("objectIdField") or next(
        (f["name"] for f in about.get("fields") or [] if f["type"] == "esriFieldTypeOID"), "OBJECTID")
    offset = 0
    while True:
        reply = get_json(layer + "/query", {
            "where": where, "outFields": columns, "outSR": 4326, "returnGeometry": "true",
            "orderByFields": order, "resultOffset": offset, "resultRecordCount": page, "f": "json"})
        if "error" in reply:
            raise RuntimeError(f"{layer}: {reply['error']}")
        features = reply.get("features", [])
        for feature in features:
            point = feature.get("geometry") or {}
            yield {**feature["attributes"], "_lon": point.get("x"), "_lat": point.get("y")}
        if not features or not (reply.get("exceededTransferLimit") or len(features) == page):
            return
        offset += len(features)
