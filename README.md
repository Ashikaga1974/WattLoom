<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="res/banner-dark.en.svg">
    <img src="res/banner-light.en.svg" alt="WattLoom Cycling – Your whole Strava history, on your own computer." width="100%">
  </picture>
</p>

<p align="center">Import your Strava ZIP export and explore every ride. No API key, no cloud, no subscription.</p>

<p align="center"><b><a href="#getting-started">Get started</a></b> · <a href="documentation/manual/WattLoom-User-Manual.pdf">User manual</a> · <a href="#how-it-compares">Comparison</a> · <a href="#documentation">Documentation</a> · <a href="README.de.md">Deutsch</a></p>

<p align="center">
  <a href="https://github.com/Ashikaga1974/WattLoom/releases/latest"><img src="https://img.shields.io/github/v/release/Ashikaga1974/WattLoom?label=release&color=a35b41" alt="Release"></a>
  <img src="https://img.shields.io/badge/runs%20on-Windows%20%C2%B7%20Linux%20%C2%B7%20macOS-555" alt="Windows, Linux, macOS">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-AGPL--3.0-555" alt="AGPL-3.0"></a>
</p>

![Demo](res/demo.en.gif)

## Questions it answers

### Am I fresh enough to go hard today?

<img src="documentation/screenshots/en/question-form.png" alt="Form curve with fitness, fatigue and form" width="52%" align="right">

The form curve compares your fitness with your fatigue and says in one sentence where you stand. It works
from heart rate, so you don't need a power meter.

<br clear="all">

### When is my chain due?

<img src="documentation/screenshots/en/question-wear.png" alt="Wear bars for tires, brake pads and chain" width="52%" align="left">

Every part has its own wear bar and an estimated replacement date. WattLoom also tracks spare parts and
what each bike costs per 100 km.

<br clear="all">

### Am I getting faster on my home climb?

<img src="documentation/screenshots/en/question-segment.png" alt="Custom segment on the map with ranked efforts" width="52%" align="right">

Mark any stretch on the map. WattLoom finds every ride that covers it and ranks your efforts.

<br clear="all">

<details>
<summary><b>All features</b></summary>

| Area | What it does |
|------|---------------|
| **Dashboard** | Latest ride, training form (TSB/CTL/ATL), training goals, wear warnings, new personal records, KPIs, distance and volume charts |
| **Activities** | Rides and workouts with filters; detail view with map, elevation/speed/HR profiles, weather, photos, estimated power |
| **Training load** | Form curve (CTL/ATL/TSB, hrTSS), HR zones, 80/20 training distribution, fitness fingerprint score |
| **Performance** | Best efforts per distance (5–70 km), pace trend, aerobic efficiency, HR curve, cadence |
| **Routes** | Heatmap of all tracks, find similar rides by real track overlap, custom segments with all your efforts compared |
| **Weather** | Speed vs. temperature and wind, weather timeline over all years (free via Open-Meteo) |
| **Bikes** | Wear tracking per component, maintenance queue, parts inventory, maintenance cost per 100 km, bike comparison |
| **Overviews** | "What changed?" comparison of the last 30/90/365 days, year progress and forecast, year comparison, calendar, weekday vs. weekend, calories, "Wrapped" year in review |
| **Import** | Strava ZIP export plus single FIT/TCX/GPX files (e.g. straight from your watch) |
| **Other** | Optional beta-blocker HR correction, UI in German/English, light/dark mode |

</details>

<details>
<summary><b>More screenshots</b></summary>

<table>
  <tr>
    <td width="50%"><a href="documentation/screenshots/en/dashboard.png"><img src="documentation/screenshots/en/dashboard.png" alt="Dashboard"></a><br><sub>Dashboard</sub></td>
    <td width="50%"><a href="documentation/screenshots/en/activitieslist.png"><img src="documentation/screenshots/en/activitieslist.png" alt="Activity list"></a><br><sub>Activity list</sub></td>
  </tr>
  <tr>
    <td width="50%"><a href="documentation/screenshots/en/activitiesdetails.png"><img src="documentation/screenshots/en/activitiesdetails.png" alt="Activity detail with speed-colored map"></a><br><sub>Activity detail with speed-colored map</sub></td>
    <td width="50%"><a href="documentation/screenshots/en/form.png"><img src="documentation/screenshots/en/form.png" alt="Form & fitness (PMC)"></a><br><sub>Form & fitness (PMC)</sub></td>
  </tr>
  <tr>
    <td width="50%"><a href="documentation/screenshots/en/segments.png"><img src="documentation/screenshots/en/segments.png" alt="Custom segment with all efforts"></a><br><sub>Custom segment with all efforts</sub></td>
    <td width="50%"><a href="documentation/screenshots/en/weather.png"><img src="documentation/screenshots/en/weather.png" alt="Weather & performance"></a><br><sub>Weather & performance</sub></td>
  </tr>
  <tr>
    <td width="50%"><a href="documentation/screenshots/en/bikes.png"><img src="documentation/screenshots/en/bikes.png" alt="Bikes & component wear"></a><br><sub>Bikes & component wear</sub></td>
  </tr>
</table>

</details>

How each value is calculated, and which values are estimates, is documented in
[CALCULATIONS.md](documentation/CALCULATIONS.md).

## Getting started

### Windows

