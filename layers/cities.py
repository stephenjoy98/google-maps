"""Where each city's crime data comes from.

What counts, the same everywhere as far as the data allows: killings, robberies, aggravated assaults (with a weapon or
serious injury), shootings and weapons offences. Left out: simple assaults, sexual offences, thefts, and domestic
incidents where the police mark them, because they say little about how a street is for someone passing through.

To add a city: write a function that yields [Incident]s since a date and add a [City] to CITIES.
"""
import csv
import io
import re
import zipfile
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Callable, Iterable, Optional

from .net import arcgis, get, get_json, socrata

GUN, KNIFE = "gun", "knife"


@dataclass(frozen=True)
class Incident:
    day: date
    lat: float
    lon: float
    weapon: Optional[str] = None
    case: Optional[str] = None  # one case can have a row per victim or offence; it counts once
    pin_only: bool = False  # already counted in another dataset, but this row knows the weapon


@dataclass(frozen=True)
class City:
    name: str
    country: str
    box: tuple  # south, west, north, east: drops points geocoded to 0,0 or another city
    fetch: Callable[[date], Iterable[Incident]]
    source: str
    url: str
    note: str = ""


def weapon_in(text):
    """The weapon named in an offence's description, if any."""
    text = (text or "").upper()
    if re.search(r"\bNO (FIREARM|WEAPON)|IMITATION", text):
        return None
    if re.search(r"GUN\b|FIREARM|RIFLE|SHOOTING|SHOTS|PISTOL", text):
        return GUN
    if re.search(r"KNIFE|KNIV|CUTTING|STABB", text):
        return KNIFE
    return None


def day_of(value):
    """A date from ISO text or an ArcGIS time in milliseconds."""
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value / 1000, timezone.utc).date()
    return date.fromisoformat(str(value)[:10])


def rows_to_incidents(rows, when, lat, lon, weapon=lambda row: None, case=None, pin_only=False):
    for row in rows:
        try:
            yield Incident(day_of(row[when]), float(row[lat]), float(row[lon]), weapon(row),
                           str(row[case]) if case and row.get(case) else None, pin_only)
        except (KeyError, TypeError, ValueError):
            continue  # no usable place or time, so it can't be on a map


def chicago(since):
    where = (f"date>='{since}' AND domestic=false AND latitude IS NOT NULL AND (primary_type in"
             "('HOMICIDE','ROBBERY','WEAPONS VIOLATION') OR (primary_type in('ASSAULT','BATTERY') AND "
             "description like 'AGG%'))")
    return rows_to_incidents(
        socrata("data.cityofchicago.org", "ijzp-q8t2", where, "case_number,date,description,latitude,longitude"),
        "date", "latitude", "longitude", lambda r: weapon_in(r.get("description")), "case_number")


def new_york(since):
    where = (f"cmplnt_fr_dt>='{since}' AND ofns_desc in('FELONY ASSAULT','ROBBERY','DANGEROUS WEAPONS',"
             "'MURDER & NON-NEGL. MANSLAUGHTER')")
    yield from rows_to_incidents(
        socrata("data.cityofnewyork.us", "5uac-w243", where, "cmplnt_num,cmplnt_fr_dt,latitude,longitude"),
        "cmplnt_fr_dt", "latitude", "longitude", case="cmplnt_num")
    for row in socrata("data.cityofnewyork.us", "5ucz-vwe8", f"occur_date>='{since}'",
                       "incident_key,occur_date,latitude,longitude"):
        try:
            lat, lon = float(row["latitude"]), float(row["longitude"])
        except (KeyError, ValueError):
            continue
        if lat < 0:  # some rows have the two columns swapped
            lat, lon = lon, lat
        yield Incident(day_of(row["occur_date"]), lat, lon, GUN, "shooting " + row["incident_key"], True)


def san_francisco(since):
    where = (f"incident_datetime>='{since}' AND latitude IS NOT NULL AND (incident_category in('Robbery','Homicide',"
             "'Weapons Offense','Weapons Carrying Etc','Weapons Offence') OR (incident_category='Assault' AND "
             "incident_description like 'Assault, Aggravated%'))")
    return rows_to_incidents(
        socrata("data.sfgov.org", "wg3w-h783", where,
                "incident_number,incident_datetime,incident_description,latitude,longitude"),
        "incident_datetime", "latitude", "longitude",
        lambda r: weapon_in(r.get("incident_description")), "incident_number")


