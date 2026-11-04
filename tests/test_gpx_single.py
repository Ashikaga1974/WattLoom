"""
Tests für gpx_single.py: import_single_gpx().

Arbeitet mit minimalem GPX-XML als Bytes – kein echter Geräte-Export nötig.
"""
import pytest

from backend.importer.gpx_single import import_single_gpx


_GPX_NS = "http://www.topografix.com/GPX/1/1"


def _make_gpx(sport: str = "", start: str = "2024-01-15T08:00:00Z",
              name: str | None = None, points: int = 6,
              lon_step: float = 0.0002, step_s: int = 1,
              ele_start: float = 100.0, ele_step: float = 0.0) -> bytes:
    """Minimales GPX-Dokument mit fortlaufenden Trackpunkten.

    lon_step/step_s steuern die aus Haversine abgeleitete Geschwindigkeit,
    ele_step die Höhenänderung pro Punkt (für elevation_gain/loss).
    """
    from datetime import datetime, timedelta, timezone

    t0 = datetime.fromisoformat(start.replace("Z", "+00:00")).astimezone(timezone.utc)
    trkpts = []
    for i in range(points):
        lon = 12.0 + i * lon_step
        ele = ele_start + i * ele_step
        ts = (t0 + timedelta(seconds=i * step_s)).strftime("%Y-%m-%dT%H:%M:%SZ")
        trkpts.append(
            f'<trkpt lat="51.0" lon="{lon}"><ele>{ele}</ele><time>{ts}</time></trkpt>'
        )
    type_el = f"<type>{sport}</type>" if sport else ""
    name_el = f"<name>{name}</name>" if name else ""
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<gpx creator="IGPSPORT" version="1.1" xmlns="{_GPX_NS}">
  <metadata><time>{start}</time></metadata>
  <trk>{name_el}{type_el}
    <trkseg>{''.join(trkpts)}</trkseg>
  </trk>
</gpx>""".encode()


# ── Sport-Routing ─────────────────────────────────────────────────────────────

class TestSportRouting:
    def test_ride_with_bike_id_to_activities(self, db):
        result = import_single_gpx(db, _make_gpx("cycling"), bike_id="test_bike")
        assert result["is_ride"] is True
        row = db.execute(
            "SELECT bike_id FROM activities WHERE id = ?", (result["activity_id"],)
        ).fetchone()
        assert row is not None
        assert row["bike_id"] == "test_bike"

    def test_no_type_with_bike_id_treated_as_ride(self, db):
        # Ohne <type> aber mit bike_id → Radfahrt (häufigster Fall bei IGPSPORT)
        result = import_single_gpx(db, _make_gpx(""), bike_id="test_bike")
        assert result["is_ride"] is True

    def test_ride_without_bike_id_becomes_workout(self, db):
        result = import_single_gpx(db, _make_gpx("cycling"))
        assert result["is_ride"] is False
        row = db.execute(
            "SELECT id FROM other_activities WHERE id = ?", (result["activity_id"],)
        ).fetchone()
        assert row is not None

    def test_running_to_other_activities(self, db):
        result = import_single_gpx(db, _make_gpx("running"))
        assert result["is_ride"] is False
        row = db.execute(
            "SELECT sport_type FROM other_activities WHERE id = ?", (result["activity_id"],)
        ).fetchone()
        assert row["sport_type"] == "running"


# ── Gespeicherte Felder ───────────────────────────────────────────────────────

class TestStoredFields:
    def test_activity_id_is_negative(self, db):
        result = import_single_gpx(db, _make_gpx("cycling"), bike_id="test_bike")
        assert result["activity_id"] < 0

    def test_has_track_set_for_ride(self, db):
        result = import_single_gpx(db, _make_gpx("cycling"), bike_id="test_bike")
        row = db.execute(
            "SELECT has_track FROM activities WHERE id = ?", (result["activity_id"],)
        ).fetchone()
        assert row["has_track"] == 1

    def test_max_speed_derived_from_track(self, db):
        # max_speed_ms wird aus den geglätteten per-Punkt-Geschwindigkeiten abgeleitet,
        # da GPX keine eigene Höchstgeschwindigkeit liefert.
        result = import_single_gpx(db, _make_gpx("cycling"), bike_id="test_bike")
        row = db.execute(
            "SELECT max_speed_ms, avg_speed_ms FROM activities WHERE id = ?",
            (result["activity_id"],),
        ).fetchone()
        assert row["max_speed_ms"] is not None
        assert row["max_speed_ms"] > 0
        # Höchstgeschwindigkeit darf nicht unter dem Schnitt liegen
        # (konstante Testfahrt → gleich bis auf Float-Rundung)
        assert row["max_speed_ms"] >= row["avg_speed_ms"] * 0.99

    def test_elevation_gain_and_loss(self, db):
        # Erst steigend (ele_step=5), damit elevation_gain > 0 entsteht
        result = import_single_gpx(
            db, _make_gpx("cycling", ele_step=5.0), bike_id="test_bike"
        )
        row = db.execute(
            "SELECT elevation_gain_m, elevation_loss_m FROM activities WHERE id = ?",
            (result["activity_id"],),
        ).fetchone()
        assert row["elevation_gain_m"] is not None
        assert row["elevation_gain_m"] > 0

    def test_distance_stored_for_ride(self, db):
        result = import_single_gpx(db, _make_gpx("cycling"), bike_id="test_bike")
        row = db.execute(
            "SELECT distance_m FROM activities WHERE id = ?", (result["activity_id"],)
        ).fetchone()
        assert row["distance_m"] is not None
        assert row["distance_m"] > 0

    def test_explicit_name_keeps_device_suffix(self, db):
        # Echter Track-Titel bleibt erhalten, Gerätename wird in Klammern angehängt
        result = import_single_gpx(
            db, _make_gpx("cycling", name="Feierabendrunde"), bike_id="test_bike"
        )
        assert result["name"] == "Feierabendrunde (IGPSPORT)"

    def test_composed_name_has_device_suffix(self, db):
        # Ohne Track-Titel: komponierter Name trägt den Gerätenamen in Klammern
        result = import_single_gpx(db, _make_gpx("cycling"), bike_id="test_bike")
        assert result["name"].endswith("(IGPSPORT)")
        assert result["name"].startswith("Radfahrt")


# ── Duplikat-Erkennung ────────────────────────────────────────────────────────

class TestDuplicateDetection:
    def test_duplicate_ride_raises(self, db):
        start = "2024-02-10T10:00:00Z"
        import_single_gpx(db, _make_gpx("cycling", start), bike_id="test_bike")
        with pytest.raises(ValueError, match="bereits importiert"):
            import_single_gpx(db, _make_gpx("cycling", start), bike_id="test_bike")

    def test_different_timestamps_both_imported(self, db):
        import_single_gpx(db, _make_gpx("cycling", "2024-02-10T10:00:00Z"), bike_id="test_bike")
        import_single_gpx(db, _make_gpx("cycling", "2024-02-10T11:00:00Z"), bike_id="test_bike")
        count = db.execute("SELECT COUNT(*) FROM activities").fetchone()[0]
        assert count == 2


# ── Fehlerbehandlung ──────────────────────────────────────────────────────────

class TestErrorHandling:
    def test_missing_start_time_raises(self, db):
        invalid = f"""<?xml version="1.0"?>
<gpx xmlns="{_GPX_NS}"><trk><trkseg></trkseg></trk></gpx>""".encode()
        with pytest.raises(ValueError, match="Startzeit"):
            import_single_gpx(db, invalid)