Download `WattLoom-windows.zip` from the [latest release](https://github.com/Ashikaga1974/WattLoom/releases/latest), extract it anywhere and
start `WattLoom.exe`. The browser opens automatically on **http://localhost:8000**.

<details>
<summary><b>Folders and automatic import</b></summary>

- Your data lives in `%APPDATA%\WattLoom\data`, not in the program folder, so it survives updates.
- Put your Strava export ZIP in the `download\` folder next to `WattLoom.exe`.
- FIT/TCX/GPX files placed in the `sync\` folder next to `WattLoom.exe` (e.g. by your watch's
  companion app) are imported automatically while WattLoom is running. The Import page shows the result.

</details>

<details>
<summary><b>Updating from v1.1.1 or older</b></summary>

These versions stored `data\` next to the `.exe`. Before starting the new version for the first time,
either extract it over the old folder or copy the old `data\` folder next to the new `WattLoom.exe`.
On first start it is moved to `%APPDATA%\WattLoom\data` once (the old folder is kept as
`data.migrated-<date>`).

</details>

### Linux

Download `WattLoom-linux-x86_64.tar.gz` from the [latest release](https://github.com/Ashikaga1974/WattLoom/releases/latest), then run:

```bash
tar -xzf WattLoom-linux-x86_64.tar.gz
cd WattLoom
./WattLoom
```

The browser opens automatically on **http://localhost:8000**. Press `Ctrl+C` in the terminal to quit.

- Runs on 64-bit Intel/AMD systems with glibc 2.35 or newer, e.g. Arch/CachyOS, Fedora, Ubuntu 22.04+ and Debian 12+.
  No Python or Node.js required.
- Your data lives in `~/.local/share/WattLoom/data`, not in the program folder, so it survives updates.
- Put your Strava export ZIP in the `download/` folder next to the program. FIT/TCX/GPX files placed in
  `sync/` are imported automatically while WattLoom is running. Both folders are created on first start.

### Docker

Requires [Docker Desktop](https://www.docker.com/products/docker-desktop/) (Windows/macOS) or
Docker Engine with the Compose plugin (Linux).

```bash
git clone https://github.com/Ashikaga1974/WattLoom.git
cd WattLoom
docker compose up --build
```

Then open **http://localhost:8000**.

- Your data lives in the local `wattloom-data/` folder and survives container restarts.
- Put your Strava export ZIP in `wattloom-data/download/`.
- By default, WattLoom is reachable from this computer only. To use it from other devices in your LAN,
  start it with `WATTLOOM_BIND=0.0.0.0 docker compose up --build`.

### From source (Linux/macOS)

Python ≥ 3.11 and Node.js ≥ 20, see [DEVELOPMENT.md](documentation/DEVELOPMENT.md).

### Import your rides

1. In Strava, go to Settings → My Account → Download your data and download the ZIP.
2. Put the ZIP in the `download` folder (see above for Windows/Linux/Docker).
3. Start WattLoom, fill in the short setup wizard, then run the import on the **Import** page. Single
   FIT/TCX/GPX files can be imported there as well.

No export at hand? Turn on **Settings → Demo mode** to look around with sample data. Your own data stays
untouched and is back as soon as you switch it off.

## Security note

> [!WARNING]
> WattLoom has no login, because it is built for one person on their own machine. **Never expose it to the
> open internet**: don't forward port 8000 (or 5173) publicly. For remote access, use a VPN such as
> WireGuard or Tailscale. Inside your own trusted LAN, your own devices may use it.

## Network access

WattLoom has no telemetry. It contacts Open-Meteo for the weather of your rides, OpenStreetMap for map
images, unpkg.com for the map markers, and GitHub once a day to see whether a new version is out. As with any web request, GitHub sees your
IP address; none of your ride data is sent. You can turn the update check off under **Settings → Updates**.

## How it compares

| | WattLoom Cycling | Strava | GoldenCheetah | Intervals.icu |
|---|---|---|---|---|
| Local data | ✅ | ❌ | ✅ | ❌ |
| Works without Strava API | ✅ | — | ✅ | ✅ |
| Works without cloud account | ✅ | ❌ | ✅ | ❌ |
| Web UI | ✅ | ✅ | ❌ (desktop app) | ✅ |
| Open source | ✅ | ❌ | ✅ | ❌ |

Feature sets of the other tools change over time, so check their current documentation.

## Documentation

| Document | For |
|----------|-----|
| [User manual (PDF)](documentation/manual/WattLoom-User-Manual.pdf) | Step-by-step guide with screenshots, also included in the Windows and Linux downloads ([German version](documentation/manual/WattLoom-Benutzerhandbuch.pdf)) |
| [Calculations](documentation/CALCULATIONS.md) | How power, training load, scores and records are computed |
| [Development](documentation/DEVELOPMENT.md) | Running from source, tests, builds, releases |
| [Architecture](documentation/ARCHITECTURE.md) | Project structure, database schema, tech stack |
| API reference | Built in: **http://localhost:8000/docs** while the backend runs |
| [Contributing](CONTRIBUTING.md) | Bug reports, feature requests, pull requests |
| [Changelog](CHANGELOG.md) | Release history |

## Support

WattLoom is free and open source, developed and maintained in my spare time. No feature will ever be
paywalled. If it is useful to you, you can [buy me a coffee](https://buymeacoffee.com/buellsunited).

## License

**AGPL-3.0** – genuinely open source. Redistribution and modification are permitted; if you make
a modified version available to others (including as a hosted service), you must also make the
source of your changes available under AGPL-3.0. See [LICENSE](LICENSE). Copyright (c) 2026
Ashikaga1974.