def seattle(since):
    where = (f"offense_date>='{since}' AND offense_sub_category in('AGGRAVATED ASSAULT','ROBBERY','HOMICIDE',"
             "'WEAPON LAW VIOLATION')")
    return rows_to_incidents(
        socrata("data.seattle.gov", "tazs-3rd5", where,
                "report_number,offense_date,shooting_type_group,latitude,longitude"),
        "offense_date", "latitude", "longitude",
        lambda r: weapon_in(r.get("shooting_type_group")), "report_number")


def dallas(since):
    where = (f"date1>='{since}' AND (nibrs_crime_category in('ROBBERY','HOMICIDE OFFENSES','WEAPON LAW VIOLATIONS') "
             "OR nibrs_crime='AGG ASSAULT - NFV')")
    for row in socrata("www.dallasopendata.com", "qv6i-rri7", where,
                       "incidentnum,date1,weaponused,geocoded_column", 10000):
        place = row.get("geocoded_column") or {}
        yield from rows_to_incidents(
            [{**row, "lat": place.get("latitude"), "lon": place.get("longitude")}],
            "date1", "lat", "lon", lambda r: weapon_in(r.get("weaponused")), "incidentnum")


def buffalo(since):
    where = f"incident_datetime>='{since}' AND parent_incident_type in('Assault','Robbery','Homicide')"
    return rows_to_incidents(
        socrata("data.buffalony.gov", "d6g9-xbgu", where, "case_number,incident_datetime,latitude,longitude"),
        "incident_datetime", "latitude", "longitude", case="case_number")


def montgomery(since):
    where = (f"start_date>='{since}' AND (crimename2 in('Aggravated Assault','Murder and Nonnegligent Manslaughter',"
             "'Robbery','Weapon Law Violations'))")
    return rows_to_incidents(
        socrata("data.montgomerycountymd.gov", "icn6-v9z3", where,
                "case_number,start_date,crimename3,latitude,longitude"),
        "start_date", "latitude", "longitude", lambda r: weapon_in(r.get("crimename3")), "case_number")


def new_orleans(since):
    where = (f"timecreate>='{since}' AND (typetext like '%SHOOTING%' OR typetext like '%ROBBERY%' OR typetext like "
             "'%HOMICIDE%' OR typetext like 'AGGRAVATED ASSAULT%' OR typetext like 'AGGRAVATED BATTERY%' OR typetext "
             "like '%CUTTING%' OR typetext='DISCHARGING FIREARM') AND typetext not like '%DOMESTIC%' AND "
             "dispositiontext not like '%UNFOUNDED%'")
    # A dataset per year. The new year's may not be there yet in early January, so a missing one is fine.
    found = get_json("https://data.nola.gov/api/catalog/v1", {
        "domains": "data.nola.gov", "search_context": "data.nola.gov", "q": "calls for service", "only": "datasets",
        "limit": 100})["results"]
    ids = {r["resource"]["name"]: r["resource"]["id"] for r in found}
    for year in range(since.year, date.today().year + 1):
        dataset = ids.get(f"Calls for Service {year}")
        if dataset is None:
            continue
        for row in socrata("data.nola.gov", dataset, where, "nopd_item,timecreate,typetext,location"):
            lon, lat = (row.get("location") or {}).get("coordinates", (None, None))
            yield from rows_to_incidents([{**row, "lat": lat, "lon": lon}], "timecreate", "lat", "lon",
                                         lambda r: weapon_in(r["typetext"]), "nopd_item")


def baton_rouge(since):
    where = (f"report_date>='{since}' AND offense_description in('AGGRAVATED ASSAULT','ROBBERY',"
             "'WEAPON LAW VIOLATIONS','MURDER & NONNEGLIGENT MANSLAUGHTER') AND statute_description not like "
             "'%DOMESTIC%'")
    return rows_to_incidents(
        socrata("data.brla.gov", "pbin-pcm7", where,
                "incident_number,report_date,statute_description,latitude,longitude"),
        "report_date", "latitude", "longitude",
        lambda r: weapon_in(r.get("statute_description")), "incident_number")


def washington(since):
    base = "https://maps2.dcgis.dc.gov/dcgis/rest/services/FEEDS/MPD/MapServer"
    years = {str(y) for y in range(since.year, date.today().year + 1)}
    for layer in get_json(base, {"f": "json"})["layers"]:
        if layer["name"].rsplit(" ", 1)[-1] in years and layer["name"].startswith("Crime Incidents"):
            where = ("OFFENSE IN ('HOMICIDE','ROBBERY','ASSAULT W/DANGEROUS WEAPON') AND "
                     f"REPORT_DAT>=DATE '{since}'")
            yield from rows_to_incidents(
                arcgis(f"{base}/{layer['id']}", where, "CCN,REPORT_DAT,METHOD"), "REPORT_DAT", "_lat", "_lon",
                lambda r: weapon_in(r["METHOD"]), "CCN")


