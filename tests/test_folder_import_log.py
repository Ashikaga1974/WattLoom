"""Tests für das Protokoll der Ordner-Importe (Datei, API, Texte)."""
import json

import pytest
from fastapi import HTTPException

from backend import database, demo_mode, folder_import_log as log
from backend.api import importer
from backend.importer.errors import DuplicateActivityError


@pytest.fixture(autouse=True)
def log_files(tmp_path, monkeypatch):
    monkeypatch.setattr(log, "LOG_PATH", tmp_path / "log.json")
    monkeypatch.setattr(log, "ACK_PATH", tmp_path / "ack.json")
    monkeypatch.setattr(demo_mode, "_is_active", False)


def _names(entries):
    return [entry["filename"] for entry in entries]


def test_empty_without_files():
    assert log.get_overview() == {"recent": [], "open_failures": []}


def test_newest_entries_first():
    log.record("a.fit", log.STATUS_IMPORTED, activity_id=-1, is_ride=True)
    log.record("b.fit", log.STATUS_FAILED, "kaputt")
    overview = log.get_overview()
    assert _names(overview["recent"]) == ["b.fit", "a.fit"]
    assert _names(overview["open_failures"]) == ["b.fit"]


def test_later_success_resolves_failure():
    log.record("a.fit", log.STATUS_FAILED)
    log.record("a.fit", log.STATUS_DUPLICATE)
    assert log.get_overview()["open_failures"] == []


def test_acknowledge_keeps_newer_failures():
    log.record("a.fit", log.STATUS_FAILED)
    seen = log.get_overview()["open_failures"][0]["at"]
    log.record("b.fit", log.STATUS_FAILED)
    log.acknowledge(seen)
    overview = log.get_overview()
    assert _names(overview["open_failures"]) == ["b.fit"]
    assert len(overview["recent"]) == 2


def test_failure_stays_open_beyond_recent_entries():
    log.record("bad.fit", log.STATUS_FAILED)
    for i in range(log.MAX_RECENT):
        log.record(f"{i}.fit", log.STATUS_IMPORTED)
    overview = log.get_overview()
    assert "bad.fit" not in _names(overview["recent"])
    assert _names(overview["open_failures"]) == ["bad.fit"]


def test_log_is_capped(monkeypatch):
    monkeypatch.setattr(log, "MAX_ENTRIES", 3)
    for i in range(5):
        log.record(f"{i}.fit", log.STATUS_IMPORTED)
    assert _names(json.loads(log.LOG_PATH.read_text())) == ["2.fit", "3.fit", "4.fit"]


def test_corrupt_file_is_ignored_and_replaced():
    log.LOG_PATH.write_text("{kaputt")
    assert log.get_overview()["recent"] == []
    log.record("a.fit", log.STATUS_IMPORTED)
    assert _names(log.get_overview()["recent"]) == ["a.fit"]


def test_write_error_does_not_raise(monkeypatch):
    def _fail(*_args):
        raise PermissionError("locked")

    monkeypatch.setattr(log, "_write_json", _fail)
    log.record("a.fit", log.STATUS_IMPORTED)


def test_api_is_empty_and_locked_in_demo_mode(monkeypatch):
    log.record("a.fit", log.STATUS_FAILED)
    assert _names(importer.get_folder_log()["open_failures"]) == ["a.fit"]
    monkeypatch.setattr(demo_mode, "_is_active", True)
    assert importer.get_folder_log() == {"recent": [], "open_failures": []}
    with pytest.raises(HTTPException):
        importer._reject_in_demo_mode()


def test_duplicate_gets_own_error_code():
    exc = importer._single_import_error(DuplicateActivityError(-5, "2026-12-30T09:50:56", is_ride=False))
    assert exc.status_code == 400
    assert exc.detail == {
        "code": "already_imported",
        "message": "Aktivität vom 2026-12-30 09:50 UTC bereits importiert (ID -5)",
        "activity_id": -5,
        "is_ride": False,
    }
    assert importer._single_import_error(ValueError("x")).detail == {"code": "import_failed", "message": "x"}


@pytest.mark.parametrize("lang", ["de", "en"])
def test_seed_contains_migration_texts(lang):
    payload = json.loads((database.SEED_DATA_DIR / f"translations_{lang}.json").read_text(encoding="utf-8"))
    for (entry_lang, ns, key), value in database._TRANSLATION_INSERTS_013.items():
        if entry_lang == lang:
            assert database._flatten_translations(payload[ns])[key] == value
