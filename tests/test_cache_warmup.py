"""Tests für backend/cache_warmup.py: Hintergrund-Vorwärmen des Analytics-Caches."""
import threading

import pytest

import backend.cache as cache
import backend.cache_warmup as cache_warmup


@pytest.fixture(autouse=True)
def _reset_warmup_state():
    yield
    cache_warmup.disable()
    with cache_warmup._lock:
        cache_warmup._is_running = False
        cache_warmup._has_pending_rerun = False


def _wait_until_idle(timeout: float = 5.0) -> None:
    """Wartet, bis der Warmup-Thread fertig ist (inkl. eventueller Folgedurchläufe)."""
    for thread in threading.enumerate():
        if thread.name == "cache-warmup":
            thread.join(timeout=timeout)


def test_schedule_is_noop_while_disabled(monkeypatch):
    calls = []
    monkeypatch.setattr(cache_warmup, "_warmup_tasks", lambda: [("t", lambda: calls.append(1))])

    cache_warmup.schedule()
    cache.invalidate()
    _wait_until_idle()

    assert calls == []


def test_enable_warms_immediately_and_after_invalidate(monkeypatch):
    calls = []
    monkeypatch.setattr(cache_warmup, "_warmup_tasks", lambda: [("t", lambda: calls.append(1))])

    cache_warmup.enable()
    _wait_until_idle()
    assert calls == [1]

    cache.invalidate()
    _wait_until_idle()
    assert calls == [1, 1]


def test_schedule_while_running_triggers_exactly_one_rerun(monkeypatch):
    started = threading.Event()
    release = threading.Event()
    calls = []

    def blocking_task():
        calls.append(1)
        if len(calls) == 1:
            started.set()
            release.wait(timeout=5)

    monkeypatch.setattr(cache_warmup, "_warmup_tasks", lambda: [("t", blocking_task)])

    cache_warmup.enable()
    started.wait(timeout=5)
    # Mehrere Anforderungen während des laufenden Durchlaufs werden zu einem Folgedurchlauf
    cache_warmup.schedule()
    cache_warmup.schedule()
    cache.invalidate()
    release.set()
    _wait_until_idle()

    assert calls == [1, 1]


def test_failing_task_does_not_stop_remaining_tasks(monkeypatch):
    calls = []

    def failing():
        raise RuntimeError("boom")

    monkeypatch.setattr(
        cache_warmup, "_warmup_tasks",
        lambda: [("fails", failing), ("works", lambda: calls.append(1))],
    )

    cache_warmup.warm_now()

    assert calls == [1]


def test_real_warmup_tasks_fill_cache(monkeypatch, tmp_path):
    """Integrationsnah: die echten Tasks laufen gegen eine leere Schema-DB und legen Cache-Einträge an."""
    import sqlite3

    from backend import database, demo_mode

    db_file = tmp_path / "warmup.db"
    conn = sqlite3.connect(db_file)
    conn.row_factory = sqlite3.Row
    database.init_db(conn)
    conn.close()
    monkeypatch.setattr(demo_mode, "active_db_path", lambda: db_file)

    cache_warmup.warm_now()

    assert "best_by_distance" in cache._store
    assert "heatmap:20:None" in cache._store
    assert any(k.startswith("zone_distribution:None:") for k in cache._store)
