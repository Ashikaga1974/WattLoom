"""
Wärmt den Analytics-Cache (backend/cache.py) im Hintergrund vor: einmal beim Start und erneut
nach jedem invalidate() (Import, Löschen, Reset, Demo-Umschaltung).

Hintergrund: best_by_distance, heatmap und zone_distribution scannen ohne Jahresfilter alle
Trackpunkte (~2,6–3,3 s mit echten Daten, wächst linear mit jedem Trainingsjahr). Ohne Warmup
zahlt genau der erste Seitenaufruf nach Start/Import diese Zeit.

Bewusst ein einzelner Daemon-Thread mit „Single-Flight + Rerun-Flag“ statt Thread pro Auslöser:
ein ZIP-Import ruft invalidate() mehrfach kurz hintereinander auf – parallele Warmups würden
nur dieselben Full-Scans mehrfach gegen SQLite laufen lassen. Trifft ein invalidate() während
eines laufenden Warmups ein, läuft danach genau ein weiterer Durchlauf (dessen Ergebnisse der
Generationszähler in cache.py ohnehin nicht mehr speichern würde, falls er veraltet ist).

Standardmäßig inaktiv: nur der App-Lifespan (backend/main.py) schaltet ihn per enable() ein.
Tests, die invalidate() aufrufen, starten so keine Hintergrund-Threads gegen ihre Fixture-DB.
"""
import logging
import threading
import time
from datetime import date
from typing import Callable

from backend import cache

logger = logging.getLogger(__name__)

_lock = threading.Lock()
_is_enabled = False
_is_running = False
_has_pending_rerun = False


def _warmup_tasks() -> list[tuple[str, Callable[[], object]]]:
    """Liefert (Name, Aufruf) für alle vorzuwärmenden Varianten – in der Reihenfolge, in der sie
    am wahrscheinlichsten zuerst angefragt werden. Parameter entsprechen den Frontend-Defaults
    (HeatmapPage: simplify=20 ohne Jahr; ZoneDistributionPage: aktuelles Jahr, optional alle)."""
    # Spät importiert: vermeidet Import-Zyklen und hält das Modul leichtgewichtig für Tests
    from backend.api.analytics.best_by_distance import best_by_distance
    from backend.api.analytics.zone_distribution import zone_distribution
    from backend.api.heatmap import get_heatmap

    current_year = date.today().year
    return [
        ("zone_distribution:current_year", lambda: zone_distribution(year=current_year)),
        ("best_by_distance", best_by_distance),
        ("heatmap:all", lambda: get_heatmap(simplify=20, year=None)),
        ("zone_distribution:all", lambda: zone_distribution(year=None)),
    ]


def warm_now() -> None:
    """Berechnet alle Warmup-Varianten synchron. Ein fehlschlagender Task bricht die übrigen nicht ab."""
    for name, task in _warmup_tasks():
        started = time.perf_counter()
        try:
            task()
        except Exception:
            logger.exception("Cache-Warmup '%s' fehlgeschlagen", name)
            continue
        logger.info("Cache-Warmup '%s': %.2f s", name, time.perf_counter() - started)


def _run_loop() -> None:
    """Thread-Körper: wärmt vor und wiederholt genau einmal, falls währenddessen erneut angefordert."""
    global _is_running, _has_pending_rerun
    while True:
        warm_now()
        with _lock:
            if not _has_pending_rerun:
                _is_running = False
                return
            _has_pending_rerun = False


def schedule() -> None:
    """Fordert einen Warmup im Hintergrund an. No-op, solange nicht per enable() aktiviert.
    Läuft bereits einer, wird nur ein Folgedurchlauf vorgemerkt."""
    global _is_running, _has_pending_rerun
    with _lock:
        if not _is_enabled:
            return
        if _is_running:
            _has_pending_rerun = True
            return
        _is_running = True

    threading.Thread(target=_run_loop, name="cache-warmup", daemon=True).start()


def enable() -> None:
    """Aktiviert den Warmup, hängt ihn an cache.invalidate() und startet den ersten Durchlauf."""
    global _is_enabled
    with _lock:
        _is_enabled = True
    cache.add_invalidate_listener(schedule)
    schedule()


def disable() -> None:
    """Deaktiviert weitere Warmups (ein laufender Durchlauf endet regulär)."""
    global _is_enabled, _has_pending_rerun
    with _lock:
        _is_enabled = False
        _has_pending_rerun = False
    cache.remove_invalidate_listener(schedule)
