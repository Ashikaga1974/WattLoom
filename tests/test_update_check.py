"""Tests für die Update-Prüfung (backend/update_check.py). Kein Test greift auf das Netz zu."""
import io
import json
import sqlite3
from contextlib import closing
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from backend import database, demo_mode, update_check
from backend.api import system


@pytest.fixture
def github(tmp_path, monkeypatch):
    """Leere Test-DB plus GitHub-Attrappe: `tag` steuert die Antwort, `calls` zählt die Anfragen."""
    db_path = tmp_path / "test.db"
    with closing(sqlite3.connect(db_path)) as conn:
        conn.execute("CREATE TABLE config (key TEXT PRIMARY KEY, value TEXT)")
        conn.commit()
    monkeypatch.setattr(demo_mode, "DB_PATH", db_path)
    monkeypatch.setattr(demo_mode, "_is_active", False)

    class Github:
        tag = "v1.5.0"
        calls = 0
        now = 1_800_000_000.0

        def set_config(self, key, value):
            with closing(sqlite3.connect(db_path)) as conn:
                conn.execute("INSERT OR REPLACE INTO config VALUES (?, ?)", (key, value))
                conn.commit()

    fake = Github()

    def urlopen(_request, **_kwargs):
        fake.calls += 1
        if fake.tag is None:
            raise OSError("offline")
        return io.BytesIO(json.dumps({"tag_name": fake.tag}).encode())

    monkeypatch.setattr(update_check.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(update_check.time, "time", lambda: fake.now)
    return fake


@pytest.mark.parametrize("text, expected", [
    ("1.4.2", (1, 4, 2)), ("v1.10.0", (1, 10, 0)), ("1.4", None), ("v2.0.0-beta1", None), ("", None),
])
def test_parse_version(text, expected):
    assert update_check.parse_version(text) == expected


@pytest.mark.parametrize("current, tag, expected", [
    ("1.4.2", "v1.5.0", True), ("1.9.0", "v1.10.0", True), ("1.5.0", "v1.5.0", False), ("1.6.0", "v1.5.0", False),
])
def test_update_available(github, current, tag, expected):
    github.tag = tag
    status = update_check.get_status(current)
    assert status["update_available"] is expected
    assert (status["url"] is not None) is expected


def test_asks_github_once_per_day(github):
    update_check.get_status("1.4.2")
    github.now += 23 * 3600
    assert update_check.get_status("1.4.2")["update_available"]
    assert github.calls == 1
    github.now += 2 * 3600
    update_check.get_status("1.4.2")
    assert github.calls == 2


def test_hint_disappears_after_update_without_new_request(github):
    assert update_check.get_status("1.4.2")["update_available"]
    assert not update_check.get_status("1.5.0")["update_available"]
    assert github.calls == 1


def test_offline_is_silent_and_retried_after_an_hour(github):
    github.tag = None
    assert update_check.get_status("1.4.2")["latest"] is None
    update_check.get_status("1.4.2")
    assert github.calls == 1
    github.now += 3601
    github.tag = "v1.5.0"
    assert update_check.get_status("1.4.2")["update_available"]


def test_failure_keeps_last_known_version(github):
    update_check.get_status("1.4.2")
    github.now += 25 * 3600
    github.tag = None
    assert update_check.get_status("1.4.2")["latest"] == "1.5.0"


def test_clock_set_back_triggers_new_check(github):
    update_check.get_status("1.4.2")
    github.now -= 3600
    update_check.get_status("1.4.2")
    assert github.calls == 2


def test_broken_state_is_ignored(github):
    github.set_config("update_check_state", "{kaputt")
    assert update_check.get_status("1.4.2")["update_available"]


def test_disabled_sends_no_request_but_manual_check_works(github):
    github.set_config("update_check_enabled", "0")
    assert not update_check.get_status("1.4.2")["update_available"]
    assert github.calls == 0
    assert update_check.check_now("1.4.2")["update_available"]


def test_demo_mode_sends_no_request(github, monkeypatch):
    monkeypatch.setattr(demo_mode, "_is_active", True)
    assert not update_check.get_status("1.4.2")["update_available"]
    assert github.calls == 0


def test_locked_db_does_not_break_the_check(github, monkeypatch):
    real_connection = update_check.db_connection
    calls = []

    def connection():
        calls.append(1)
        if len(calls) > 1:
            raise sqlite3.OperationalError("database is locked")
        return real_connection()

    monkeypatch.setattr(update_check, "db_connection", connection)
    assert update_check.get_status("1.4.2")["update_available"]


def test_endpoints(github):
    # Bewusst ohne backend.main: dessen Import würde init_db() gegen die echte DB ausführen
    request = SimpleNamespace(app=SimpleNamespace(version="1.4.2"))
    assert system.get_update_status(request) == {
        "current": "1.4.2", "latest": "1.5.0", "update_available": True,
        "url": "https://github.com/Ashikaga1974/WattLoom/releases/tag/v1.5.0",
    }
    github.tag = None
    with pytest.raises(HTTPException) as exc:
        system.check_for_update(request)
    assert exc.value.status_code == 502
    assert exc.value.detail["code"] == "update_check_failed"


@pytest.mark.parametrize("lang", ["de", "en"])
def test_seed_matches_migration_texts(lang):
    payload = json.loads((database.SEED_DATA_DIR / f"translations_{lang}.json").read_text(encoding="utf-8"))
    for (entry_lang, ns, key), value in database._TRANSLATION_INSERTS_012.items():
        if entry_lang == lang:
            assert database._flatten_translations(payload[ns])[key] == value


def test_migration_keeps_existing_texts():
    with closing(sqlite3.connect(":memory:")) as conn:
        conn.execute("CREATE TABLE translations (lang TEXT, ns TEXT, key TEXT, value TEXT, PRIMARY KEY (lang, ns, key))")
        custom = ("de", "settings", "updateCheck.title")
        conn.execute("INSERT INTO translations VALUES (?, ?, ?, ?)", (*custom, json.dumps("Eigener Text")))
        database._migration_012_add_update_check_translations(conn)
        texts = {tuple(row[:3]): json.loads(row[3]) for row in conn.execute("SELECT * FROM translations")}
    assert texts == {**database._TRANSLATION_INSERTS_012, custom: "Eigener Text"}
