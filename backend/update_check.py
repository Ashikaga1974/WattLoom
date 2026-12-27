"""
Prüft über die GitHub-Releases, ob eine neuere WattLoom-Version verfügbar ist.
Kostenlos, kein API-Key (60 Anfragen/Stunde je IP). Übertragen wird nur die Anfrage selbst,
keine Nutzerdaten. Installiert wird bewusst nichts, die App zeigt nur einen Hinweis.
"""

import json
import logging
import re
import sqlite3
import ssl
import threading
import time
import urllib.request

import certifi

from backend import demo_mode
from backend.database import db_connection

logger = logging.getLogger(__name__)

_REPO = "Ashikaga1974/WattLoom"
# /latest lässt Entwürfe und Pre-Releases bereits aus
_LATEST_RELEASE_URL = f"https://api.github.com/repos/{_REPO}/releases/latest"
_TIMEOUT_S = 5
_CHECK_INTERVAL_S = 24 * 3600
# Nach einem Fehlschlag früher erneut, aber nicht bei jedem Seitenaufruf (Offline-Betrieb)
_RETRY_INTERVAL_S = 3600
_STATE_KEY = "update_check_state"
_VERSION_RE = re.compile(r"v?([0-9]{1,6})\.([0-9]{1,6})\.([0-9]{1,6})")

# certifi statt System-CA-Store: siehe backend/weather.py (PyInstaller-Windows-Build)
_SSL_CONTEXT = ssl.create_default_context(cafile=certifi.where())

# Mehrere gleichzeitig geöffnete Tabs sollen nur eine Anfrage auslösen
_lock = threading.Lock()


class UpdateCheckError(Exception):
    """Neueste Version konnte nicht ermittelt werden."""


def parse_version(text: str) -> tuple[int, int, int] | None:
    """Zerlegt "1.4.2" bzw. "v1.4.2" in Zahlen, damit 1.10.0 als neuer als 1.9.0 gilt.
    None bei jedem anderen Format."""
    match = _VERSION_RE.fullmatch(text)
    return tuple(int(part) for part in match.groups()) if match else None


def get_status(current: str) -> dict:
    """Liefert den Update-Status und fragt GitHub nur, wenn die letzte Prüfung zu alt ist.
    Fehler bleiben still – der zuletzt bekannte Stand gilt weiter."""
    # Die Demo-DB kennt die Einstellung der echten DB nicht – dort daher nie automatisch anfragen
    if demo_mode.is_active():
        return _build_status(current, None)
    with _lock:
        is_enabled, state = _load()
        if not is_enabled:
            return _build_status(current, None)
        if _is_due(state):
            try:
                state = _check(state)
            except UpdateCheckError as exc:
                logger.info("Update-Prüfung nicht möglich: %s", exc)
    return _build_status(current, state.get("latest"))


def check_now(current: str) -> dict:
    """Fragt GitHub sofort (Knopf in den Einstellungen), auch bei abgeschalteter Automatik.

    @raises UpdateCheckError wenn die neueste Version nicht ermittelt werden konnte
    """
    with _lock:
        _, state = _load()
        state = _check(state)
    return _build_status(current, state["latest"])


def _check(state: dict) -> dict:
    """Fragt GitHub und speichert das Ergebnis – auch einen Fehlschlag, damit die Wartezeit greift."""
    try:
        latest = _fetch_latest_version()
    except UpdateCheckError:
        _save({"checked_at": time.time(), "latest": state.get("latest"), "failed": True})
        raise
    new_state = {"checked_at": time.time(), "latest": latest, "failed": False}
    _save(new_state)
    return new_state


def _fetch_latest_version() -> str:
    request = urllib.request.Request(
        _LATEST_RELEASE_URL,
        headers={"Accept": "application/vnd.github+json", "User-Agent": "WattLoom-update-check"},
    )
    try:
        with urllib.request.urlopen(request, timeout=_TIMEOUT_S, context=_SSL_CONTEXT) as resp:
            tag = json.loads(resp.read())["tag_name"]
        version = parse_version(tag)
    except Exception as exc:
        raise UpdateCheckError(str(exc)) from exc
    if version is None:
        raise UpdateCheckError(f"Unerwarteter Release-Tag: {tag!r}")
    return ".".join(map(str, version))


def _is_due(state: dict) -> bool:
    age = time.time() - state.get("checked_at", 0)
    interval = _RETRY_INTERVAL_S if state.get("failed") else _CHECK_INTERVAL_S
    # Negatives Alter = Systemuhr wurde zurückgestellt; sonst käme die nächste Prüfung evtl. nie
    return age < 0 or age >= interval


def _build_status(current: str, latest: str | None) -> dict:
    current_version = parse_version(current)
    latest_version = parse_version(latest) if latest else None
    is_available = bool(current_version and latest_version and latest_version > current_version)
    return {
        "current": current,
        "latest": latest,
        "update_available": is_available,
        # Selbst gebaut statt aus der Antwort übernommen: der Link zeigt so immer auf das eigene Repo
        "url": f"https://github.com/{_REPO}/releases/tag/v{latest}" if is_available else None,
    }


def _load() -> tuple[bool, dict]:
    """Liest Schalter (Default: an) und letzten Prüfstand aus config."""
    with db_connection() as conn:
        rows = conn.execute(
            "SELECT key, value FROM config WHERE key IN ('update_check_enabled', ?)", (_STATE_KEY,)
        ).fetchall()
    data = {row["key"]: row["value"] for row in rows}
    try:
        state = json.loads(data.get(_STATE_KEY, "{}"))
    except ValueError:
        state = {}
    return data.get("update_check_enabled", "1") != "0", state


def _save(state: dict) -> None:
    try:
        with db_connection() as conn:
            conn.execute(
                "INSERT INTO config(key, value) VALUES(?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (_STATE_KEY, json.dumps(state)),
            )
            conn.commit()
    except sqlite3.Error as exc:
        # z.B. DB durch laufenden Import gesperrt – dann wird beim nächsten Aufruf neu geprüft
        logger.warning("Ergebnis der Update-Prüfung nicht gespeichert: %s", exc)
