import logging
import threading
import sys
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel

from backend import demo_mode, folder_import_log
from backend.api.errors import api_error
from backend.importer.errors import DuplicateActivityError

router = APIRouter(prefix="/import", tags=["import"])
logger = logging.getLogger(__name__)

_state: dict = {
    "status": "idle",   # idle | running | done | error
    "log": [],
    "zip_name": None,
}
_lock = threading.Lock()


class _ListStream:
    """Leitet print()-Ausgaben zeilenweise in die Log-Liste um."""

    def __init__(self) -> None:
        self._buf = ""

    def write(self, s: str) -> None:
        self._buf += s
        while "\n" in self._buf:
            line, self._buf = self._buf.split("\n", 1)
            if line:
                with _lock:
                    _state["log"].append(line)

    def flush(self) -> None:
        pass


def _run_power_estimation(only_missing: bool = False) -> None:
    """Schätzt Leistung für Radtouren mit Track-Daten (bulk, inline).
    only_missing=True (automatischer Lauf nach ZIP-Import): nur Rides ohne bestehende
    Schätzung, damit nicht bei jedem Import erneut über die gesamte Historie simuliert wird.
    only_missing=False (POST /import/recalculate-power, manuell angestoßen): alle Rides neu
    schätzen, z.B. nach einer Änderung von crr/cda/bike_kg in den Einstellungen."""
    from backend.database import db_connection
    from backend.importer.power_estimator import estimate_and_store, _get_weight_kg

    with db_connection() as conn:
        weight_kg = _get_weight_kg(conn)

    if weight_kg is None:
        print("  Leistungsschätzung übersprungen – kein Körpergewicht in Einstellungen")
        return

    missing_clause = " AND est_avg_power_w IS NULL" if only_missing else ""
    with db_connection() as conn:
        ids = [
            r[0]
            for r in conn.execute(
                f"SELECT id FROM activities WHERE has_track = 1{missing_clause} ORDER BY start_date DESC"
            ).fetchall()
        ]

    done = 0
    for activity_id in ids:
        try:
            with db_connection() as conn:
                if estimate_and_store(conn, activity_id):
                    done += 1
        except Exception as exc:
            logger.error("Leistungsschätzung activity %s: %s", activity_id, exc)

    print(f"  Leistungsschätzung: {done}/{len(ids)} Aktivitäten geschätzt")
    logger.info("Leistungsschätzung abgeschlossen: %d/%d Aktivitäten", done, len(ids))


