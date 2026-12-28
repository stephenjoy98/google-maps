# Third-party notices

## Crime data

Used by `layers/cities.py`. Only the finished areas and totals are in this repo, not the records.

| Source | For | Terms |
|---|---|---|
| Vancouver Police Department, [GeoDASH](https://geodash.vpd.ca/opendata/) | Vancouver | **Free, non-commercial public use only.** Not to be sold, licensed, repackaged or used in anything paid. Not to be relied on to judge how safe a specific place is. |
| City of Vancouver, [local area boundaries](https://opendata.vancouver.ca/explore/dataset/local-area-boundary/) | Vancouver | Contains information licensed under the [Open Government Licence – Vancouver](https://opendata.vancouver.ca/pages/licence/) |
| Ville de Montréal, [Actes criminels](https://donnees.montreal.ca/dataset/actes-criminels) | Montréal | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); changed into areas |
| [data.police.uk](https://data.police.uk/) | UK cities | Contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/) |
| [DataSF](https://data.sfgov.org/d/wg3w-h783), [Analyze Boston](https://data.boston.gov/dataset/crime-incident-reports-august-2015-to-date-source-new-system) | San Francisco, Boston | Open Data Commons Public Domain Dedication and License |
| [Dallas OpenData](https://www.dallasopendata.com/d/qv6i-rri7) | Dallas | Open Data Commons Attribution License |
| [Seattle](https://data.seattle.gov/d/tazs-3rd5), [Buffalo](https://data.buffalony.gov/d/d6g9-xbgu), [Montgomery County](https://data.montgomerycountymd.gov/d/icn6-v9z3), [Baton Rouge](https://data.brla.gov/d/pbin-pcm7) | the same | Public domain |
| [Toronto Police Service](https://data.torontopolice.on.ca/), [Chicago](https://data.cityofchicago.org/d/ijzp-q8t2), [New York](https://data.cityofnewyork.us/d/5uac-w243), [New Orleans](https://data.nola.gov/d/es9j-6y5d), [Washington DC](https://opendata.dc.gov/), [Denver](https://opendata-geospatialdenver.hub.arcgis.com/), [Baltimore](https://data.baltimorecity.gov/), [Detroit](https://data.detroitmi.gov/), [Philadelphia](https://opendataphilly.org/datasets/crime-incidents/) | the same | Each portal's own terms of use |

## Cameras

Used by `layers/webcams.py`. The layers link to the operators' own pictures and video; none are stored here.

| Source | Terms |
|---|---|
| City of Vancouver | Contains information licensed under the Open Government Licence – Vancouver |
| City of Toronto | Contains information licensed under the Open Government Licence – Toronto |
| Austin Transportation | Public domain |
| Transport for London | Powered by TfL Open Data |
| DriveBC, City of Calgary, Seattle Department of Transportation, Caltrans, New York City DOT, Travel Midwest, Maryland CHART | Each operator's own terms of use |

## Software

Installed with pip or npm, not included here.

| Component | Licence | Use |
|---|---|---|
| contourpy, NumPy, SciPy, Shapely | BSD 3-Clause | Finding the zones |
| Pillow | MIT-CMU | Drawing the pins |
| MapLibre GL JS | BSD 3-Clause | `tools/preview.js` only |
| Playwright | Apache 2.0 | `tools/preview.js` only |

The map in `docs/preview.png`: OpenFreeMap, © OpenMapTiles, data from © OpenStreetMap contributors.
