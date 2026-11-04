"""
Einzelimport einer externen .gpx-Datei.
Erkennt anhand von <trk><type> bzw. bike_id ob die Aktivität als Radfahrt
(activities) oder als Workout (other_activities) gespeichert wird.
"""
import sqlite3
from datetime import datetime, timezone

from lxml import etree

from backend.importer.gpx import NS, _attr_float, _text_str, _text_float, _text_int, import_gpx, read_gpx_device
from backend.importer.sport_codes import is_ride_sport, sport_code_label_de, to_sport_code
from backend.utils import MOVING_THRESHOLD_MS as _MOVING_THRESHOLD_MS
from backend.utils import haversine_m


def import_single_gpx(conn: sqlite3.Connection, gpx_bytes: bytes, bike_id: str | None = None) -> dict:
    """
    Importiert eine einzelne .gpx-Datei direkt in die DB.
    - Radtouren (<trk><type>: 1/Ride/cycling) mit bike_id → activities
    - Alles andere (inkl. Rad-Sport ohne bike_id)          → other_activities
    Gibt {"activity_id": int, "name": str, "is_ride": bool} zurück.
    """
    root = etree.fromstring(gpx_bytes)

    # Startzeit: <metadata><time> → erster Trackpunkt
    start_str = _text_str(root, "gpx:metadata/gpx:time")
    if not start_str:
        tpts = root.xpath(".//gpx:trkpt/gpx:time", namespaces=NS)
        start_str = tpts[0].text if tpts else None
    if not start_str:
        raise ValueError("Startzeit konnte nicht aus der GPX-Datei gelesen werden")

    try:
        start_dt = datetime.fromisoformat(start_str.replace("Z", "+00:00"))
    except ValueError:
        raise ValueError(f"Ungültiges Datum in der GPX-Datei: {start_str!r}")
    start_dt = start_dt.astimezone(timezone.utc)

    activity_id = -int(start_dt.timestamp())
    start_date  = start_dt.strftime('%Y-%m-%dT%H:%M:%S')
    local_date  = start_dt.strftime("%d.%m.%Y")

    # Aktivitätsname: ein echter, vom Gerät/Nutzer vergebener Titel hat Vorrang –
    # <trk><name> → <metadata><name>. Ohne echten Titel wird wie bei fit/tcx_single.py
    # ein Name aus Sport-Label + Datum + Gerät komponiert.
    trk_name = _text_str(root, "gpx:trk/gpx:name") or _text_str(root, "gpx:metadata/gpx:name")

    device = read_gpx_device(gpx_bytes, compressed=False)
    device_hint = f" ({device})" if device and device != "Unbekannt" else ""

    # Sport-Typ aus <trk><type>
    sport_raw = (_text_str(root, "gpx:trk/gpx:type") or "").strip()
    sport_lower = sport_raw.lower()

    # Trackpunkte aggregieren: Distanz, Dauer, Elevation, HR
    trkpts = root.xpath(".//gpx:trkpt", namespaces=NS)
    stats = _aggregate_trackpoints(trkpts)

    # Sport-Routing: type-String → Radfahrt, oder bike_id als Signal. Ohne bike_id
    # (Nutzerwahl "kein Rad" im Import-Dialog) fällt es auf Workout, unabhängig
    # vom erkannten Sport-Typ.
    is_ride = bike_id is not None and (is_ride_sport(sport_lower) or not sport_lower)

    if is_ride:
        # Gerätename wie beim FIT-Import immer in Klammern anhängen – auch an einen
        # echten Track-Titel (IGPSPORT liefert z.B. generisch "Outdoor-Radfahren").
        base_name = trk_name or f"Radfahrt {local_date}"
        name = f"{base_name}{device_hint}"
        return _import_as_ride(
            conn, gpx_bytes, activity_id, start_date, name, bike_id, stats,
        )

    sport_code = to_sport_code(sport_lower)
    base_name = trk_name or f"{sport_code_label_de(sport_code)} {local_date}"
    name = f"{base_name}{device_hint}"
    return _import_as_workout(
        conn, activity_id, start_date, name, sport_code, stats,
    )


