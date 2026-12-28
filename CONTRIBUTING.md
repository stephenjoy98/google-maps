# Contributing

- **Open, official data only.** Crime data from the police or the city, cameras that their operators publish. Never
  private or unsecured cameras, and never raw police records in this repo.
- **The same rule for every city.** Don't tune a zone by hand. If a source counts something differently, say so in the
  city's `note`, which appears in its cards, and in the README.
- **Keep the caution.** Zones show where a city's reports concentrate, not where it is safe.
- **Show it.** For a visible change, put a before and after picture from `tools/preview.js` in the pull request.
- **Keep the docs true:** README's table, CHANGELOG, THIRD_PARTY_NOTICES for a new source, docs/ARCHITECTURE.md.
- **Comments say why**, above all where a portal behaves oddly.

Before a pull request: `python3 -m unittest tests.test_layers` and `python3 build.py`.

Contributions are under GPL-3.0-or-later, like the rest of the code.
