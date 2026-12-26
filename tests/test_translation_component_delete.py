"""Tests für die Texte der Lösch-Rückfrage bei Komponenten (Seed und Migration 11)."""
import json
import sqlite3

import pytest

from backend import database


def test_migration_adds_texts_and_keeps_existing():
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE translations (lang TEXT, ns TEXT, key TEXT, value TEXT, PRIMARY KEY (lang, ns, key))")
    custom = ("de", "bikes", "componentRow.confirmDeleteYes")
    conn.execute("INSERT INTO translations VALUES (?, ?, ?, ?)", (*custom, json.dumps("Eigener Text")))
    database._migration_011_add_component_delete_confirmation(conn)
    rows = conn.execute("SELECT lang, ns, key, value FROM translations")
    texts = {(lang, ns, key): json.loads(value) for lang, ns, key, value in rows}
    assert texts == {**database._TRANSLATION_INSERTS_011, custom: "Eigener Text"}
    conn.close()


@pytest.mark.parametrize("lang", ["de", "en"])
def test_seed_contains_same_texts(lang):
    payload = json.loads((database.SEED_DATA_DIR / f"translations_{lang}.json").read_text(encoding="utf-8"))
    for (entry_lang, ns, key), value in database._TRANSLATION_INSERTS_011.items():
        if entry_lang == lang:
            assert database._flatten_translations(payload[ns])[key] == value
