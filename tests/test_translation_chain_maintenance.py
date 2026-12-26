"""Tests für die nachgereichten Texte zur Kettenpflege (Seed und Migration 9)."""
import json
import sqlite3

import pytest

from backend import database


@pytest.fixture
def conn():
    connection = sqlite3.connect(":memory:")
    connection.execute("CREATE TABLE translations (lang TEXT, ns TEXT, key TEXT, value TEXT, PRIMARY KEY (lang, ns, key))")
    yield connection
    connection.close()


def _texts(conn):
    rows = conn.execute("SELECT lang, ns, key, value FROM translations")
    return {(lang, ns, key): json.loads(value) for lang, ns, key, value in rows}


def test_migration_adds_missing_texts(conn):
    database._migration_009_add_chain_maintenance_translations(conn)
    assert _texts(conn) == database._TRANSLATION_INSERTS_009


def test_migration_keeps_existing_text(conn):
    entry = ("de", "dashboard", "wear.maintenanceDue")
    conn.execute("INSERT INTO translations VALUES (?, ?, ?, ?)", (*entry, json.dumps("Eigener Text")))
    database._migration_009_add_chain_maintenance_translations(conn)
    assert _texts(conn)[entry] == "Eigener Text"


@pytest.mark.parametrize("lang", ["de", "en"])
def test_seed_contains_same_texts(lang):
    payload = json.loads((database.SEED_DATA_DIR / f"translations_{lang}.json").read_text(encoding="utf-8"))
    for (entry_lang, ns, key), value in database._TRANSLATION_INSERTS_009.items():
        if entry_lang == lang:
            assert database._flatten_translations(payload[ns])[key] == value
