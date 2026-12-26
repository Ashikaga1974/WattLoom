"""Tests für den Bike-Import aus dem Strava-ZIP (backend/importer/import_csv.py)."""
import io
import zipfile
from contextlib import contextmanager

import pytest

from backend.importer import import_csv


@pytest.fixture
def import_bikes_csv(db, monkeypatch):
    @contextmanager
    def fake_db_connection():
        yield db
    monkeypatch.setattr(import_csv, "db_connection", fake_db_connection)

    def run(*rows):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as zf:
            zf.writestr("bikes.csv", "\n".join(["Bike Name,Bike Brand,Bike Model", *rows]))
        with zipfile.ZipFile(buffer) as zf:
            return import_csv.import_bikes(zf)
    return run


def _bike(db, bike_id):
    return dict(db.execute("SELECT * FROM bikes WHERE id = ?", (bike_id,)).fetchone())


def test_new_bike_is_created_active(db, import_bikes_csv):
    assert import_bikes_csv("City Bike,Stevens,X1") == {"City Bike": "city_bike"}
    bike = _bike(db, "city_bike")
    assert (bike["name"], bike["brand"], bike["retired"]) == ("City Bike", "Stevens", 0)


def test_reimport_keeps_name_image_and_status(db, import_bikes_csv):
    import_bikes_csv("City Bike,Stevens,X1")
    db.execute("UPDATE bikes SET name = 'Stadtrad', image_filename = 'foto.jpg', retired = 1 WHERE id = 'city_bike'")
    db.commit()

    assert import_bikes_csv("City Bike,Stevens,X2") == {"City Bike": "city_bike"}

    bike = _bike(db, "city_bike")
    assert (bike["name"], bike["image_filename"], bike["retired"]) == ("Stadtrad", "foto.jpg", 1)
    assert bike["model"] == "X2"