def _fmt_hms(seconds: float) -> str:
    """34:12 unter einer Stunde, sonst 1:02:33."""
    s = round(seconds)
    h, rem = divmod(s, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def _invalidate_analytics_cache() -> None:
    """Verwirft den best_by_distance-/heatmap-Cache (siehe backend/cache.py) – neue oder
    gelöschte Aktivitäten/Tracks würden sonst bis zum nächsten Backend-Neustart mit dem
    alten Datenstand angezeigt."""
    from backend.cache import invalidate
    invalidate()


def _match_segments_for_activity(activity_id: int) -> None:
    """Prüft eine einzelne (neu importierte) Aktivität gegen alle bestehenden Segmente
    (siehe backend/segment_matching.py). Fehler werden nur geloggt, brechen den Import nicht ab."""
    import json
    from backend.database import db_connection
    from backend.segment_matching import match_segment_in_activity, store_effort

    try:
        with db_connection() as conn:
            segments = conn.execute("SELECT * FROM custom_segments").fetchall()
            for seg in segments:
                seg_points = json.loads(seg["points"])
                result = match_segment_in_activity(conn, seg_points, seg["distance_m"], activity_id)
                if result is None:
                    continue
                store_effort(conn, seg["id"], activity_id, result)
    except Exception as exc:
        logger.error("Segment-Matching für activity %s fehlgeschlagen: %s", activity_id, exc)


def _match_segments_after_zip_import() -> None:
    """Rescan aller Segmente über alle Aktivitäten (bbox-vorgefiltert) nach einem
    ZIP-Bulk-Import – einfacher als die neuen/geänderten Aktivitäts-IDs aus run_import()
    durchzureichen, und dank ON CONFLICT-Upsert in custom_segment_efforts idempotent."""
    from backend.database import db_connection
    from backend.segment_matching import match_segment_against_all

    try:
        with db_connection() as conn:
            segments = conn.execute("SELECT * FROM custom_segments").fetchall()
        total = 0
        for seg in segments:
            with db_connection() as conn:
                total += match_segment_against_all(conn, dict(seg))
        if segments:
            print(f"  Segmente: {total} Treffer über {len(segments)} Segment(e)")
            logger.info("Segment-Matching nach ZIP-Import: %d Treffer über %d Segmente", total, len(segments))
    except Exception as exc:
        logger.error("Segment-Matching nach ZIP-Import fehlgeschlagen: %s", exc)


def _check_new_prs(baseline: dict, activity_ids: list[int] | None = None) -> None:
    """Vergleicht den Best-by-Distance-Snapshot von vor dem Import mit dem aktuellen
    Stand und meldet neue persönliche Bestzeiten (siehe backend/pr_detection.py).
    activity_ids: bei Einzelimporten (genau 1 neue Aktivität) übergeben, damit
    detect_and_record() nur diese statt aller Aktivitäten neu scannt."""
    from backend.database import db_connection
    from backend.pr_detection import detect_and_record

    try:
        with db_connection() as conn:
            events = detect_and_record(conn, baseline, activity_ids=activity_ids)
        for e in events:
            print(f"  🏆 Neuer PR: {e['distance_km']:.0f} km in {_fmt_hms(e['best_time_s'])} ({e['activity_name']})")
            logger.info("Neuer PR: %.0f km in %.0fs (activity %s)", e["distance_km"], e["best_time_s"], e["activity_id"])
    except Exception as exc:
        logger.error("PR-Check fehlgeschlagen: %s", exc)


def _run_import() -> None:
    from backend.importer.pipeline import run_import, _find_latest_zip
    from backend.api.weather import _fetch_all_job
    from backend.database import db_connection
    from backend.pr_detection import snapshot

    stream = _ListStream()
    old_stdout = sys.stdout
    sys.stdout = stream
    try:
        zip_path = _find_latest_zip()
        with _lock:
            _state["zip_name"] = zip_path.name

        with db_connection() as conn:
            baseline = snapshot(conn)

        run_import(zip_path)
        _invalidate_analytics_cache()

        print("→ Wetter abrufen …")
        _fetch_all_job()

        print("→ Leistung schätzen …")
        _run_power_estimation(only_missing=True)

        print("→ Bestzeiten prüfen …")
        _check_new_prs(baseline)

        print("→ Segmente abgleichen …")
        _match_segments_after_zip_import()

        with _lock:
            _state["status"] = "done"
    except Exception as exc:
        sys.stdout = old_stdout
        logger.error("ZIP-Import fehlgeschlagen: %s", exc, exc_info=True)
        with _lock:
            _state["log"].append(f"FEHLER: {exc}")
            _state["status"] = "error"
        return
    finally:
        sys.stdout = old_stdout


def _reject_in_demo_mode() -> None:
    """Im Demo-Modus würden Importe in der Wegwerf-Demo-DB landen statt bei den echten Daten."""
    if demo_mode.is_active():
        raise api_error(409, "demo_mode_active", "Import ist im Demo-Modus gesperrt")


def is_import_running() -> bool:
    with _lock:
        return _state["status"] == "running"


@router.post("/start", dependencies=[Depends(_reject_in_demo_mode)])
def start_import():
    with _lock:
        if _state["status"] == "running":
            return {"status": "running", "message": "Import läuft bereits"}
        _state["status"] = "running"
        _state["log"] = []
        _state["zip_name"] = None

    threading.Thread(target=_run_import, daemon=True).start()
    return {"status": "running"}


@router.get("/status")
def import_status():
    with _lock:
        return {
            "status": _state["status"],
            "log": list(_state["log"]),
            "zip_name": _state["zip_name"],
        }


class FolderLogAcknowledge(BaseModel):
    until: str


@router.get("/folder-log")
def get_folder_log() -> dict:
    """Ergebnisse der automatischen Importe aus sync/. Im Demo-Modus leer: Die Einträge verweisen
    auf Aktivitäten der echten DB."""
    if demo_mode.is_active():
        return {"recent": [], "open_failures": []}
    return folder_import_log.get_overview()


@router.post("/folder-log/acknowledge", dependencies=[Depends(_reject_in_demo_mode)])
def acknowledge_folder_log(body: FolderLogAcknowledge) -> dict:
    """Blendet die offenen Fehlschläge bis zum angegebenen Zeitstempel aus."""
    folder_import_log.acknowledge(body.until)
    return folder_import_log.get_overview()


def _single_import_error(error: ValueError) -> HTTPException:
    """Fehler eines Einzelimports als API-Fehler. Dubletten bekommen einen eigenen Code samt
    Verweis auf die vorhandene Aktivität. Status bleibt 400: 409 heißt für den Ordner-Watcher
    "später erneut versuchen" (Demo-Modus)."""
    if not isinstance(error, DuplicateActivityError):
        return api_error(400, "import_failed", str(error))
    exc = api_error(400, "already_imported", str(error))
    exc.detail |= {"activity_id": error.activity_id, "is_ride": error.is_ride}
    return exc


@router.post("/fit-file", dependencies=[Depends(_reject_in_demo_mode)])
async def import_fit_file(
    file: UploadFile = File(...),
    bike_id: str | None = Form(None),
) -> dict:
    """
    Importiert eine einzelne .fit-Datei direkt in die DB.
    bike_id ist nur für Radtouren (sport: cycling/generic) erforderlich;
    Workouts werden ohne Rad in other_activities gespeichert.
    """
    if not file.filename or not file.filename.lower().endswith(".fit"):
        raise api_error(400, "invalid_file_type_fit", "Nur .fit-Dateien werden unterstützt")

    data = await file.read()

    from backend.database import db_connection
    from backend.importer.fit_single import import_single_fit
    from backend.pr_detection import snapshot

    try:
        with db_connection() as conn:
            baseline = snapshot(conn)
            result = import_single_fit(conn, data, bike_id or None)
    except ValueError as e:
        raise _single_import_error(e)

    logger.info("FIT-Import: %s (activity %s, is_ride=%s)", file.filename, result["activity_id"], result["is_ride"])

    if result.get("is_ride"):
        _run_weather_and_power_async(result["activity_id"])
        _invalidate_analytics_cache()
        _check_new_prs(baseline, activity_ids=[result["activity_id"]])
        _match_segments_for_activity(result["activity_id"])

    return result


def _estimate_power_for_activity(activity_id: int) -> None:
    """Schätzt Leistung für eine importierte Radtour und speichert das Ergebnis."""
    from backend.database import db_connection
    from backend.importer.power_estimator import estimate_and_store
    try:
        with db_connection() as conn:
            estimate_and_store(conn, activity_id)
    except Exception as exc:
        logger.error("Leistungsschätzung für activity %s fehlgeschlagen: %s", activity_id, exc)


def _run_weather_and_power_async(activity_id: int) -> None:
    """Holt Wetter + schätzt Leistung im Hintergrund, damit der Einzelimport nicht auf den
    externen Open-Meteo-Call warten muss. Power-Schätzung läuft bewusst NACH dem Wetter-Fetch
    (nicht parallel dazu) im selben Thread, da sie weather_temp_c für die Luftdichte nutzt,
    falls vorhanden – sonst würde sie immer auf den Temperatur-Fallback zurückfallen."""
    def _job() -> None:
        _fetch_weather_for_activity(activity_id)
        _estimate_power_for_activity(activity_id)

    threading.Thread(target=_job, daemon=True).start()


def _fetch_weather_for_activity(activity_id: int) -> None:
    """Holt Wetter für eine neu importierte Radtour. Fehler werden nur geloggt."""
    from backend.database import db_connection
    from backend.weather import fetch_weather

    try:
        with db_connection() as conn:
            row = conn.execute(
                """SELECT a.start_date, tp.lat, tp.lon
                   FROM activities a
                   JOIN track_points tp ON tp.activity_id = a.id
                   WHERE a.id = ? AND tp.lat IS NOT NULL AND tp.lon IS NOT NULL
                   ORDER BY tp.timestamp LIMIT 1""",
                (activity_id,),
            ).fetchone()

        if not row:
            logger.info("Kein Track-Punkt mit Koordinaten für activity %s – Wetter übersprungen", activity_id)
            return

        weather = fetch_weather(row["lat"], row["lon"], row["start_date"])
        if weather is None:
            return

        with db_connection() as conn:
            with conn:
                conn.execute(
                    """UPDATE activities
                       SET weather_temp_c=?, weather_wind_ms=?, weather_wind_deg=?, weather_precip_mm=?
                       WHERE id=?""",
                    (weather["temp_c"], weather["wind_ms"], weather["wind_deg"], weather["precip_mm"], activity_id),
                )
        logger.info("Wetter für activity %s: %.1f°C, %.1f m/s", activity_id, weather["temp_c"] or 0, weather["wind_ms"] or 0)

    except Exception as exc:
        logger.error("Wetter-Fetch für activity %s fehlgeschlagen: %s", activity_id, exc)


@router.post("/tcx-file", dependencies=[Depends(_reject_in_demo_mode)])
async def import_tcx_file(
    file: UploadFile = File(...),
    bike_id: str | None = Form(None),
) -> dict:
    """
    Importiert eine einzelne .tcx-Datei direkt in die DB.
    bike_id ist nur für Radtouren (Sport: biking/cycling) erforderlich;
    Workouts werden ohne Rad in other_activities gespeichert.
    """
    if not file.filename or not file.filename.lower().endswith(".tcx"):
        raise api_error(400, "invalid_file_type_tcx", "Nur .tcx-Dateien werden unterstützt")

    data = await file.read()

    from backend.database import db_connection
    from backend.importer.tcx_single import import_single_tcx
    from backend.pr_detection import snapshot

    try:
        with db_connection() as conn:
            baseline = snapshot(conn)
            result = import_single_tcx(conn, data, bike_id or None)
    except ValueError as e:
        raise _single_import_error(e)

    logger.info("TCX-Import: %s (activity %s, is_ride=%s)", file.filename, result["activity_id"], result["is_ride"])

    if result.get("is_ride"):
        _run_weather_and_power_async(result["activity_id"])
        _invalidate_analytics_cache()
        _check_new_prs(baseline, activity_ids=[result["activity_id"]])
        _match_segments_for_activity(result["activity_id"])

    return result


@router.post("/gpx-file", dependencies=[Depends(_reject_in_demo_mode)])
async def import_gpx_file(
    file: UploadFile = File(...),
    bike_id: str | None = Form(None),
) -> dict:
    """
    Importiert eine einzelne .gpx-Datei direkt in die DB.
    bike_id ist nur für Radtouren erforderlich (oder als Signal wenn <type> fehlt);
    Workouts werden ohne Rad in other_activities gespeichert.
    """
    if not file.filename or not file.filename.lower().endswith(".gpx"):
        raise api_error(400, "invalid_file_type_gpx", "Nur .gpx-Dateien werden unterstützt")

    data = await file.read()

    from backend.database import db_connection
    from backend.importer.gpx_single import import_single_gpx
    from backend.pr_detection import snapshot

    try:
        with db_connection() as conn:
            baseline = snapshot(conn)
            result = import_single_gpx(conn, data, bike_id or None)
    except ValueError as e:
        raise _single_import_error(e)

    logger.info("GPX-Import: %s (activity %s, is_ride=%s)", file.filename, result["activity_id"], result["is_ride"])

    if result.get("is_ride"):
        _run_weather_and_power_async(result["activity_id"])
        _invalidate_analytics_cache()
        _check_new_prs(baseline, activity_ids=[result["activity_id"]])
        _match_segments_for_activity(result["activity_id"])

    return result


def _recalculate_one_track_speeds(conn, activity_id: int) -> bool:
    """Berechnet speed_ms + distance_m aus lat/lon/timestamp für einen Track.
    Nur Aktivitäten mit mind. einem lat/lon-Punkt ohne speed_ms werden angefasst."""
    from datetime import datetime
    from backend.utils import haversine_m, smooth_speeds

    needs = conn.execute(
        "SELECT 1 FROM track_points WHERE activity_id=? AND lat IS NOT NULL AND speed_ms IS NULL LIMIT 1",
        (activity_id,),
    ).fetchone()
    if not needs:
        return False

    pts = conn.execute(
        "SELECT id, lat, lon, timestamp FROM track_points WHERE activity_id=? ORDER BY id",
        (activity_id,),
    ).fetchall()

    updates = []
    cum_dist = 0.0
    prev_lat = prev_lon = prev_ts = None

    for pt_id, lat, lon, ts_str in pts:
        ts_dt = None
        if ts_str:
            try:
                ts_dt = datetime.fromisoformat(ts_str)
            except ValueError:
                pass

        speed_ms = None
        if lat is not None and lon is not None:
            if prev_lat is not None:
                seg_m = haversine_m(prev_lat, prev_lon, lat, lon)
                cum_dist += seg_m
                if ts_dt is not None and prev_ts is not None:
                    dt_s = (ts_dt - prev_ts).total_seconds()
                    if dt_s > 0:
                        raw = seg_m / dt_s
                        # >40 m/s (144 km/h) = GPS-Artefakt → verwerfen
                        speed_ms = raw if raw <= 40.0 else None
            prev_lat, prev_lon = lat, lon
        if ts_dt is not None:
            prev_ts = ts_dt

        updates.append((speed_ms, cum_dist if cum_dist > 0 else None, pt_id))

    # GPS-Rauschen glätten
    raw_speeds = [u[0] for u in updates]
    smoothed = smooth_speeds(raw_speeds)
    updates = [(s, u[1], u[2]) for s, u in zip(smoothed, updates)]

    with conn:
        conn.executemany(
            "UPDATE track_points SET speed_ms=?, distance_m=? WHERE id=?",
            updates,
        )
    return True


def _run_recalculate_track_speeds() -> None:
    """Backfill: speed_ms + distance_m für alle Tracks ohne Geschwindigkeitsdaten."""
    from backend.database import db_connection

    with db_connection() as conn:
        ids = [
            r[0]
            for r in conn.execute(
                "SELECT DISTINCT activity_id FROM track_points WHERE lat IS NOT NULL AND speed_ms IS NULL"
            ).fetchall()
        ]

    done = 0
    for activity_id in ids:
        try:
            with db_connection() as conn:
                if _recalculate_one_track_speeds(conn, activity_id):
                    done += 1
        except Exception as exc:
            logger.error("Track-Speed-Backfill activity %s: %s", activity_id, exc)

    if done:
        # distance_m in track_points ändert sich – fließt direkt in best_by_distance ein
        _invalidate_analytics_cache()

    print(f"  Track-Speed-Backfill: {done}/{len(ids)} Aktivitäten aktualisiert")
    logger.info("Track-Speed-Backfill abgeschlossen: %d/%d", done, len(ids))


@router.post("/recalculate-track-speeds")
def recalculate_track_speeds():
    """
    Berechnet speed_ms + distance_m aus lat/lon/timestamp für alle Tracks,
    bei denen diese Werte fehlen (z.B. GPX-Import vor 2026-06-30).
    Läuft im Hintergrund.
    """
    threading.Thread(target=_run_recalculate_track_speeds, daemon=True).start()
    return {"ok": True, "message": "Track-Speed-Backfill gestartet"}


@router.post("/recalculate-power")
def recalculate_power():
    """
    Schätzt Leistung für alle Radtouren mit Track-Daten (background-Thread).
    Überschreibt bestehende Schätzungen; echte avg_power_w-Werte bleiben unberührt.
    Gibt sofort Status-Info zurück; Fortschritt wird nicht weiter gemeldet.
    """
    from backend.database import db_connection
    from backend.importer.power_estimator import estimate_and_store, _get_weight_kg

    with db_connection() as conn:
        weight_kg = _get_weight_kg(conn)

    if weight_kg is None:
        return {"ok": False, "message": "Körpergewicht nicht gesetzt – bitte zuerst in den Einstellungen eintragen"}

    threading.Thread(target=_run_power_estimation, daemon=True).start()
    return {"ok": True, "message": "Leistungsschätzung gestartet"}


@router.post("/reset", dependencies=[Depends(_reject_in_demo_mode)])
def reset_db():
    """Löscht Aktivitäten/Tracks/Laps, behält config, bikes und bike_components.
    bikes bleiben erhalten (nicht nur bike_components), da bike_components.bike_id
    per FOREIGN KEY darauf verweist – ein vorheriges DELETE FROM bikes brach hier mit
    IntegrityError ab, sobald noch Komponenten verbaut waren. Ein Re-Import aktualisiert
    bestehende bikes-Zeilen, Name, Foto und Status bleiben (siehe import_csv.py).
    Sichert die DB vorher nach data/backups/ – einziges Sicherheitsnetz gegen
    Fehlbedienung, da der tägliche systemd-Autostart-Job nicht direkt vor einem
    Reset läuft."""
    with _lock:
        if _state["status"] == "running":
            return {"ok": False, "message": "Import läuft gerade – bitte warten"}

    import shutil
    from datetime import datetime
    from backend.database import db_connection, init_db, DB_PATH
    from backend.pr_detection import remove_events_for_zip_activities

    backup_dir = DB_PATH.parent / "backups"
    backup_dir.mkdir(exist_ok=True)
    backup_name = f"mybiking_pre-reset_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
    shutil.copy2(DB_PATH, backup_dir / backup_name)

    with db_connection() as conn:
        # Vor executescript: das committet die offene Transaktion zuerst, die PR-Bereinigung
        # wird also mit persistiert (db_connection() committet selbst nicht)
        remove_events_for_zip_activities(conn)
        conn.executescript("""
            DELETE FROM track_points WHERE activity_id > 0;
            DELETE FROM laps WHERE activity_id > 0;
            DELETE FROM segment_efforts WHERE activity_id > 0;
            DELETE FROM media WHERE activity_id > 0;
            -- Segmente, deren Quell-Aktivität aus dem ZIP-Import stammt, können nach dem
            -- Reset nicht mehr sinnvoll rekonstruiert werden (Quell-Track ist weg) -> mit
            -- allen ihren Efforts löschen. Übrige Segmente (Quelle = Einzelimport) verlieren
            -- nur ihre Efforts gegen ZIP-Aktivitäten; werden beim nächsten Import neu gematcht.
            DELETE FROM custom_segment_efforts WHERE segment_id IN
                (SELECT id FROM custom_segments WHERE source_activity_id > 0);
            DELETE FROM custom_segments WHERE source_activity_id > 0;
            DELETE FROM custom_segment_efforts WHERE activity_id > 0;
            DELETE FROM activities WHERE id > 0;
            DELETE FROM other_activities;
        """)
    init_db()
    _invalidate_analytics_cache()
    with _lock:
        # Import lebt auf einer eigenen Seite (unabhängig von der Reset-Aktion in den
        # Einstellungen) – ohne diesen Reset würde sie nach einem DB-Reset weiterhin den Log/
        # Status des letzten (jetzt gelöschten) Imports anzeigen, statt korrekt "idle".
        _state["status"] = "idle"
        _state["log"] = []
        _state["zip_name"] = None
    return {"ok": True, "backup": backup_name}
