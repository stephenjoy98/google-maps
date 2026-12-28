# Architecture

```
build.py            runs everything, writes maps/, reports sources that failed
layers/net.py       downloads with retries; Socrata and ArcGIS paging
layers/cities.py    one function per city's crime data, the CITIES list, Vancouver's neighbourhoods
layers/zones.py     incidents -> red areas and pins
layers/webcams.py   one function per camera source, the SOURCES list
layers/icons.py     draws the pins
layers/kml.py       writes KMZ files within My Maps' limits
tests/              unit tests, no network
tools/preview.js    draws finished files on a map
maps/               the finished layers
```

## Crime Zones, in order

1. `cities.py` fetches the last 365 days for each city as `Incident`s, eight cities at a time. A failing city doesn't
   stop the others.
2. `zones.clean` drops places outside the city's box (many portals write 0,0) and keeps one row per case.
3. `zones.find_zones` counts incidents in 75 m squares, blurs them by 250 m, and takes the densest squares until they
   hold a quarter of the total. Their outline is the red area. Areas under 0.04 km² or 10 incidents are dropped.
4. Each zone gets a gun or knife pin at the middle of those incidents when there are at least 3, else a warning pin.
   Two pins must be 900 m apart, or only the commonest weapon's is kept.
5. `kml.write` checks the limits (2,000 features, 5 MB) and zips the KML with its icons. File times are fixed, so the
   same data gives the same file.

`pin_only` incidents (New York's and Toronto's shootings) are in another dataset too: they say where guns are used, but
aren't counted again. Vancouver has no places for violent offences, so `neighbourhood_zones` colours whole
neighbourhoods, densest per km² first, until they hold half.

## Live Webcams

Each source yields `Camera`s; `one_per_place` keeps one per spot. `Source.layer` says which file it goes in. If a file
nears 2,000 cameras, move a source to another layer name.

## Adding a source

- **City:** a function in `cities.py` taking the first day and yielding `Incident`s, and a `City` in `CITIES`. Try it with
  `python3 build.py crime --city NAME`, then rebuild everything: that command overwrites the file for all cities.
- **Cameras:** a function in `webcams.py` and a `Source` in `SOURCES`.
- Then README, CHANGELOG and THIRD_PARTY_NOTICES.

## Automation

`.github/workflows/layers.yml` tests and builds on pull requests, except those that only change docs; a newer push
cancels the older run. On the 3rd of each month, or by hand, it also commits `maps/` to `main`.

`build.py` compares each source with the file from last time. One that fails, or has under half as much (Detroit once
stopped halfway through uploading its table), keeps its old marks. The dates in its cards show how old they are. The
monthly run saves the rest and then fails on purpose, so GitHub sends an email. A source with nothing to keep stops the
build before anything is saved.
