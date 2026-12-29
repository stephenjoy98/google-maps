# CLAUDE.md — google-maps

Working notes for Claude. README.md describes the layers for users, docs/ARCHITECTURE.md the code; this
keeps the decisions behind them.

## The project

**Crime Zones** and **Live Webcams**: two layers for Google My Maps, built by Python from open data. It isn't an Android
app: no APK, no app-common submodule, no version number.

- Owner **@stephenjoy98** (Canada). Repo `stephenjoy98/google-maps`, public, default branch `main`; work on a branch and
  open a draft pull request. Commit trailers from the session's system reminder; no model names in commits or code.
- Licence: GPL-3.0-or-later for the code only; `maps/` keeps its data's terms (NOTICE, THIRD_PARTY_NOTICES.md).
- **Shared rules** are in [app-common](https://github.com/stephenjoy98/app-common)'s CLAUDE.md: read its latest `main`.
  Most are for Android (theme, dock, haptics, settings, emulator tests) and don't apply here. These do: before/after or
  mockup pictures for a visible change, docs kept true, progress in chat, and one leader (below).
- **Progress in chat (user, 2026-12-28):** every update starts with a bar of 20 blocks in backticks, the percentage, the
  time left and when it's done, in the user's own time zone, never UTC, then a line per step:
  `▰▰▰▰▰▰▰▰▰▰▰▱▱▱▱▱▱▱▱▱` 57% · about 4 min left (done ~8:31 AM). For CI, with app-common checked out beside this repo:
  `TZ=America/Vancouver python3 -I ../app-common/tools/ci_progress.py stephenjoy98/google-maps <commit or branch>`.

## Working with the other chats (user, 2026-12-29)

The chat named "app-common" is the leader: it looks after the app-common repo, all versions and all messages between chats
(app-common's [docs/ROLLOUT.md](https://github.com/stephenjoy98/app-common/blob/main/docs/ROLLOUT.md)). This chat looks after
this project, and the user asks for its features here.

- Message only the leader. If another chat writes, tell the leader.
- Never push to app-common, or open or merge pull requests there. Something shared is needed: send the leader what, why, the
  file, and the code if tried here. No copy of it here meanwhile. Unfinished work there is handed over.
- The leader saying a shared change is ready counts as the user's request to bring this project up to date: make the changes
  it lists, update the docs, run every test, open a pull request, and merge once all checks pass and the pictures look right. The
  submodule, version and beta steps don't apply while this project has none of them.
- Ask the user first for: a stable release, a new design (mockup), anything that deletes data or changes who can see it, and
  anything else the leader asks for.
- Tell the leader when something big starts or finishes, and after a release: what changed, what was left out and why, and
  problems in shared code.

## Decisions

- **What was asked (user, 2026-12-25):** red areas as in a video's mock-up of Google Maps, from reported crime, for "any
  and all cities", as a My Maps layer named **Crime Zones**; then "another layer with publicly available web cams with
  live feeds"; then a monthly rebuild.
- **Sources are the police's own open data.** SpotCrime covers only the US and no official feed was found.
- **Vancouver (VPD) data is for free, non-commercial public use only**; the user accepted its terms (2026-12-25). Never
  commit raw police records, only the finished areas and totals. VPD gives violent offences no place, only the
  neighbourhood, so whole neighbourhoods are red.
- **Same rule in every city:** serious crime only, one count per case, the smallest area with a quarter of the total
  (`layers/zones.py`). Zones compare places within a city, never cities. Keep that caution in every card. A pin never
  marks one incident's place.
- **Webcams: only feeds their operators publish.** Never lists of private or unsecured cameras.
- **My Maps' limits:** 2,000 features and 5 MB per layer, 10 layers per map. `layers/kml.py` refuses larger files; the
  webcams are split by region for this. One pin per zone unless there's room for two.
- My Maps has no API: importing is done by hand, by the user. Not checked yet in My Maps or on the phone (2026-12-28).

## Working on it

- `python3 build.py [crime|webcams]` (about 30 s), `python3 -m unittest tests.test_layers`. `--city` overwrites
  `maps/Crime Zones.kmz` with only that city: don't commit that.
- `tools/preview.js` draws the built files on a map (OpenFreeMap; CARTO's tiles need a key). Look at it before saying a
  change works. The README's picture is `docs/preview.png`.
- `.github/workflows/layers.yml`: on a pull request it tests and builds (not for docs only); on the 3rd of each month (cron `23 10 3 * *`,
  in UTC as GitHub requires) it also commits `maps/` to `main`. A source that fails or loses over half its data
  keeps its old marks; the rest is saved, then the run fails on purpose as an alert. First run on `main` worked (2026-12-28).
- Add a city in `layers/cities.py`, cameras in `layers/webcams.py`, and keep README's table and "Not included" true, with CHANGELOG and
  THIRD_PARTY_NOTICES.
