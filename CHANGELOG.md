# Changelog

## v1.7.1 – 2027-01-02

- Fixed: TCX files without a sport type (e.g. from Mi Fitness) were imported as rides even when they contained no route, for example a cross-training session picked up from the `sync` folder. Without distance or GPS data they are now imported as workouts

## v1.7.0 – 2026-12-31

- Totals now include workouts: number of activities and training time on the dashboard, active days and monthly overview in the calendar, training time in the period comparison and the year in review – each split into rides and workouts. Distance, elevation, speed and averages remain ride-only
- Dashboard: "Recent activities" now also lists workouts
- Workouts can now be deleted, both in the workout list and on the workout detail page (previously only rides)
- Fixed: the workout detail page and the calendar and form tooltips showed the internal sport code (e.g. `strength_training`) instead of the translated name

## v1.6.1 – 2026-12-31

- Automatic import: the Import page now lists the files WattLoom picked up from the `sync` folder and their result. A banner appears when a file could not be imported
- Files in the `sync` folder whose activity already exists are no longer treated as errors; they are moved to `sync/imported` instead of `sync/failed`

## v1.6.0 – 2026-12-27

- Linux download: `WattLoom-linux-x86_64.tar.gz` runs without Python, Node.js or Docker (glibc 2.35 or newer). Data is stored in `~/.local/share/WattLoom/data` and survives updates

## v1.5.0 – 2026-12-27

- Update check: a link next to the version number in the sidebar shows when a new release is available. WattLoom asks GitHub once a day; turn it off or check right away under Settings → Updates. Nothing is installed automatically

## v1.4.2 – 2026-12-26

- User manual in English and German (PDF): attached to every release and included in the Windows ZIP
- English interface: dates, numbers, month names and the map legend no longer appear in German
- Demo mode shows English ride names when the interface is set to English

## v1.4.1 – 2026-12-26

- Yearly review: elevation gain and calories now show the actual totals (previously only the number of rides was counted)
- Reloading a page in the Docker and Windows versions no longer fails with "Unexpected token"
- Repeated Strava ZIP imports keep the name, photo and active/inactive status of your bikes
- Deleting a bike component now asks for confirmation
- Missing translations for chain maintenance added; outdated texts about re-import, database reset and map colors corrected

## v1.4.0 – 2026-12-09

- Segment details: efforts from the current year are highlighted in the efforts table
- Analytics pages (best efforts, heatmap, zone distribution) load instantly after startup and imports – the cache is now warmed in the background

## v1.3.1 – 2026-10-18

Add temperature profile chart to activity detail page

## v1.3.0 – 2026-10-12

- Demo mode: explore WattLoom with generated sample data, no Strava export needed (toggle in settings)
- Re-importing a Strava ZIP no longer duplicates the track data of activities that were already imported
- Refreshed brand/accent color

## v1.2.0 – 2026-10-01

- "What changed?" on the progress tab: compares the last 30/90/365 days with the same days last year or the days before (volume, speed, HR, efficiency, fitness, best efforts) and highlights notable changes
- Monthly overview: 12-month average line, year markers and best month; empty months now count as 0 km, bogus pre-2000 dates are skipped
- Estimated power and HR-based training load are labelled as such
- Fitness score shows the change vs. last year instead of level labels; the trend states its 3-month period
- Faster zone distribution (cached like best efforts and heatmap)
- Docker binds to localhost by default. **If you access WattLoom from other devices in your LAN**, start it with `WATTLOOM_BIND=0.0.0.0 docker compose up --build`

## v1.1.1 – 2026-09-28

- App name extended to "WattLoom Cycling" (UI, onboarding, README, landing page)

## v1.1.0 – 2026-09-27

- Recovery time estimate after activities/workouts (rough heuristic based on hrTSS/IF, no HRV measurement)
- Yearly average temperature line in the weather history (/tempcorr)
- Lap-based cadence analysis + cadence chart on the activity detail page
- Dark mode toggle in settings
- GitHub Pages landing page
- Power estimate: time-based NP window logic instead of point count, avg_power_w time-weighted over moving phases (standstill excluded)
- Settings: domain validation (weight_kg, birth_year, hr_max, crr, cda, bike_kg)
- Toned down the accuracy claim for the power estimate, hardened the media endpoint

## v1.0.2 – 2026-09-13

Setup wizard, import page split out, has_media label

## v1.0.1 – 2026-09-12

- Fixed Wahoo FIT import (device detection, deleting activities with segments)
- New gradient chart (grade_pct) on the activity detail page
- Segment data (segment_efforts) extended with UUID/coordinates, fixed duration tracking for Wahoo devices

## v1.0.0 – 2026-09-10

First open-source release (Git tag `v1.0.0`).

- AGPL-3.0 license, security notice, basic contributing setup
- Docker packaging (multi-stage build, `docker-compose.yml`)
- README (DE+EN) updated, demo video/GIF added
- PR events are now only marked inactive when dismissed/superseded instead of being deleted (history is preserved)
- Version number visible in the sidebar footer, `scripts/bump_version.py` for future releases
