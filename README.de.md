<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="res/banner-dark.svg">
    <img src="res/banner-light.svg" alt="WattLoom Cycling – Deine ganze Strava-Historie, auf deinem eigenen Rechner." width="100%">
  </picture>
</p>

<p align="center">Importiere deinen Strava-ZIP-Export und werte jede Fahrt aus. Kein API-Schlüssel, keine Cloud, kein Abo.</p>

<p align="center"><b><a href="#loslegen">Loslegen</a></b> · <a href="documentation/manual/WattLoom-Benutzerhandbuch.pdf">Benutzerhandbuch</a> · <a href="#vergleich">Vergleich</a> · <a href="#dokumentation">Dokumentation</a> · <a href="README.md">English</a></p>

<p align="center">
  <a href="https://github.com/Ashikaga1974/WattLoom/releases/latest"><img src="https://img.shields.io/github/v/release/Ashikaga1974/WattLoom?label=release&color=a35b41" alt="Release"></a>
  <img src="https://img.shields.io/badge/l%C3%A4uft%20auf-Windows%20%C2%B7%20Linux%20%C2%B7%20macOS-555" alt="Windows, Linux, macOS">
  <a href="LICENSE"><img src="https://img.shields.io/badge/Lizenz-AGPL--3.0-555" alt="AGPL-3.0"></a>
</p>

![Demo](res/demo.gif)

## Fragen, die WattLoom beantwortet

### Bin ich heute frisch genug für eine harte Einheit?

<img src="documentation/screenshots/question-form.png" alt="Formkurve mit Fitness, Müdigkeit und Form" width="52%" align="right">

Die Formkurve vergleicht deine Fitness mit deiner Müdigkeit und sagt dir in einem Satz, wo du stehst.
Sie rechnet mit der Herzfrequenz, du brauchst also keinen Powermeter.

<br clear="all">

### Wann ist meine Kette fällig?

<img src="documentation/screenshots/question-wear.png" alt="Verschleißbalken für Mantel, Bremsbeläge und Kette" width="52%" align="left">

Jedes Teil hat einen eigenen Verschleißbalken und ein geschätztes Wechseldatum. WattLoom verwaltet auch
dein Teilelager und zeigt, was jedes Rad pro 100 km kostet.

<br clear="all">

### Werde ich an meinem Hausberg schneller?

<img src="documentation/screenshots/question-segment.png" alt="Eigener Strecken-Abschnitt auf der Karte mit Rangliste" width="52%" align="right">

Markiere einen beliebigen Abschnitt auf der Karte. WattLoom findet jede Fahrt, die ihn enthält, und
sortiert deine Durchgänge nach Zeit.

<br clear="all">

<details>
<summary><b>Alle Funktionen</b></summary>

| Bereich | Was es kann |
|---------|-------------|
| **Dashboard** | Letzte Fahrt, Trainingsform (TSB/CTL/ATL), Trainingsziele, Verschleiß-Warnungen, neue Bestzeiten, Kennzahlen, Distanz- und Volumen-Charts |
| **Aktivitäten** | Radtouren und Workouts mit Filtern; Detailansicht mit Karte, Höhen-/Speed-/HF-Profil, Wetter, Fotos, geschätzter Leistung |
| **Trainingslast** | Formkurve (CTL/ATL/TSB, hrTSS), HF-Zonen, 80/20-Trainingsverteilung, Fitness-Fingerprint-Score |
| **Leistung** | Bestzeiten je Distanz (5–70 km), Tempoentwicklung, aerobe Effizienz, HF-Kurve, Kadenz |
| **Strecken** | Heatmap aller Tracks, ähnliche Fahrten über echte Streckenübereinstimmung finden, eigene Segmente mit Vergleich aller Durchgänge |
| **Wetter** | Speed vs. Temperatur und Wind, Wetterverlauf über alle Jahre (kostenlos über Open-Meteo) |
| **Bikes** | Verschleiß je Komponente, Wartungsliste, Teilelager, Unterhaltskosten pro 100 km, Bike-Vergleich |
| **Übersichten** | „Was hat sich verändert?“-Vergleich der letzten 30/90/365 Tage, Jahresfortschritt mit Prognose, Jahresvergleich, Kalender, Werktag vs. Wochenende, Kalorien, „Wrapped“-Jahresrückblick |
| **Import** | Strava-ZIP-Export plus einzelne FIT/TCX/GPX-Dateien (z. B. direkt von der Uhr) |
| **Sonstiges** | Optionale Betablocker-HF-Korrektur, Oberfläche auf Deutsch/Englisch, helles/dunkles Design |

</details>

<details>
<summary><b>Weitere Screenshots</b></summary>