def denver(since):
    layer = ("https://services1.arcgis.com/zdB7qR0BtYrg0Xpl/arcgis/rest/services/ODC_CRIME_OFFENSES_P/"
             "FeatureServer/324")
    where = (f"FIRST_OCCURRENCE_DATE>=DATE '{since}' AND (OFFENSE_CATEGORY_ID IN ('murder','robbery',"
             "'aggravated-assault') OR OFFENSE_TYPE_ID LIKE 'weapon%') AND OFFENSE_TYPE_ID NOT LIKE '%-dv%'")
    return rows_to_incidents(
        arcgis(layer, where, "INCIDENT_ID,FIRST_OCCURRENCE_DATE,OFFENSE_TYPE_ID"),
        "FIRST_OCCURRENCE_DATE", "_lat", "_lon", case="INCIDENT_ID")


def baltimore(since):
    layer = ("https://services1.arcgis.com/UWYHeuuJISiGmgXx/arcgis/rest/services/NIBRS_GroupA_Crime_Data/"
             "FeatureServer/0")
    where = (f"CrimeDateTime>=DATE '{since}' AND (Description LIKE 'AGG. ASSAULT%' OR Description LIKE 'ROBBERY%' "
             "OR Description LIKE 'HOMICIDE%' OR Description LIKE '%SHOOTING%' OR Description LIKE 'WEAPON%')")
    return rows_to_incidents(
        arcgis(layer, where, "CCNumber,CrimeDateTime,Weapon,Latitude,Longitude", "RowID"),
        "CrimeDateTime", "Latitude", "Longitude", lambda r: weapon_in((r["Weapon"] or "").replace("_", " ")),
        "CCNumber")


def detroit(since):
    layer = ("https://services2.arcgis.com/qvkbeam7Wirps6zC/arcgis/rest/services/RMS_Crime_Incidents/"
             "FeatureServer/0")
    where = (f"incident_occurred_at>=DATE '{since}' AND offense_category IN ('AGGRAVATED ASSAULT','ROBBERY',"
             "'HOMICIDE','WEAPONS OFFENSES')")
    return rows_to_incidents(
        arcgis(layer, where, "report_number,incident_occurred_at,charge_description", "ESRI_OID"),
        "incident_occurred_at", "_lat", "_lon", lambda r: weapon_in(r["charge_description"]), "report_number")


def philadelphia(since):
    query = ("SELECT dc_key, dispatch_date_time::date::text AS day, text_general_code, point_y, point_x FROM "
             f"incidents_part1_part2 WHERE dispatch_date_time>='{since}' AND point_x IS NOT NULL AND "
             "(text_general_code LIKE 'Homicide%' OR text_general_code LIKE 'Robbery%' OR text_general_code LIKE "
             "'Aggravated Assault%' OR text_general_code='Weapon Violations')")
    return rows_to_incidents(
        get_json("https://phl.carto.com/api/v2/sql", {"q": query})["rows"], "day", "point_y", "point_x",
        lambda r: weapon_in(r["text_general_code"]), "dc_key")


def boston(since):
    # The CSV's file host refuses downloads; the portal's own query API has the same rows.
    package = get_json("https://data.boston.gov/api/3/action/package_show",
                       {"id": "crime-incident-reports-august-2015-to-date-source-new-system"})
    table = next(r["id"] for r in package["result"]["resources"] if "Present" in (r["name"] or ""))
    kinds = " OR ".join(f""" "OFFENSE_DESCRIPTION" LIKE '%{k}%'""" for k in (
        "ASSAULT - AGGRAVATED", "ROBBERY", "MURDER", "MANSLAUGHTER", "FIREARM", "WEAPON", "BALLISTICS"))
    rows, page = [], 30000
    while len(rows) % page == 0:
        query = (f"""SELECT "INCIDENT_NUMBER","OCCURRED_ON_DATE","OFFENSE_DESCRIPTION","SHOOTING","Lat","Long" """
                 f"""FROM "{table}" WHERE "OCCURRED_ON_DATE" >= '{since}' AND ({kinds}) """
                 f"""ORDER BY "_id" LIMIT {page} OFFSET {len(rows)}""")
        found = get_json("https://data.boston.gov/api/3/action/datastore_search_sql", {"sql": query})
        found = found["result"]["records"]
        rows += found
        if not found:
            break
    return rows_to_incidents(
        rows, "OCCURRED_ON_DATE", "Lat", "Long",
        lambda r: GUN if r["SHOOTING"] in ("1", "Y") else weapon_in(r["OFFENSE_DESCRIPTION"]), "INCIDENT_NUMBER")


