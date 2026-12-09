"""
Minimaler In-Prozess-Cache für teure, rein DB-abgeleitete Analytics-Antworten
(aktuell best_by_distance, heatmap und zone_distribution – alle laden ohne Cache bei
jedem Request alle Trackpunkte neu).

Bewusst kein TTL: die einzige Quelle für Änderungen ist ein Import/Reset, und
genau dort wird explizit invalidate() aufgerufen (siehe backend/api/importer.py) –
ein zeitbasiertes Verfallen würde nur unnötig recht früh Falsch-Negative
(vermeidbare Neuberechnung) oder Falsch-Positive (veraltete Anzeige) riskieren.
Prozesslokal und nicht auf Disk persistiert: WattLoom läuft als einzelner
Dauerprozess (Uvicorn/PyInstaller-Build), ein Neustart berechnet ohnehin neu.

Threadsicher, weil neben den Request-Threads auch der Hintergrund-Warmup
(backend/cache_warmup.py) schreibt:
- Pro Schlüssel ein Lock: ein Request, der auf einen gerade vorgewärmten Schlüssel
  trifft, wartet auf dieses Ergebnis, statt dieselbe Berechnung parallel zu starten.
- Generationszähler: invalidate() erhöht ihn. Eine Berechnung, die vor einem
  invalidate() begonnen hat, wird danach nicht mehr gespeichert – sonst könnte ein
  Warmup mit altem Datenstand den Cache direkt nach einem Import wieder veralten lassen.
"""
import threading
from typing import Callable

_store: dict[str, object] = {}
_key_locks: dict[str, threading.Lock] = {}
_state_lock = threading.Lock()
_generation = 0
_invalidate_listeners: list[Callable[[], None]] = []


def _lock_for(key: str) -> threading.Lock:
    """Liefert das Lock zu `key` und legt es bei Bedarf an (Anzahl Schlüssel ist klein und begrenzt)."""
    with _state_lock:
        lock = _key_locks.get(key)
        if lock is None:
            lock = _key_locks[key] = threading.Lock()
        return lock


def get_or_set(key: str, compute):
    """Liefert den gecachten Wert zu `key`, berechnet ihn sonst per `compute()` und speichert ihn.

    Das Ergebnis wird nur gespeichert, wenn zwischen Start und Ende der Berechnung kein
    invalidate() lief – zurückgegeben wird es in jedem Fall."""
    if key in _store:
        return _store[key]

    with _lock_for(key):
        if key in _store:
            return _store[key]
        generation_at_start = _generation
        value = compute()
        with _state_lock:
            if _generation == generation_at_start:
                _store[key] = value
        return value


def invalidate(prefix: str = "") -> None:
    """Verwirft gecachte Einträge. Ohne prefix: alles. Mit prefix: nur Keys, die damit beginnen
    (z.B. 'heatmap:' für alle Heatmap-Varianten, aber nicht 'best_by_distance').
    Benachrichtigt danach registrierte Listener (z.B. den Warmup)."""
    global _generation
    with _state_lock:
        # Generation auch bei Prefix-Invalidierung erhöhen: laufende Berechnungen anderer
        # Schlüssel verwerfen ist harmlos (nur Neuberechnung), veraltete Werte wären es nicht.
        _generation += 1
        if not prefix:
            _store.clear()
        else:
            for key in [k for k in _store if k.startswith(prefix)]:
                del _store[key]
        listeners = list(_invalidate_listeners)

    for listener in listeners:
        listener()


def add_invalidate_listener(listener: Callable[[], None]) -> None:
    """Registriert einen Callback, der nach jedem invalidate() aufgerufen wird (idempotent)."""
    with _state_lock:
        if listener not in _invalidate_listeners:
            _invalidate_listeners.append(listener)


def remove_invalidate_listener(listener: Callable[[], None]) -> None:
    """Entfernt einen per add_invalidate_listener() registrierten Callback (no-op, wenn unbekannt)."""
    with _state_lock:
        if listener in _invalidate_listeners:
            _invalidate_listeners.remove(listener)
