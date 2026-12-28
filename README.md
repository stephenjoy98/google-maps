# Crime Zones and Live Webcams for Google My Maps

Two layers for [Google My Maps](https://mymaps.google.com), built from open data:

- **Crime Zones**: red areas where a city's reported serious crime concentrates, with gun, knife and warning pins.
- **Live Webcams**: public cameras that cities and road authorities publish.

![Crime Zones in Vancouver and Baltimore, and both layers in Vancouver](docs/preview.png)

## Put them on your map

1. Download the files you want from [`maps/`](maps).
2. On a computer, open [My Maps](https://mymaps.google.com) and make or open a map.
3. **Add layer**, then **Import** under the new layer, and pick a file. Repeat for each file.
4. On your phone, the map is in Google Maps under **You** (or **Saved**), **Maps**.

A layer holds at most 2,000 things, so the webcams come as five files: Canada, UK, US Central, US East and US West.
My Maps doesn't update an imported layer by itself: to renew it, build again and use **Reimport and merge**, or delete
the layer and import the new file.

## Cities

| | Crime Zones | Live Webcams |
|---|---|---|
| Canada | Vancouver, Toronto, Montréal | Vancouver, Toronto, Calgary, highways in BC |
| USA | Baltimore, Baton Rouge, Boston, Buffalo, Chicago, Dallas, Denver, Detroit, Montgomery County (MD), New Orleans, New York, Philadelphia, San Francisco, Seattle, Washington DC | Seattle, San Francisco Bay Area, Los Angeles, Chicago, Austin, New York, Maryland |
| UK | London, Birmingham, Liverpool, Leeds, Bristol | London |

Every zone and camera names and links its source in its card.

## How a zone is made

- **Counted:** killings, robberies, aggravated assaults, shootings and weapons offences of the last 12 months, once per
  case. **Not counted** where the data allows it: simple assaults, sexual offences, thefts and domestic incidents.
- Each incident is spread over about 250 m, since police round places to a block. The red areas are the smallest part
  of the city that holds a quarter of the total. Areas with fewer than 10 incidents are dropped.
- A gun or knife pin needs at least 3 incidents with that weapon in the zone. Cities that don't publish weapons get
  warning pins. No pin marks the place of a single incident.

### Read it with care

- **Compare within a city, not between cities.** Every city gets red areas, however safe it is.
- **Busy places look worse.** Downtowns have more reports because more people are there; it isn't adjusted for that.
- It shows *reported* crime, and it isn't a prediction or advice on where it is safe.
- **Vancouver is coarser.** Its police give no place for violent offences, only the neighbourhood, so whole
  neighbourhoods are red: the densest ones that together have half the offences. All offences against a person count.
- Montréal has places for robberies and killings only, the UK layer has robberies and weapon possession only, New
  Orleans has calls to the police, and Buffalo includes simple assaults.

### Not included

- **SpotCrime** covers only the US and has no open API. The police data here is what such sites are made from.
- **Los Angeles** stopped its open incident data in 2024, and the newer dataset refuses requests. **Austin** and
  **Oakland** publish no coordinates, **Halifax** only the last few weeks, **Calgary**'s dataset refuses requests.

## Build

```sh
pip install -r requirements.txt
python3 build.py                        # both, about half a minute
python3 build.py crime --city Toronto   # one city, to try something out (overwrites Crime Zones.kmz)
python3 -m unittest tests.test_layers
```

It names any source that had a problem, and exits with an error if there was nothing earlier to keep for it.
`tools/preview.js` draws the finished files on a map.

The **Layers** workflow does this on the 3rd of every month and commits the new files to `main`; it can also be run by
hand from the Actions tab. A source that can't be read, or has suddenly lost over half its data, keeps its previous zones
or cameras; the rest is updated, and the run is marked as failed so it gets noticed. My Maps still needs the new
files imported by hand.

To add a city, see `layers/cities.py`; for cameras, `layers/webcams.py` (official feeds only).

## Data terms

The Vancouver Police Department's data is for **free, non-commercial public use only**, and VPD asks people not to rely
on it to judge how safe a specific place is. The other sources have their own open licences, linked from each card. No
police records are stored in this repo, only the finished areas and their totals. Every source's terms are in
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## More

[Changelog](CHANGELOG.md) · [How it works](docs/ARCHITECTURE.md) · [Contributing](CONTRIBUTING.md)

The code is [GPL-3.0-or-later](LICENSE). The files in `maps/` keep the terms of the data they're made from ([NOTICE](NOTICE)).
