"""
Test für backend/api/activities.py: delete_other_activity() löscht genau eine Workout-Einheit.
"""
from contextlib import contextmanager

import pytest
from fastapi import HTTPException

import backend.api.activities as activities
from backend.api.activities import delete_other_activity


@pytest.fixture
def workout_db(db, monkeypatch):
    @contextmanager
    def fake_db_connection():
        yield db
    monkeypatch.setattr(activities, "db_connection", fake_db_connection)
    # Einzelimporte (FIT/TCX/GPX) tragen negative IDs, Strava-Einheiten positive
    db.executemany(
        "INSERT INTO other_activities (id, sport_type, start_date_local) VALUES (?, ?, ?)",
        [(-5, "strength_training", "2026-05-01T08:00:00"), (7, "cardio", "2026-05-02T08:00:00")],
    )
    db.commit()
    return db


@pytest.mark.parametrize("workout_id, remaining", [(-5, 7), (7, -5)])
def test_deletes_only_the_given_workout(workout_db, workout_id, remaining):
    assert delete_other_activity(workout_id) == {"ok": True, "deleted_id": workout_id}
    workout_db.rollback()  # ohne commit() im Endpunkt käme die Zeile hier zurück
    assert [r["id"] for r in workout_db.execute("SELECT id FROM other_activities")] == [remaining]


def test_unknown_workout_returns_404_and_keeps_rides(workout_db):
    workout_db.execute(
        "INSERT INTO activities (id, name, activity_type, start_date_local) "
        "VALUES (1, 'Ride', 'ride', '2026-05-01T08:00:00')"
    )
    workout_db.commit()
    with pytest.raises(HTTPException) as exc:
        delete_other_activity(1)
    assert exc.value.status_code == 404
    assert workout_db.execute("SELECT COUNT(*) FROM activities").fetchone()[0] == 1