def toronto(since):
    base = "https://services.arcgis.com/S9th0jAJ7bqgIRjw/arcgis/rest/services/"
    when = f"OCC_DATE>=DATE '{since}'"
    serious = ("OFFENCE IN ('Assault With Weapon','Aggravated Assault','Assault Bodily Harm','Pointing A Firearm',"
               "'Discharge Firearm With Intent','Discharge Firearm - Recklessly','Use Firearm / Immit Commit Off')")
    for service, where in (("Assault_Open_Data", f"{when} AND {serious}"), ("Robbery_Open_Data", when),
                           ("Homicides_Open_Data_ASR_RC_TBL_002", when)):
        yield from rows_to_incidents(
            arcgis(f"{base}{service}/FeatureServer/0", where, "*"), "OCC_DATE", "_lat", "_lon",
            lambda r: weapon_in(r.get("OFFENCE") or r.get("HOMICIDE_TYPE")), "EVENT_UNIQUE_ID")
    yield from rows_to_incidents(
        arcgis(f"{base}Shooting_and_Firearm_Discharges_Open_Data/FeatureServer/0", when, "OCC_DATE"),
        "OCC_DATE", "_lat", "_lon", lambda r: GUN, pin_only=True)


def montreal(since):
    url = ("https://donnees.montreal.ca/dataset/5829b5b0-ea6f-476f-be94-bc2b8797769a/resource/"
           "c6f482bf-bf0f-4960-8b2f-9982c211addd/download/actes-criminels.csv")
    kept = ("Vols qualifiés", "Infractions entrainant la mort")
    rows = csv.DictReader(io.StringIO(get(url).decode("utf-8-sig")))
    return rows_to_incidents((r for r in rows if r["CATEGORIE"] in kept and r["DATE"] >= str(since)),
                             "DATE", "LATITUDE", "LONGITUDE")


def british(south, west, north, east):
    """Robberies and weapon possession from data.police.uk, a month at a time."""
    def fetch(since):
        shape = f"{south},{west}:{north},{west}:{north},{east}:{south},{east}"
        months = [m["date"] for m in get_json("https://data.police.uk/api/crimes-street-dates")]
        for month in sorted(months)[-12:]:
            for kind in ("robbery", "possession-of-weapons"):
                rows = get_json(f"https://data.police.uk/api/crimes-street/{kind}", {"poly": shape, "date": month})
                for row in rows:
                    place = row["location"]
                    yield Incident(date.fromisoformat(month + "-01"), float(place["latitude"]),
                                   float(place["longitude"]), case=str(row["id"]))
    return fetch


def _us(name, box, fetch, source, url, note=""):
    return City(name, "USA", box, fetch, source, url, note)


def _uk(name, *box):
    return City(name, "UK", box, british(*box), "data.police.uk", "https://data.police.uk/",
                "Robberies and weapon possession only; places are moved to a nearby street point.")