<table>
  <tr>
    <td width="50%"><a href="documentation/screenshots/dashboard.png"><img src="documentation/screenshots/dashboard.png" alt="Dashboard"></a><br><sub>Dashboard</sub></td>
    <td width="50%"><a href="documentation/screenshots/activitieslist.png"><img src="documentation/screenshots/activitieslist.png" alt="Aktivitätsliste"></a><br><sub>Aktivitätsliste</sub></td>
  </tr>
  <tr>
    <td width="50%"><a href="documentation/screenshots/activitiesdetails.png"><img src="documentation/screenshots/activitiesdetails.png" alt="Fahrt mit Karte, nach Tempo eingefärbt"></a><br><sub>Fahrt mit Karte, nach Tempo eingefärbt</sub></td>
    <td width="50%"><a href="documentation/screenshots/form.png"><img src="documentation/screenshots/form.png" alt="Form & Fitness (PMC)"></a><br><sub>Form & Fitness (PMC)</sub></td>
  </tr>
  <tr>
    <td width="50%"><a href="documentation/screenshots/segments.png"><img src="documentation/screenshots/segments.png" alt="Eigener Strecken-Abschnitt mit allen Durchgängen"></a><br><sub>Eigener Strecken-Abschnitt mit allen Durchgängen</sub></td>
    <td width="50%"><a href="documentation/screenshots/weather.png"><img src="documentation/screenshots/weather.png" alt="Wetter & Leistung"></a><br><sub>Wetter & Leistung</sub></td>
  </tr>
  <tr>
    <td width="50%"><a href="documentation/screenshots/bikes.png"><img src="documentation/screenshots/bikes.png" alt="Bikes & Komponenten-Verschleiß"></a><br><sub>Bikes & Komponenten-Verschleiß</sub></td>
  </tr>
</table>

</details>

Wie jeder Wert berechnet wird und welche Werte Schätzungen sind, steht in
[CALCULATIONS.md](documentation/CALCULATIONS.md) (Englisch).

## Loslegen

### Windows

