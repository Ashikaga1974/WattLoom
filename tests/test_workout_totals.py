"""
Tests dafür, dass Gesamtwerte (Dashboard, Jahresrückblick, Zeitraumvergleich) Workouts
mitliefern, die reinen Radwerte dabei aber unverändert bleiben.
"""
from contextlib import contextmanager
from datetime import date, timedelta

import pytest

import backend.api.activities as activities
import backend.api.analytics.overview as overview
import backend.api.analytics.period_comparison as period
import backend.api.analytics.pmc as pmc


@pytest.fixture
def training_db(db, monkeypatch):
    @contextmanager
    def fake_db_connection():
        yield db
    # pmc öffnet für die Fitness (CTL) eine eigene Verbindung – ungepatcht läse der Test die echte DB
    for module in (activities, overview, period, pmc):
        monkeypatch.setattr(module, "db_connection", fake_db_connection)
    return db


def _add_ride(conn, id, start, moving_time_s=3600):
    conn.execute(
        """INSERT INTO activities (id, name, activity_type, sport_type, start_date, start_date_local,
                                   distance_m, moving_time_s, elevation_gain_m)
           VALUES (?, 'Ride', 'ride', 'ride', ?, ?, 20000, ?, 100)""",
        (id, start, start, moving_time_s),
    )


def _add_workout(conn, id, start, moving_time_s=1800):
    conn.execute(
        "INSERT INTO other_activities (id, sport_type, start_date_local, moving_time_s) VALUES (?, 'cardio', ?, ?)",
        (id, start, moving_time_s),
    )


def test_stats_count_workouts_separately(training_db):
    _add_ride(training_db, 1, "2026-05-01T08:00:00")
    _add_workout(training_db, 1, "2026-01-01T00:00:00")
    _add_workout(training_db, 2, "2026-12-31T23:59:59")
    _add_workout(training_db, 3, "2025-12-31T23:59:59")

    stats = activities.overall_stats(year=2026)
    assert (stats["total_rides"], stats["total_moving_s"]) == (1, 3600)
    assert (stats["total_workouts"], stats["workout_moving_s"]) == (2, 3600)
    assert activities.overall_stats(year=None)["total_workouts"] == 3


def test_stats_without_workouts_return_zero(training_db):
    stats = activities.overall_stats(year=None)
    assert (stats["total_workouts"], stats["workout_moving_s"]) == (0, 0)


def test_wrapped_reports_workout_hours_next_to_ride_hours(training_db):
    _add_ride(training_db, 1, "2026-05-01T08:00:00")
    _add_workout(training_db, 1, "2026-05-02T08:00:00", moving_time_s=5400)

    totals = overview.get_wrapped(year=2026, tz_offset=0)["totals"]
    assert (totals["rides"], totals["moving_hours"]) == (1, 1.0)
    assert (totals["workouts"], totals["workout_hours"]) == (1, 1.5)


def test_period_comparison_includes_last_day_and_excludes_older_workouts(training_db):
    today = date.today()
    _add_workout(training_db, 1, f"{today}T23:00:00")
    _add_workout(training_db, 2, f"{today - timedelta(days=200)}T08:00:00")

    current = period.period_comparison(days=90, baseline="last_year")["current"]
    assert (current["workouts"], current["workout_hours"], current["rides"]) == (1, 0.5, 0)
