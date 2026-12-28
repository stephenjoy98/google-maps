# Changelog

Changes to the layers and how they're made, newest first. The monthly rebuilds only bring newer data and aren't listed.

## 2026-12-28

### Added

- Licence (GPL-3.0-or-later for the code), notices with every source's terms, and docs for contributors.

### Fixed

- New Orleans finds each year's data by itself, so its zones don't go stale after New Year.
- Detroit, Baltimore and the others on the same kind of server keep working when a city renames its table's id column.

### Changed

- A city or camera source with a problem keeps its previous data instead of holding up everything else.
- Checks skip pull requests that only change docs, and a newer push cancels the older check.

## 2026-12-25

### Added

- **Crime Zones**: 23 cities in Canada, the US and the UK.
- **Live Webcams**: 12 public camera sources, in five files.
- A rebuild on the 3rd of every month.