`WattLoom-windows.zip` aus dem [neuesten Release](https://github.com/Ashikaga1974/WattLoom/releases/latest) herunterladen, an beliebiger
Stelle entpacken und `WattLoom.exe` starten. Der Browser öffnet sich automatisch auf
**http://localhost:8000**.

<details>
<summary><b>Ordner und automatischer Import</b></summary>

- Deine Daten liegen unter `%APPDATA%\WattLoom\data`, nicht im Programmordner, und bleiben deshalb bei Updates erhalten.
- Den Strava-Export-ZIP in den Ordner `download\` neben `WattLoom.exe` legen.
- FIT/TCX/GPX-Dateien im Ordner `sync\` neben `WattLoom.exe` (z. B. von der Companion-App der Uhr
  abgelegt) werden automatisch importiert, solange WattLoom läuft. Das Ergebnis steht auf der Import-Seite.

</details>

<details>
<summary><b>Update von v1.1.1 oder älter</b></summary>

Diese Versionen haben `data\` neben der `.exe` abgelegt. Vor dem ersten Start der neuen Version entweder
über den alten Ordner entpacken oder den alten `data\`-Ordner neben die neue `WattLoom.exe` kopieren.
Beim ersten Start wird er einmalig nach `%APPDATA%\WattLoom\data` verschoben (der alte Ordner bleibt
als `data.migrated-<Datum>` liegen).

</details>

### Linux

`WattLoom-linux-x86_64.tar.gz` aus dem [neuesten Release](https://github.com/Ashikaga1974/WattLoom/releases/latest) herunterladen, dann:

```bash
tar -xzf WattLoom-linux-x86_64.tar.gz
cd WattLoom
./WattLoom
```

Der Browser öffnet sich automatisch auf **http://localhost:8000**. Beenden mit `Strg+C` im Terminal.

- Läuft auf 64-Bit-Systemen (Intel/AMD) ab glibc 2.35, z. B. Arch/CachyOS, Fedora, Ubuntu ab 22.04 und Debian ab 12.
  Python und Node.js sind nicht nötig.
- Deine Daten liegen unter `~/.local/share/WattLoom/data`, nicht im Programmordner, und bleiben deshalb bei Updates erhalten.
- Den Strava-Export-ZIP in den Ordner `download/` neben dem Programm legen. FIT/TCX/GPX-Dateien in `sync/`
  werden automatisch importiert, solange WattLoom läuft. Beide Ordner entstehen beim ersten Start.

### Docker

Voraussetzung: [Docker Desktop](https://www.docker.com/products/docker-desktop/) (Windows/macOS) oder
Docker Engine mit Compose-Plugin (Linux).

```bash
git clone https://github.com/Ashikaga1974/WattLoom.git
cd WattLoom
docker compose up --build
```

Danach **http://localhost:8000** öffnen.

- Deine Daten liegen im lokalen Ordner `wattloom-data/` und bleiben über Container-Neustarts erhalten.
- Den Strava-Export-ZIP nach `wattloom-data/download/` legen.
- Standardmäßig ist WattLoom nur von diesem Rechner aus erreichbar. Für andere Geräte im LAN mit
  `WATTLOOM_BIND=0.0.0.0 docker compose up --build` starten.

### Aus dem Quellcode (Linux/macOS)

Python ≥ 3.11 und Node.js ≥ 20, siehe [DEVELOPMENT.md](documentation/DEVELOPMENT.md) (Englisch).

### Fahrten importieren

1. In Strava unter Einstellungen → Mein Konto → Meine Daten herunterladen die ZIP herunterladen.
2. Die ZIP in den Ordner `download` legen (bei Windows/Linux/Docker siehe oben).
3. WattLoom starten, den kurzen Einrichtungsassistenten ausfüllen und den Import auf der Seite **Import**
   starten. Dort lassen sich auch einzelne FIT/TCX/GPX-Dateien importieren.

Kein Export zur Hand? Mit **Einstellungen → Demo-Modus** kannst du dich mit Beispieldaten umsehen. Deine
eigenen Daten bleiben unberührt und sind nach dem Ausschalten wieder da.

## Sicherheitshinweis

> [!WARNING]
> WattLoom hat keine Anmeldung, weil es für eine Person am eigenen Rechner gebaut ist. **Niemals ins offene
> Internet stellen**: Port 8000 (bzw. 5173) nicht öffentlich freigeben. Für Fernzugriff einen VPN-Tunnel wie
> WireGuard oder Tailscale nutzen. Im eigenen, vertrauenswürdigen LAN dürfen deine Geräte zugreifen.

## Netzwerkzugriffe

WattLoom sendet keine Telemetrie. Die App ruft Open-Meteo für das Wetter zu deinen Fahrten auf, OpenStreetMap
für die Kartenbilder, unpkg.com für die Kartenmarker und einmal am Tag GitHub, um nach einer neuen Version zu sehen. Wie bei jedem Webzugriff sieht
GitHub dabei deine IP-Adresse, Fahrtdaten werden nicht übertragen. Abschalten kannst du die Update-Prüfung unter
**Einstellungen → Updates**.

## Vergleich

| | WattLoom Cycling | Strava | GoldenCheetah | Intervals.icu |
|---|---|---|---|---|
| Lokale Daten | ✅ | ❌ | ✅ | ❌ |
| Läuft ohne Strava-API | ✅ | — | ✅ | ✅ |
| Läuft ohne Cloud-Account | ✅ | ❌ | ✅ | ❌ |
| Web-UI | ✅ | ✅ | ❌ (Desktop-App) | ✅ |
| Open Source | ✅ | ❌ | ✅ | ❌ |

Der Funktionsumfang der anderen Tools ändert sich laufend, dazu bitte deren aktuelle Doku prüfen.

## Dokumentation

Das Benutzerhandbuch gibt es auf Deutsch und Englisch, die technische Dokumentation nur auf Englisch.

| Dokument | Inhalt |
|----------|--------|
| [Benutzerhandbuch (PDF)](documentation/manual/WattLoom-Benutzerhandbuch.pdf) | Schritt-für-Schritt-Anleitung mit Bildern, liegt auch in den Downloads für Windows und Linux ([englische Fassung](documentation/manual/WattLoom-User-Manual.pdf)) |
| [Calculations](documentation/CALCULATIONS.md) | Wie Leistung, Trainingslast, Scores und Bestzeiten berechnet werden |
| [Development](documentation/DEVELOPMENT.md) | Start aus dem Quellcode, Tests, Builds, Releases |
| [Architecture](documentation/ARCHITECTURE.md) | Projektstruktur, Datenbankschema, Tech-Stack |
| API-Referenz | Eingebaut: **http://localhost:8000/docs**, solange das Backend läuft |
| [Mitwirken](CONTRIBUTING.de.md) | Bugs melden, Feature-Wünsche, Pull Requests |
| [Changelog](CHANGELOG.md) | Release-Historie |

## Unterstützen

WattLoom ist kostenlos und Open Source, entwickelt und gepflegt in meiner Freizeit. Kein Feature wird jemals
hinter einer Bezahlschranke landen. Wenn es dir nützt, kannst du mir
[einen Kaffee ausgeben](https://buymeacoffee.com/buellsunited).

## Lizenz

**AGPL-3.0** – echtes Open Source. Weiterverbreitung und Modifikation sind erlaubt; wird eine
modifizierte Version (auch als gehosteter Service) Dritten zugänglich gemacht, muss der
Quellcode der Änderungen ebenfalls unter AGPL-3.0 offengelegt werden. Siehe [LICENSE](LICENSE).
Copyright (c) 2026 Ashikaga1974.
