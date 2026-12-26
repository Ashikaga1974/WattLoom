"""Tests für die Korrektur überholter Texte (Seed und Migration 10)."""
import json
import sqlite3

import pytest

from backend import database

REMOVED_KEYS = ("import.confirmTextBeforeStrong", "import.confirmTextStrong", "import.confirmTextAfterStrong")


@pytest.fixture
def conn():
    connection = sqlite3.connect(":memory:")
    connection.execute("CREATE TABLE translations (lang TEXT, ns TEXT, key TEXT, value TEXT, PRIMARY KEY (lang, ns, key))")
    for (lang, ns, key), (old, _) in database._TRANSLATION_UPDATES_010.items():
        connection.execute("INSERT INTO translations VALUES (?, ?, ?, ?)", (lang, ns, key, json.dumps(old)))
    yield connection
    connection.close()


def _texts(conn):
    rows = conn.execute("SELECT lang, ns, key, value FROM translations")
    return {(lang, ns, key): json.loads(value) for lang, ns, key, value in rows}


def test_migration_replaces_old_texts(conn):
    database._migration_010_correct_outdated_texts(conn)
    assert _texts(conn) == {entry: new for entry, (_, new) in database._TRANSLATION_UPDATES_010.items()}


def test_migration_keeps_customized_text(conn):
    conn.execute("UPDATE translations SET value = ? WHERE lang = 'de' AND key = 'reset.subtitle'", (json.dumps("Eigener Text"),))
    database._migration_010_correct_outdated_texts(conn)
    assert _texts(conn)[("de", "settings", "reset.subtitle")] == "Eigener Text"


def test_migration_removes_reset_recommendation(conn):
    for key in REMOVED_KEYS:
        conn.execute("INSERT INTO translations VALUES ('de', 'settings', ?, '\"x\"')", (key,))
    database._migration_010_correct_outdated_texts(conn)
    assert not {key for _, _, key in _texts(conn)} & set(REMOVED_KEYS)


@pytest.mark.parametrize("lang", ["de", "en"])
def test_seed_matches_migration(lang):
    payload = json.loads((database.SEED_DATA_DIR / f"translations_{lang}.json").read_text(encoding="utf-8"))
    for (entry_lang, ns, key), (_, new) in database._TRANSLATION_UPDATES_010.items():
        if entry_lang == lang:
            assert database._flatten_translations(payload[ns])[key] == new
    assert not set(REMOVED_KEYS) & set(database._flatten_translations(payload["settings"]))