CITIES = [
    City("Toronto", "Canada", (43.55, -79.65, 43.87, -79.10), toronto, "Toronto Police Service Public Safety Data Portal",
         "https://data.torontopolice.on.ca/", "Places are moved to the nearest intersection."),
    City("Montréal", "Canada", (45.38, -74.00, 45.72, -73.45), montreal, "Ville de Montréal, Actes criminels",
         "https://donnees.montreal.ca/dataset/actes-criminels",
         "Montréal publishes places only for robberies and killings, not for assaults."),
    _us("Chicago", (41.62, -87.95, 42.05, -87.50), chicago, "Chicago Police Department, Chicago Data Portal",
        "https://data.cityofchicago.org/d/ijzp-q8t2"),
    _us("New York", (40.48, -74.27, 40.93, -73.68), new_york, "NYPD, NYC Open Data",
        "https://data.cityofnewyork.us/d/5uac-w243"),
    _us("San Francisco", (37.70, -122.53, 37.84, -122.35), san_francisco, "SFPD, DataSF",
        "https://data.sfgov.org/d/wg3w-h783"),
    _us("Seattle", (47.48, -122.46, 47.75, -122.22), seattle, "Seattle Police Department",
        "https://data.seattle.gov/d/tazs-3rd5"),
    _us("Dallas", (32.60, -97.02, 33.03, -96.45), dallas, "Dallas Police Department, Dallas OpenData",
        "https://www.dallasopendata.com/d/qv6i-rri7"),
    _us("Buffalo", (42.82, -78.93, 42.97, -78.79), buffalo, "Buffalo Police Department",
        "https://data.buffalony.gov/d/d6g9-xbgu", "Buffalo doesn't separate simple assaults, so they are included."),
    _us("Montgomery County, MD", (38.93, -77.53, 39.36, -76.88), montgomery, "Montgomery County, MD",
        "https://data.montgomerycountymd.gov/d/icn6-v9z3"),
    _us("New Orleans", (29.86, -90.15, 30.20, -89.62), new_orleans, "NOPD Calls for Service",
        "https://data.nola.gov/d/es9j-6y5d", "Calls to the police, not confirmed crimes."),
    _us("Baton Rouge", (30.33, -91.25, 30.57, -90.98), baton_rouge, "Baton Rouge Police Department",
        "https://data.brla.gov/d/pbin-pcm7"),
    _us("Washington, DC", (38.79, -77.12, 39.00, -76.90), washington, "Metropolitan Police Department, Open Data DC",
        "https://opendata.dc.gov/"),
    _us("Denver", (39.61, -105.11, 39.91, -104.60), denver, "Denver Police Department, Denver Open Data",
        "https://opendata-geospatialdenver.hub.arcgis.com/"),
    _us("Baltimore", (39.19, -76.72, 39.38, -76.52), baltimore, "Baltimore Police Department, Open Baltimore",
        "https://data.baltimorecity.gov/"),
    _us("Detroit", (42.25, -83.29, 42.46, -82.90), detroit, "Detroit Police Department, Detroit Open Data",
        "https://data.detroitmi.gov/"),
    _us("Philadelphia", (39.86, -75.29, 40.14, -74.95), philadelphia, "Philadelphia Police Department, OpenDataPhilly",
        "https://opendataphilly.org/datasets/crime-incidents/"),
    _us("Boston", (42.22, -71.20, 42.40, -70.98), boston, "Boston Police Department, Analyze Boston",
        "https://data.boston.gov/dataset/crime-incident-reports-august-2015-to-date-source-new-system"),
    _uk("London", 51.38, -0.35, 51.65, 0.12),
    _uk("Birmingham", 52.40, -2.02, 52.56, -1.74),
    _uk("Liverpool", 53.33, -3.02, 53.48, -2.82),
    _uk("Leeds", 53.75, -1.65, 53.85, -1.45),
    _uk("Bristol", 51.41, -2.68, 51.51, -2.50),
]


# Vancouver is different: the police give no place at all for violent offences, only the neighbourhood.
VANCOUVER = City(
    "Vancouver", "Canada", (49.19, -123.27, 49.32, -123.02), None, "Vancouver Police Department, GeoDASH Open Data",
    "https://geodash.vpd.ca/opendata/",
    "Vancouver police publish violent offences by neighbourhood only, so whole neighbourhoods are coloured, and all "
    "offences against a person are counted, including domestic ones.")
# VPD's name for the area -> the City of Vancouver's name for its boundary.
VPD_AREAS = {"Central Business District": "Downtown"}


def vancouver_neighbourhoods(since):
    """(boundaries as GeoJSON by VPD name, offences against a person by VPD name, first day, last day)."""
    records = get_json("https://opendata.vancouver.ca/api/explore/v2.1/catalog/datasets/local-area-boundary/records",
                       {"limit": 100})["results"]
    shapes = {r["name"]: r["geom"]["geometry"] for r in records}
    names = {v: k for k, v in VPD_AREAS.items()}
    counts, days = Counter(), []
    boundaries = {names.get(n, n): shape for n, shape in shapes.items()}
    for area in boundaries:
        for year in range(since.year, date.today().year + 1):
            slug = f"{area}_{year}".replace(" ", "%20")
            with zipfile.ZipFile(io.BytesIO(get(
                    f"https://geodash.vpd.ca/opendata/crimedata_download/{slug}/crimedata_csv_{slug}.zip"))) as pack:
                name = next(n for n in pack.namelist() if n.endswith(".csv"))
                for row in csv.DictReader(io.StringIO(pack.read(name).decode("utf-8-sig"))):
                    if row["TYPE"] not in ("Offence Against a Person", "Homicide"):
                        continue
                    day = date(int(row["YEAR"]), int(row["MONTH"]), int(row["DAY"]))
                    if day >= since:
                        counts[area] += 1
                        days.append(day)
    return boundaries, counts, min(days), max(days)


def a_year_ago():
    return date.today() - timedelta(days=365)
