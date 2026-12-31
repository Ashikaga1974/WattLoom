"""
Protokoll der Ordner-Importe aus sync/, damit Ergebnis und Fehler in der Oberfläche sichtbar sind.

Bewusst eine Datei neben der DB statt einer Tabelle: Der Watcher läuft auf Linux/Dev als eigener
Prozess ohne DB-Zugriff und muss auch dann protokollieren können, wenn das Backend den Import
gerade abgelehnt hat. Der Bestätigungsstand ("Verstanden") liegt in einer zweiten Datei – so hat
jede Datei genau einen schreibenden Prozess und es braucht keine prozessübergreifende Sperre.
"""
import json
import logging
import threading
from datetime import datetime, timezone
from pathlib import Path

from backend.paths import DATA_DIR

logger = logging.getLogger(__name__)

LOG_PATH = DATA_DIR / "folder_imports.json"
ACK_PATH = DATA_DIR / "folder_imports_ack.json"

STATUS_IMPORTED = "imported"
STATUS_DUPLICATE = "duplicate"
STATUS_FAILED = "failed"

MAX_ENTRIES = 200
MAX_RECENT = 20

# Im gebündelten Build laufen Watcher und API im selben Prozess: Windows verweigert das Ersetzen
# einer Datei, die gerade gelesen wird
_lock = threading.Lock()


def _read_json(path: Path, default):
    """Fehlende oder beschädigte Datei → default. Das Protokoll ist reiner Komfort."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default
    return data if isinstance(data, type(default)) else default


def _write_json(path: Path, data) -> None:
    """Schreibt über eine Temp-Datei, damit der lesende Prozess nie einen halben Stand sieht."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(f"{path.name}.tmp")
    tmp_path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    tmp_path.replace(path)


def record(
    filename: str,
    status: str,
    message: str | None = None,
    activity_id: int | None = None,
    is_ride: bool | None = None,
) -> None:
    """Hängt ein Import-Ergebnis an. Schreibfehler werden nur geloggt – sie dürfen den Import nicht stören."""
    entry = {
        "at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
        "filename": filename,
        "status": status,
        "message": message,
        "activity_id": activity_id,
        "is_ride": is_ride,
    }
    try:
        with _lock:
            entries = _read_json(LOG_PATH, [])
            _write_json(LOG_PATH, [*entries, entry][-MAX_ENTRIES:])
    except OSError as exc:
        logger.warning("Import-Protokoll nicht schreibbar: %s", exc)


def _find_open_failures(entries: list[dict], acknowledged_until: str) -> list[dict]:
    """Fehlschläge, die weder bestätigt noch durch einen späteren Versuch derselben Datei überholt sind."""
    latest_by_name = {entry["filename"]: entry for entry in entries}
    return [
        entry
        for entry in latest_by_name.values()
        if entry["status"] == STATUS_FAILED and entry["at"] > acknowledged_until
    ]


def get_overview() -> dict:
    """Letzte Ordner-Importe und offene Fehlschläge, jeweils neueste zuerst."""
    with _lock:
        entries = _read_json(LOG_PATH, [])
        acknowledged_until = _read_json(ACK_PATH, {}).get("until", "")
    open_failures = _find_open_failures(entries, acknowledged_until)
    return {
        "recent": entries[::-1][:MAX_RECENT],
        "open_failures": sorted(open_failures, key=lambda entry: entry["at"], reverse=True),
    }


def acknowledge(until: str) -> None:
    """Bestätigt alle Fehlschläge bis einschließlich `until` (Zeitstempel des neuesten angezeigten
    Eintrags) – ein erst danach eingetroffener Fehler bleibt so sichtbar."""
    with _lock:
        _write_json(ACK_PATH, {"until": until})