def _aggregate_trackpoints(trkpts: list) -> dict:
    """Berechnet Distanz, Moving Time, Elapsed Time, Elevation und HR."""
    total_dist_m  = 0.0
    elev_gain     = 0.0
    elev_loss     = 0.0
    moving_time_s = 0.0
    hr_values: list[int] = []
    cadence_values: list[int] = []

    prev_lat: float | None = None
    prev_lon: float | None = None
    prev_alt: float | None = None
    prev_ts:  datetime | None = None
    first_ts: datetime | None = None
    last_ts:  datetime | None = None

    for tpt in trkpts:
        lat    = _attr_float(tpt, "lat")
        lon    = _attr_float(tpt, "lon")
        alt    = _text_float(tpt, "gpx:ele")
        ts_str = _text_str(tpt, "gpx:time")
        hr     = (
            _text_int(tpt, ".//gpxdata:hr")
            or _text_int(tpt, ".//ns3:TrackPointExtension/ns3:hr")
        )
        cadence = (
            _text_int(tpt, ".//gpxdata:cadence")
            or _text_int(tpt, ".//ns3:TrackPointExtension/ns3:cad")
        )

        ts_dt: datetime | None = None
        if ts_str:
            try:
                ts_dt = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
            except ValueError:
                pass

        if ts_dt is not None:
            if first_ts is None:
                first_ts = ts_dt
            last_ts = ts_dt

        if lat is not None and lon is not None and prev_lat is not None and prev_lon is not None:
            seg_m = haversine_m(prev_lat, prev_lon, lat, lon)
            total_dist_m += seg_m
            if ts_dt is not None and prev_ts is not None:
                dt_s = (ts_dt - prev_ts).total_seconds()
                # Nur Intervalle mit echter Bewegung zählen (analog Strava Moving Time)
                if dt_s > 0 and seg_m / dt_s >= _MOVING_THRESHOLD_MS:
                    moving_time_s += dt_s

        if alt is not None and prev_alt is not None:
            diff = alt - prev_alt
            if diff > 0:
                elev_gain += diff
            else:
                elev_loss += abs(diff)

        if hr is not None:
            hr_values.append(hr)
        if cadence is not None:
            cadence_values.append(cadence)

        prev_lat, prev_lon, prev_alt = lat, lon, alt
        if ts_dt is not None:
            prev_ts = ts_dt

    elapsed_s   = int((last_ts - first_ts).total_seconds()) if (first_ts and last_ts) else None
    avg_hr      = round(sum(hr_values) / len(hr_values)) if hr_values else None
    avg_cadence = round(sum(cadence_values) / len(cadence_values)) if cadence_values else None
    max_cadence = max(cadence_values) if cadence_values else None

    return {
        "distance_m":       total_dist_m if total_dist_m > 0 else None,
        "moving_time_s":    int(moving_time_s) if moving_time_s > 0 else elapsed_s,
        "elapsed_s":        elapsed_s,
        "elevation_gain_m": round(elev_gain) if elev_gain > 0 else None,
        "elevation_loss_m": round(elev_loss) if elev_loss > 0 else None,
        "avg_hr":           avg_hr,
        "avg_cadence":      avg_cadence,
        "max_cadence":      max_cadence,
    }


# ── interne Helfer ─────────────────────────────────────────────────────────────

def _import_as_ride(
    conn: sqlite3.Connection,
    gpx_bytes: bytes,
    activity_id: int,
    start_date: str,
    name: str | None,
    bike_id: str,
    stats: dict,
) -> dict:
    dup = conn.execute("SELECT id FROM activities WHERE id = ?", (activity_id,)).fetchone()
    if dup:
        raise ValueError(f"Aktivität vom {start_date[:16].replace('T', ' ')} UTC bereits importiert (ID {activity_id})")

    dist    = stats["distance_m"]
    moving  = stats["moving_time_s"]
    elapsed = stats["elapsed_s"]
    avg_speed = (dist / moving) if (dist and moving) else None

    with conn:
        conn.execute("""
            INSERT INTO activities (
                id, name, activity_type, sport_type, start_date, start_date_local,
                timezone, distance_m, moving_time_s, elapsed_time_s,
                elevation_gain_m, elevation_loss_m,
                avg_speed_ms, max_speed_ms,
                avg_hr, max_hr, avg_power_w, max_power_w, avg_cadence,
                avg_temp_c, calories, bike_id, commute, trainer, manual,
                track_file, has_track, imported_at, smart_device
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, (
            activity_id, name, "ride", "ride",
            start_date, start_date, None,
            dist,
            moving, elapsed,
            stats["elevation_gain_m"], stats["elevation_loss_m"],
            avg_speed, None,
            stats["avg_hr"], None, None, None, None,
            None, None, bike_id,
            0, 0, 1, None, 0,
            datetime.now(timezone.utc).isoformat(),
            read_gpx_device(gpx_bytes, compressed=False),
        ))

    import_gpx(conn, activity_id, gpx_bytes, compressed=False)

    # max_speed_ms aus den bereits geglätteten per-Punkt-Geschwindigkeiten ableiten
    # (GPX liefert keine Gerätemetrik dafür). Geglättete speed_ms vermeiden, dass
    # einzelne GPS-Spitzen als unrealistische Höchstgeschwindigkeit durchschlagen.
    row = conn.execute(
        "SELECT COUNT(*), MAX(speed_ms) FROM track_points WHERE activity_id = ?",
        (activity_id,),
    ).fetchone()
    count, max_speed_ms = row[0], row[1]
    if count > 0:
        with conn:
            conn.execute(
                "UPDATE activities SET has_track=1, max_speed_ms=? WHERE id=?",
                (max_speed_ms, activity_id),
            )

    return {
        "activity_id": activity_id, "name": name, "is_ride": True,
        "sport_type": "ride", "start_date_local": start_date,
    }


def _import_as_workout(
    conn: sqlite3.Connection,
    activity_id: int,
    start_date: str,
    name: str | None,
    sport_code: str,
    stats: dict,
) -> dict:
    dup = conn.execute("SELECT id FROM other_activities WHERE id = ?", (activity_id,)).fetchone()
    if dup:
        raise ValueError(f"Aktivität vom {start_date[:16].replace('T', ' ')} UTC bereits importiert (ID {activity_id})")

    with conn:
        conn.execute("""
            INSERT INTO other_activities
                (id, name, sport_type, start_date_local,
                 moving_time_s, elapsed_time_s, avg_hr, max_hr,
                 avg_cadence, max_cadence, calories, imported_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
        """, (
            activity_id, name, sport_code, start_date,
            stats["moving_time_s"], stats["elapsed_s"],
            stats["avg_hr"], None, stats["avg_cadence"], stats["max_cadence"], None,
            datetime.now(timezone.utc).isoformat(),
        ))

    return {
        "activity_id": activity_id, "name": name, "is_ride": False,
        "sport_type": sport_code, "start_date_local": start_date,
    }
