"""
SQLite-Schema für WattLoom.
Alle Tabellen werden hier angelegt; keine Migrations-Library – simples CREATE IF NOT EXISTS.
"""

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Generator

from backend import demo_mode
from backend.paths import DB_PATH, RESOURCE_DIR, ensure_data_dirs

ensure_data_dirs()

SEED_DATA_DIR = RESOURCE_DIR / "backend" / "seed_data"


@contextmanager
def db_connection(db_path: Path | None = None) -> Generator[sqlite3.Connection, None, None]:
    """Verbindung zur aktiven DB (im Demo-Modus die Demo-DB) oder zu db_path, falls angegeben."""
    conn = sqlite3.connect(db_path or demo_mode.active_db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        yield conn
    finally:
        conn.close()


def init_db(conn: sqlite3.Connection | None = None) -> None:
    if conn is None:
        # Ohne conn immer die echte DB – auch im Demo-Modus muss sie beim Start migriert werden
        with db_connection(DB_PATH) as c:
            init_db(c)
        return

    if True:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS activities (
                id                  INTEGER PRIMARY KEY,  -- Strava Activity-ID
                name                TEXT,
                activity_type       TEXT,
                sport_type          TEXT,
                start_date          TEXT,                 -- ISO8601
                start_date_local    TEXT,
                timezone            TEXT,
                distance_m          REAL,
                moving_time_s       INTEGER,
                elapsed_time_s      INTEGER,
                elevation_gain_m    REAL,
                elevation_loss_m    REAL,
                avg_speed_ms        REAL,
                max_speed_ms        REAL,
                avg_hr              REAL,
                max_hr              INTEGER,
                avg_power_w         REAL,
                max_power_w         INTEGER,
                avg_cadence         REAL,
                avg_temp_c          REAL,
                calories            REAL,
                bike_id             TEXT,
                commute             INTEGER,              -- 0/1
                trainer             INTEGER,
                manual              INTEGER,
                track_file          TEXT,                 -- relativer Pfad in ZIP
                has_track           INTEGER DEFAULT 0,
                imported_at         TEXT,                 -- ISO8601
                smart_device        TEXT                  -- "Amazfit", "Cyplus", "Unbekannt"
            );

            CREATE TABLE IF NOT EXISTS track_points (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                activity_id INTEGER NOT NULL REFERENCES activities(id),
                timestamp   TEXT,
                lat         REAL,
                lon         REAL,
                altitude_m  REAL,
                distance_m  REAL,
                speed_ms    REAL,
                hr          INTEGER,
                power_w     INTEGER,
                cadence     INTEGER,
                temp_c      REAL,
                grade_pct   REAL
            );
            CREATE INDEX IF NOT EXISTS idx_tp_activity ON track_points(activity_id);

            CREATE TABLE IF NOT EXISTS laps (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                activity_id     INTEGER NOT NULL REFERENCES activities(id),
                lap_number      INTEGER,
                start_time      TEXT,
                total_time_s    REAL,
                distance_m      REAL,
                avg_speed_ms    REAL,
                max_speed_ms    REAL,
                avg_hr          REAL,
                max_hr          INTEGER,
                avg_power_w     REAL,
                max_power_w     INTEGER,
                avg_cadence     REAL,
                max_cadence     INTEGER,
                elevation_gain_m REAL
            );
            CREATE INDEX IF NOT EXISTS idx_laps_activity ON laps(activity_id);

            CREATE TABLE IF NOT EXISTS segment_efforts (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                activity_id     INTEGER NOT NULL REFERENCES activities(id),
                name            TEXT,
                start_time      TEXT,
                elapsed_time_s  REAL,
                distance_m      REAL,
                avg_speed_ms    REAL,
                max_speed_ms    REAL,
                avg_hr          REAL,
                max_hr          INTEGER,
                avg_power_w     REAL,
                max_power_w     INTEGER,
                avg_cadence     REAL,
                total_ascent_m  REAL,
                rank            INTEGER,
                pr_rank         INTEGER,
                uuid            TEXT,
                start_lat       REAL,
                start_lon       REAL,
                end_lat         REAL,
                end_lon         REAL
            );
            CREATE INDEX IF NOT EXISTS idx_seg_activity ON segment_efforts(activity_id);

            CREATE TABLE IF NOT EXISTS bikes (
                id              TEXT PRIMARY KEY,         -- Strava Gear-ID (z.B. "b12345")
                name            TEXT,
                brand           TEXT,
                model           TEXT,
                description     TEXT,
                distance_m      REAL,
                retired         INTEGER DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS bike_components (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                bike_id         TEXT REFERENCES bikes(id),
                type            TEXT,
                model           TEXT,
                description     TEXT,
                distance_m      REAL,
                added_at        TEXT,
                retired_at      TEXT
            );

            CREATE TABLE IF NOT EXISTS media (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                activity_id INTEGER REFERENCES activities(id),
                filename    TEXT,
                taken_at    TEXT,
                lat         REAL,
                lon         REAL
            );

            CREATE TABLE IF NOT EXISTS other_activities (
                id              INTEGER PRIMARY KEY,  -- Strava Activity-ID
                name            TEXT,
                sport_type      TEXT,
                start_date_local TEXT,               -- ISO8601
                moving_time_s   INTEGER,
                elapsed_time_s  INTEGER,
                avg_hr          REAL,
                max_hr          INTEGER,
                min_hr          INTEGER,
                avg_cadence     INTEGER,
                max_cadence     INTEGER,
                training_effect REAL,
                anaerobic_training_effect REAL,
                calories        REAL,
                imported_at     TEXT
            );

            CREATE TABLE IF NOT EXISTS config (
                key   TEXT PRIMARY KEY,
                value TEXT
            );

            -- UI-Übersetzungen (ersetzt die vormals ins Frontend gebündelten
            -- locales/{lang}/<ns>.json) – key ist ein dot-path wie i18next ihn nutzt
            -- (z.B. "zones.zoneLabel.recovery"), value der übersetzte String.
            CREATE TABLE IF NOT EXISTS translations (
                lang  TEXT NOT NULL,
                ns    TEXT NOT NULL,
                key   TEXT NOT NULL,
                value TEXT NOT NULL,
                PRIMARY KEY (lang, ns, key)
            );
        """)
        # Migrations: activities-Spalten einmalig einlesen
        cols = [r[1] for r in conn.execute("PRAGMA table_info(activities)").fetchall()]

        # Migration: Leistungsschätzung
        for col, typ in [("est_avg_power_w", "REAL"), ("est_norm_power_w", "REAL")]:
            if col not in cols:
                conn.execute(f"ALTER TABLE activities ADD COLUMN {col} {typ}")

        # Migration: smart_device-Spalte hinzufügen falls nicht vorhanden
        if "smart_device" not in cols:
            conn.execute("ALTER TABLE activities ADD COLUMN smart_device TEXT")
            conn.execute("""
                UPDATE activities SET smart_device = CASE
                    WHEN manual = 1                          THEN 'Amazfit'
                    WHEN track_file LIKE '%.fit.gz'          THEN 'Amazfit'
                    WHEN track_file LIKE '%.tcx.gz'          THEN 'Cyplus'
                    ELSE 'Unbekannt'
                END
            """)

        # Migration: Wetter-Spalten hinzufügen
        for col, typ in [
            ("weather_temp_c", "REAL"),
            ("weather_wind_ms", "REAL"),
            ("weather_wind_deg", "INTEGER"),
            ("weather_precip_mm", "REAL"),
        ]:
            if col not in cols:
                conn.execute(f"ALTER TABLE activities ADD COLUMN {col} {typ}")

        # Migration: Steigung pro Trackpunkt (FIT record.grade)
        tp_cols = [r[1] for r in conn.execute("PRAGMA table_info(track_points)").fetchall()]
        if "grade_pct" not in tp_cols:
            conn.execute("ALTER TABLE track_points ADD COLUMN grade_pct REAL")

        # Migration: maximale Trittfrequenz pro Lap (FIT lap.max_cadence)
        lap_cols = [r[1] for r in conn.execute("PRAGMA table_info(laps)").fetchall()]
        if "max_cadence" not in lap_cols:
            conn.execute("ALTER TABLE laps ADD COLUMN max_cadence INTEGER")

        # Migration: Segment-Identifikation + Start-/Endpunkt (FIT segment_lap)
        seg_cols = [r[1] for r in conn.execute("PRAGMA table_info(segment_efforts)").fetchall()]
        for col, typ in [
            ("uuid", "TEXT"),
            ("start_lat", "REAL"),
            ("start_lon", "REAL"),
            ("end_lat", "REAL"),
            ("end_lon", "REAL"),
        ]:
            if col not in seg_cols:
                conn.execute(f"ALTER TABLE segment_efforts ADD COLUMN {col} {typ}")

        # Migration: bike_components Verschleiß-Tracking
        comp_cols = [r[1] for r in conn.execute("PRAGMA table_info(bike_components)").fetchall()]
        if "km_threshold" not in comp_cols:
            conn.execute("ALTER TABLE bike_components ADD COLUMN km_threshold REAL")
        if "km_at_service" not in comp_cols:
            conn.execute("ALTER TABLE bike_components ADD COLUMN km_at_service REAL DEFAULT 0")
        # purchase_url wird nicht mehr gespeichert, sondern live über purchase_item_id ->
        # purchase_items.purchase_id -> purchases.url abgeleitet (war 1:1-Kopie ohne echten
        # Divergenz-Anwendungsfall).
        if "purchase_url" in comp_cols:
            conn.execute("ALTER TABLE bike_components DROP COLUMN purchase_url")
        # brand/price werden auf Komponenten-Ebene nicht mehr benötigt – keine Ableitung über den Einkauf, da brand≠purchases.shop
        # (Hersteller vs. Händler) und price teils schon vom Einkaufspreis abwich.
        if "brand" in comp_cols:
            conn.execute("ALTER TABLE bike_components DROP COLUMN brand")
        if "price" in comp_cols:
            conn.execute("ALTER TABLE bike_components DROP COLUMN price")
        if "uninstalled_km" not in comp_cols:
            conn.execute("ALTER TABLE bike_components ADD COLUMN uninstalled_km REAL")

        # Migration: Ketten-Pflegeintervall (Reinigen/Ölen) – eigener Referenzpunkt, unabhängig
        # von km_at_service/km_threshold (die tracken den Verschleiß bis zum Austausch)
        if "last_maintained_at" not in comp_cols:
            conn.execute("ALTER TABLE bike_components ADD COLUMN last_maintained_at TEXT")
        if "last_maintained_km" not in comp_cols:
            conn.execute("ALTER TABLE bike_components ADD COLUMN last_maintained_km REAL")

        # Migration: Bike-Bild
        bike_cols = [r[1] for r in conn.execute("PRAGMA table_info(bikes)").fetchall()]
        if "image_filename" not in bike_cols:
            conn.execute("ALTER TABLE bikes ADD COLUMN image_filename TEXT")

        # Migration: Einkaufs-Lager (Bestell-Kopfzeilen)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS purchases (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                name          TEXT NOT NULL,
                shop          TEXT,
                url           TEXT,
                price         REAL,
                order_date    TEXT,
                delivery_date TEXT,
                notes         TEXT
            )
        """)
        pur_cols = [r[1] for r in conn.execute("PRAGMA table_info(purchases)").fetchall()]
        if "component_type" not in pur_cols:
            conn.execute("ALTER TABLE purchases ADD COLUMN component_type TEXT")
        if "used_quantity" in pur_cols:
            conn.execute("ALTER TABLE purchases DROP COLUMN used_quantity")

        # Migration: konfigurierbare Lagerplätze (frei verwaltbare Liste statt Freitext/Hardcoding)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS storage_locations (
                id   INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE
            )
        """)
        if "storage_location_id" not in pur_cols:
            conn.execute(
                "ALTER TABLE purchases ADD COLUMN storage_location_id "
                "INTEGER REFERENCES storage_locations(id) ON DELETE SET NULL"
            )
        # Migration: Laufleistungs-Historie zurückgelegter Komponenten
        # (bike_components-Zeile wird beim Zurücklegen gelöscht, die Laufleistung bleibt hier erhalten)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS purchase_returns (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                bike_id         TEXT,
                component_type  TEXT,
                km_ridden       REAL,
                returned_at     TEXT
            )
        """)
        pr_cols = [r[1] for r in conn.execute("PRAGMA table_info(purchase_returns)").fetchall()]

        # Migration: Einkaufs-Lager von "1 Zeile + quantity-Zähler" auf "1 Zeile je physischem
        # Teil" umgestellt (purchase_items). Grund: ein Einkauf von z.B. 4 Reifen wurde bisher als
        # eine purchases-Zeile mit quantity=4 abgebildet – verbaut/verfügbar musste über
        # Zähler-Arithmetik (+/−-Buttons, COUNT(bike_components)) rekonstruiert werden, was schon
        # einmal (used_quantity) aus dem Ruder lief. Jetzt bildet jede purchase_items-Zeile genau
        # ein gekauftes Exemplar ab: verbaut = von bike_components referenziert, entsorgt =
        # disposed_at gesetzt, sonst auf Lager – nichts mehr gezählt, was auseinanderlaufen kann.
        conn.execute("""
            CREATE TABLE IF NOT EXISTS purchase_items (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                purchase_id  INTEGER NOT NULL REFERENCES purchases(id),
                disposed_at  TEXT
            )
        """)
        if "purchase_item_id" not in comp_cols:
            conn.execute(
                "ALTER TABLE bike_components ADD COLUMN purchase_item_id INTEGER REFERENCES purchase_items(id)"
            )
        if "purchase_item_id" not in pr_cols:
            conn.execute(
                "ALTER TABLE purchase_returns ADD COLUMN purchase_item_id INTEGER REFERENCES purchase_items(id)"
            )

        if "quantity" in pur_cols:
            # Einmalige Datenübernahme, solange die alte quantity-Spalte noch existiert.
            # 1) Verbaute Komponenten: je ein "verbautes" Item anlegen und verknüpfen.
            for c in conn.execute(
                "SELECT id, purchase_id FROM bike_components WHERE purchase_id IS NOT NULL"
            ).fetchall():
                item_id = conn.execute(
                    "INSERT INTO purchase_items (purchase_id) VALUES (?)", (c["purchase_id"],)
                ).lastrowid
                conn.execute(
                    "UPDATE bike_components SET purchase_item_id = ? WHERE id = ?", (item_id, c["id"])
                )
            # 2) Offene Rückgaben: je ein "auf Lager zurückgelegtes" Item anlegen und verknüpfen.
            for r in conn.execute("SELECT id, purchase_id FROM purchase_returns").fetchall():
                item_id = conn.execute(
                    "INSERT INTO purchase_items (purchase_id) VALUES (?)", (r["purchase_id"],)
                ).lastrowid
                conn.execute(
                    "UPDATE purchase_returns SET purchase_item_id = ? WHERE id = ?", (item_id, r["id"])
                )
            # 3) Restliche freie Stückzahl je Einkauf auffüllen (quantity − bereits angelegte Items).
            for p in conn.execute("SELECT id, quantity FROM purchases").fetchall():
                existing = conn.execute(
                    "SELECT COUNT(*) AS c FROM purchase_items WHERE purchase_id = ?", (p["id"],)
                ).fetchone()["c"]
                for _ in range(max(0, p["quantity"] - existing)):
                    conn.execute("INSERT INTO purchase_items (purchase_id) VALUES (?)", (p["id"],))
            conn.execute("ALTER TABLE purchases DROP COLUMN quantity")
            conn.execute("ALTER TABLE bike_components DROP COLUMN purchase_id")
            conn.execute("ALTER TABLE purchase_returns DROP COLUMN purchase_id")
            if "reinstalled_at" in pr_cols:
                conn.execute("ALTER TABLE purchase_returns DROP COLUMN reinstalled_at")

        # Migration: Löschungs-Historie für Bike-Komponenten – Snapshot
        # der bike_components-Zeile zum Löschzeitpunkt, damit gelöschte Komponenten weiterhin
        # einsehbar bleiben. purchase_item_id bleibt referenziert (nicht kopiert), analog zu
        # purchase_url/brand/price-Entfernung: Details zu Preis/Shop/Link kommen bei Bedarf über
        # den Einkauf.
        conn.execute("""
            CREATE TABLE IF NOT EXISTS deleted_components (
                id                INTEGER PRIMARY KEY AUTOINCREMENT,
                bike_id           TEXT,
                type              TEXT,
                km_threshold      REAL,
                km_at_service     REAL,
                km_since_service  REAL,
                added_at          TEXT,
                retired_at        TEXT,
                uninstalled_km    REAL,
                purchase_item_id  INTEGER REFERENCES purchase_items(id),
                deleted_at        TEXT
            )
        """)

        # PR-Erkennung (Best-by-Distance-Snapshot vor/nach Import) – jede Zeile ist ein
        # erkannter neuer Rekord, der auf dem Dashboard erscheint, bis er verworfen wird.
        conn.execute("""
            CREATE TABLE IF NOT EXISTS pr_events (
                id                INTEGER PRIMARY KEY AUTOINCREMENT,
                distance_km       REAL NOT NULL,
                best_time_s       REAL NOT NULL,
                best_speed_kmh    REAL,
                activity_id       INTEGER NOT NULL,
                activity_name     TEXT,
                activity_date     TEXT,
                previous_time_s   REAL NOT NULL,
                created_at        TEXT NOT NULL DEFAULT (datetime('now'))
            )
        """)
        pr_cols = [r[1] for r in conn.execute("PRAGMA table_info(pr_events)").fetchall()]
        if "activity_date" not in pr_cols:
            conn.execute("ALTER TABLE pr_events ADD COLUMN activity_date TEXT")
            conn.execute("""
                UPDATE pr_events
                SET activity_date = (SELECT start_date_local FROM activities WHERE activities.id = pr_events.activity_id)
                WHERE activity_date IS NULL
            """)
        if "dismissed_at" not in pr_cols:
            # NULL = aktiv (auf dem Dashboard sichtbar); gesetzt = verworfen oder von einem
            # neueren Rekord derselben Distanz überholt – Zeile bleibt als Historie erhalten.
            conn.execute("ALTER TABLE pr_events ADD COLUMN dismissed_at TEXT")

        # Selbst definierte Streckenabschnitte (Strava-Segmente, selbst gebaut) – Name bewusst
        # "custom_segments" statt "segments", da "segment_efforts" bereits Stravas eigene,
        # aus FIT-Dateien importierte (aber im Frontend ungenutzte) Segmentdaten enthält.
        conn.execute("""
            CREATE TABLE IF NOT EXISTS custom_segments (
                id                  INTEGER PRIMARY KEY AUTOINCREMENT,
                name                TEXT NOT NULL,
                source_activity_id  INTEGER NOT NULL REFERENCES activities(id),
                distance_m          REAL NOT NULL,
                points              TEXT NOT NULL,  -- JSON: [{dist_m, lat, lon}, ...], dist_m relativ zum Segmentstart
                created_at          TEXT NOT NULL DEFAULT (datetime('now'))
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS custom_segment_efforts (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                segment_id      INTEGER NOT NULL REFERENCES custom_segments(id),
                activity_id     INTEGER NOT NULL REFERENCES activities(id),
                time_s          REAL NOT NULL,
                avg_speed_kmh   REAL,
                avg_hr          REAL,
                avg_power_w     REAL,
                norm_power_w    REAL,
                match_pct       REAL,
                created_at      TEXT NOT NULL DEFAULT (datetime('now')),
                UNIQUE(segment_id, activity_id)
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_custom_seg_efforts_segment ON custom_segment_efforts(segment_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_custom_seg_efforts_activity ON custom_segment_efforts(activity_id)")
        _migrate_segment_moving_time(conn)

        # Migration: deutsche Klartext-Sport-/Komponenten-Werte → stabile, sprachneutrale Codes
        # (Grundlage für die Mehrsprachigkeit, DE/EN). Vorher schrieben die Importer German
        # Labels direkt in activities.activity_type/sport_type und other_activities.sport_type;
        # bike_components.type/purchases.component_type kamen als deutsche Freitext-Werte aus
        # einer nur im Frontend hartcodierten Liste. Einmaliger, über eine config-Markierung
        # abgesicherter Lauf – analog zum bereits genutzten Backup-Muster in POST /import/reset.
        if conn.execute(
            "SELECT 1 FROM config WHERE key = 'migrated_i18n_sport_codes'"
        ).fetchone() is None:
            import shutil
            from datetime import datetime as _dt

            # lookup_sport_code() statt to_sport_code(): ein nicht erkannter Alt-Wert soll roh
            # sichtbar stehen bleiben (siehe Kommentar zu den Component-Type-Maps unten) statt
            # aktiv und destruktiv auf den Auffang-Code "training" umgeschrieben zu werden –
            # sonst würde z.B. eine Radtour mit ungewöhnlichem Alt-Wert dauerhaft fälschlich als
            # Workout einsortiert, ohne dass das je auffällt.
            from backend.importer.sport_codes import lookup_sport_code

            db_info = conn.execute("PRAGMA database_list").fetchone()
            curr_db_file = Path(db_info[2]).resolve() if db_info and db_info[2] else None
            if curr_db_file == DB_PATH.resolve() and DB_PATH.exists():
                backup_dir = DB_PATH.parent / "backups"
                backup_dir.mkdir(exist_ok=True)
                shutil.copy2(
                    DB_PATH, backup_dir / f"mybiking_pre-i18n-migration_{_dt.now():%Y%m%d_%H%M%S}.db"
                )

            for old_val in [r[0] for r in conn.execute(
                "SELECT DISTINCT activity_type FROM activities WHERE activity_type IS NOT NULL"
            ).fetchall()]:
                new_val = lookup_sport_code(old_val)
                if new_val and new_val != old_val:
                    conn.execute(
                        "UPDATE activities SET activity_type = ?, sport_type = ? WHERE activity_type = ?",
                        (new_val, new_val, old_val),
                    )

            for old_val in [r[0] for r in conn.execute(
                "SELECT DISTINCT sport_type FROM other_activities WHERE sport_type IS NOT NULL"
            ).fetchall()]:
                new_val = lookup_sport_code(old_val)
                if new_val and new_val != old_val:
                    conn.execute(
                        "UPDATE other_activities SET sport_type = ? WHERE sport_type = ?",
                        (new_val, old_val),
                    )

            # bike_components.type ist eine andere (gesidete) Vokabular-Form als
            # purchases.component_type (Basistyp ohne vorne/hinten) – zwei Maps.
            _COMPONENT_TYPE_MAP = {
                "Kette": "chain", "Kassette": "cassette", "Kabel": "cable",
                "Schaltwerk": "derailleur", "Bremsbeläge": "brake_pads", "Sonstiges": "other",
                "Mantel vorne": "tire_front", "Mantel hinten": "tire_rear",
                "Schlauch vorne": "tube_front", "Schlauch hinten": "tube_rear",
            }
            _PURCHASE_COMPONENT_TYPE_MAP = {
                **_COMPONENT_TYPE_MAP, "Mantel": "tire", "Schlauch": "tube",
            }
            for old_val, new_val in _COMPONENT_TYPE_MAP.items():
                conn.execute(
                    "UPDATE bike_components SET type = ? WHERE type = ?", (new_val, old_val)
                )
                conn.execute(
                    "UPDATE deleted_components SET type = ? WHERE type = ?", (new_val, old_val)
                )
            for old_val, new_val in _PURCHASE_COMPONENT_TYPE_MAP.items():
                conn.execute(
                    "UPDATE purchases SET component_type = ? WHERE component_type = ?",
                    (new_val, old_val),
                )
            # Nicht erkannte Alt-Werte bleiben absichtlich unverändert (roh sichtbar statt
            # destruktiv geraten).

            conn.execute(
                "INSERT INTO config(key, value) VALUES('migrated_i18n_sport_codes', '1')"
            )

        # Migration: translations.value als valides JSON statt Python-str() speichern.
        # POST /translations/import (backend/api/translations.py) schrieb Listen-Werte (z.B.
        # weekdaysShort) bisher über str(value) als Python-Repr "['Mo', 'Di', ...]" statt als
        # JSON-Array – i18next liefert bei t(key, {returnObjects:true}) dann diesen rohen String
        # zurück statt eines Arrays, was im Frontend crasht. Einmaliger Lauf: parst betroffene
        # Alt-Werte per ast.literal_eval zurück in echte Python-Objekte und schreibt sie neu als
        # json.dumps() – normale String-Werte werden dabei ebenfalls JSON-kodiert (in
        # Anführungszeichen), damit die Leseseite immer einheitlich json.loads() nutzen kann.
        if conn.execute(
            "SELECT 1 FROM config WHERE key = 'migrated_translations_json_encoding'"
        ).fetchone() is None:
            import ast
            import json as _json

            for lang, ns, key, value in conn.execute(
                "SELECT lang, ns, key, value FROM translations"
            ).fetchall():
                try:
                    _json.loads(value)
                    continue  # bereits valides JSON
                except (ValueError, TypeError):
                    pass
                if value.startswith("[") and value.endswith("]"):
                    try:
                        obj = ast.literal_eval(value)
                    except (ValueError, SyntaxError):
                        obj = value
                else:
                    obj = value
                conn.execute(
                    "UPDATE translations SET value = ? WHERE lang = ? AND ns = ? AND key = ?",
                    (_json.dumps(obj), lang, ns, key),
                )

            conn.execute(
                "INSERT INTO config(key, value) VALUES('migrated_translations_json_encoding', '1')"
            )

        # Zusätzliche Session-Kennzahlen aus FIT/TCX/GPX-Einzelimport von Nicht-Rad-Workouts
        # (min_hr, avg_/max_cadence, Garmin/Amazfit-eigener Training Effect) – vorher stillschweigend
        # verworfen. Nicht jedes Format/Gerät liefert alle Werte, daher bleiben sie NULL statt Pflicht.
        other_act_cols = [r[1] for r in conn.execute("PRAGMA table_info(other_activities)").fetchall()]
        for col, typ in [
            ("min_hr", "INTEGER"),
            ("avg_cadence", "INTEGER"),
            ("max_cadence", "INTEGER"),
            ("training_effect", "REAL"),
            ("anaerobic_training_effect", "REAL"),
        ]:
            if col not in other_act_cols:
                conn.execute(f"ALTER TABLE other_activities ADD COLUMN {col} {typ}")

        # db_connection() committet beim Schließen nicht automatisch – ohne diesen commit() würde
        # eine hier noch offene, von INSERT/UPDATE implizit gestartete Transaktion (z.B. die
        # purchase_items-Datenübernahme oben) beim conn.close() stillschweigend zurückgerollt,
        # obwohl die dazwischenliegenden ALTER TABLE-Statements erfolgreich gelaufen sind.
        conn.commit()

        # WICHTIG: muss vor dem workoutdetail.kpi.*-Patch unten laufen. _seed_translations_if_empty()
        # prüft COUNT(*) FROM translations == 0 und überspringt das komplette Seeding sonst – der
        # Patch danach fügt per INSERT OR IGNORE bereits 12 Zeilen ein, was die Leer-Prüfung bei
        # einer frischen Installation (z.B. Docker) fälschlich als "schon befüllt" auffasst und die
        # komplette Übersetzungstabelle leer lässt.
        _seed_translations_if_empty(conn)

        # Neue workoutdetail.kpi.*-Übersetzungsschlüssel für die zusätzlichen Session-Kennzahlen
        # (siehe other_activities-Migration oben) nachträglich ergänzen – für Installationen, deren
        # Seed-Stand älter ist als diese Schlüssel. INSERT OR IGNORE macht das für neue Installationen
        # (die die Schlüssel schon über den Seed oben bekommen haben) folgenlos.
        _WORKOUTDETAIL_KPI_KEYS = {
            "de": {
                "kpi.minHr": "Min Herzfrequenz",
                "kpi.avgCadence": "Ø Kadenz",
                "kpi.maxCadence": "Max Kadenz",
                "kpi.trainingEffect": "Trainingseffekt",
                "kpi.anaerobicTrainingEffect": "Anaerober Effekt",
                "gauge.statsHrMax": "Ø {{avgHr}} bpm · HFmax {{hrMax}} bpm",
            },
            "en": {
                "kpi.minHr": "Min Heart Rate",
                "kpi.avgCadence": "Avg Cadence",
                "kpi.maxCadence": "Max Cadence",
                "kpi.trainingEffect": "Training Effect",
                "kpi.anaerobicTrainingEffect": "Anaerobic Effect",
                "gauge.statsHrMax": "Avg {{avgHr}} bpm · Max HR {{hrMax}} bpm",
            },
        }
        for lang, keys in _WORKOUTDETAIL_KPI_KEYS.items():
            for key, value in keys.items():
                conn.execute(
                    "INSERT OR IGNORE INTO translations(lang, ns, key, value) VALUES (?, 'workoutdetail', ?, ?)",
                    (lang, key, json.dumps(value)),
                )

        # Neue bikes.addBikeForm.*-Schlüssel für
        # Installationen, deren Seed-Stand älter ist – analog zum workoutdetail.kpi.*-Patch oben.
        _ADD_BIKE_FORM_KEYS = {
            "de": {
                "closedButton": "+ Neues Bike anlegen",
                "create": "Anlegen",
                "nameLabel": "Name",
                "panelTitle": "Neues Bike",
            },
            "en": {
                "closedButton": "+ Add new bike",
                "create": "Create",
                "nameLabel": "Name",
                "panelTitle": "New bike",
            },
        }
        for lang, keys in _ADD_BIKE_FORM_KEYS.items():
            for key, value in keys.items():
                conn.execute(
                    "INSERT OR IGNORE INTO translations(lang, ns, key, value) VALUES (?, 'bikes', ?, ?)",
                    (lang, f"addBikeForm.{key}", json.dumps(value)),
                )

        # Neue activitydetail.charts.gradeTitle/tooltip.grade-Schlüssel – analog zum workoutdetail.kpi.*-Patch oben.
        _GRADE_CHART_KEYS = {
            "de": {
                "charts.gradeTitle": "Steigung",
                "charts.tooltip.grade": "Steigung",
            },
            "en": {
                "charts.gradeTitle": "Grade",
                "charts.tooltip.grade": "Grade",
            },
        }
        for lang, keys in _GRADE_CHART_KEYS.items():
            for key, value in keys.items():
                conn.execute(
                    "INSERT OR IGNORE INTO translations(lang, ns, key, value) VALUES (?, 'activitydetail', ?, ?)",
                    (lang, key, json.dumps(value)),
                )

        # Fehlende bikes.componentRow.*-Schlüssel der Ketten-Pflege-Funktion nachtragen – waren
        # nie im Seed enthalten.
        _CHAIN_MAINTENANCE_KEYS = {
            "de": {
                "chainMaintenanceDue": "Pflege fällig!",
                "lastMaintained": "zuletzt {{date}}",
                "maintenanceButton": "Gepflegt",
                "maintenanceButtonTitle": "Kette als gereinigt/geölt markieren",
                "maintenanceDateLabel": "Datum",
                "maintenanceLabel": "Ketten-Pflege",
                "neverMaintained": "noch nie gepflegt",
            },
            "en": {
                "chainMaintenanceDue": "Maintenance due!",
                "lastMaintained": "last {{date}}",
                "maintenanceButton": "Maintained",
                "maintenanceButtonTitle": "Mark chain as cleaned/oiled",
                "maintenanceDateLabel": "Date",
                "maintenanceLabel": "Chain maintenance",
                "neverMaintained": "never maintained",
            },
        }
        for lang, keys in _CHAIN_MAINTENANCE_KEYS.items():
            for key, value in keys.items():
                conn.execute(
                    "INSERT OR IGNORE INTO translations(lang, ns, key, value) VALUES (?, 'bikes', ?, ?)",
                    (lang, f"componentRow.{key}", json.dumps(value)),
                )

        # Neuer Sidebar-Eintrag "Import" +
        # der komplette Setup-Wizard – für Installationen mit älterem Seed-Stand nachtragen, analog
        # zu den Patches oben (INSERT OR IGNORE macht das für frische Installationen folgenlos).
        conn.execute(
            "INSERT OR IGNORE INTO translations(lang, ns, key, value) VALUES ('de', 'common', 'nav.import', ?)",
            (json.dumps("Import"),),
        )
        conn.execute(
            "INSERT OR IGNORE INTO translations(lang, ns, key, value) VALUES ('en', 'common', 'nav.import', ?)",
            (json.dumps("Import"),),
        )

        _ONBOARDING_KEYS = {
            "de": {
                "welcome.title": "Willkommen bei WattLoom Cycling",
                "welcome.subtitle": "Ein paar kurze Schritte, damit die Auswertungen von Anfang an stimmen.",
                "steps.language": "Sprache",
                "steps.profile": "Profil",
                "steps.bike": "Bike",
                "steps.import": "Import",
                "steps.done": "Fertig",
                "bike.title": "Erstes Bike anlegen",
                "bike.subtitle": "Wird als Standard-Bike für Aktivitäten ohne Zuordnung verwendet.",
                "bike.nameLabel": "Name",
                "bike.namePlaceholder": "z.B. Rennrad",
                "bike.createButton": "Bike anlegen & weiter",
                "bike.creating": "Wird angelegt…",
                "bike.error": "Bike konnte nicht angelegt werden",
                "import.hint": "Optional: direkt eine erste Aktivität importieren. Der vollständige ZIP-Export-Import (Strava-Gesamtexport) steht später jederzeit über den Import-Bereich in der Sidebar zur Verfügung.",
                "done.text": "Alles bereit. Viel Spaß mit WattLoom Cycling!",
                "done.button": "Los geht's",
                "done.finishing": "Wird abgeschlossen…",
                "actions.next": "Weiter",
            },
            "en": {
                "welcome.title": "Welcome to WattLoom Cycling",
                "welcome.subtitle": "A few quick steps so your stats are right from the start.",
                "steps.language": "Language",
                "steps.profile": "Profile",
                "steps.bike": "Bike",
                "steps.import": "Import",
                "steps.done": "Done",
                "bike.title": "Add your first bike",
                "bike.subtitle": "Used as the default bike for activities without an assignment.",
                "bike.nameLabel": "Name",
                "bike.namePlaceholder": "e.g. Road bike",
                "bike.createButton": "Add bike & continue",
                "bike.creating": "Creating…",
                "bike.error": "Bike could not be created",
                "import.hint": "Optional: import a first activity right away. The full ZIP export import (complete Strava export) remains available anytime later via the Import section in the sidebar.",
                "done.text": "All set. Enjoy WattLoom Cycling!",
                "done.button": "Let's go",
                "done.finishing": "Finishing…",
                "actions.next": "Next",
            },
        }
        for lang, keys in _ONBOARDING_KEYS.items():
            for key, value in keys.items():
                conn.execute(
                    "INSERT OR IGNORE INTO translations(lang, ns, key, value) VALUES (?, 'onboarding', ?, ?)",
                    (lang, key, json.dumps(value)),
                )

        _migrate_onboarding_flag(conn)

        # media: INSERT OR REPLACE in import_media_tracks.py griff ohne UNIQUE-Constraint auf
        # filename nie als Konfliktziel, sondern legte bei jedem (Re-)Import stumpf neue Zeilen an.
        # Dabei sind u.a. Karteileichen mit activity_id=NULL entstanden (media_map-Lookup schlug
        # in einem früheren Import-Lauf fehl) – über keine Route erreichbar (GET .../media filtert
        # exakt auf activity_id), reiner Datenmüll. Vor dem UNIQUE-Index löschen, sonst würde
        # dessen Anlage an den verbliebenen Duplikaten scheitern.
        conn.execute("DELETE FROM media WHERE activity_id IS NULL")
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_media_filename ON media(filename)")

        # routes/route_points: totes Feature – befüllt bei jedem ZIP-Import,
        # aber seit der Streichung von "Top-Strecken" liest keine einzige Route mehr daraus.
        # Für bestehende Installationen, die die # Tabellen noch aus einem alten Schema-Stand haben, hier abräumen.
        conn.execute("DROP TABLE IF EXISTS route_points")
        conn.execute("DROP TABLE IF EXISTS routes")

        # Neuer activities.table.hasMedia-Schlüssel  – für Installationen mit älterem Seed-Stand nachtragen.
        conn.execute(
            "INSERT OR IGNORE INTO translations(lang, ns, key, value) VALUES ('de', 'activities', 'table.hasMedia', ?)",
            (json.dumps("Enthält Fotos"),),
        )
        conn.execute(
            "INSERT OR IGNORE INTO translations(lang, ns, key, value) VALUES ('en', 'activities', 'table.hasMedia', ?)",
            (json.dumps("Contains photos"),),
        )

        # Neue Erholungszeit-Schätzung (grobe Heuristik, keine HRV-Messung) – Schlüssel für
        # ActivityDetailPage (stats.*) und WorkoutDetailPage (kpi.*) nachtragen.
        _RECOVERY_KEYS = {
            "de": {
                ("activitydetail", "stats.recovery"): "Erholung",
                ("activitydetail", "stats.recoverySub"): "grobe Schätzung, keine HRV-Messung",
                ("workoutdetail", "kpi.recovery"): "Erholung",
                ("workoutdetail", "kpi.recoverySub"): "grobe Schätzung, keine HRV-Messung",
            },
            "en": {
                ("activitydetail", "stats.recovery"): "Recovery",
                ("activitydetail", "stats.recoverySub"): "rough estimate, no HRV measurement",
                ("workoutdetail", "kpi.recovery"): "Recovery",
                ("workoutdetail", "kpi.recoverySub"): "rough estimate, no HRV measurement",
            },
        }
        for lang, keys in _RECOVERY_KEYS.items():
            for (ns, key), value in keys.items():
                conn.execute(
                    "INSERT OR IGNORE INTO translations(lang, ns, key, value) VALUES (?, ?, ?, ?)",
                    (lang, ns, key, json.dumps(value)),
                )

        # Neue tempcorr.timeline.legendDaily/yearAvg/explanation-Schlüssel:
        # erklären die dünne graue Linie (rohe Tageswerte) und die gestrichelte Jahres-Ø-Linie
        # im Temperaturverlauf neben der dicken Trendlinie – vorher gab es nur unverbundene
        # Punkte ohne Legende/Erklärung.
        _TEMPCORR_TIMELINE_KEYS = {
            "de": {
                "legendDaily": "Tageswert",
                "legendYearAvg": "Jahres-Ø",
                "yearAvg": "Jahres-Ø {{value}}°C",
                "explanation": "Dünne Linie: tatsächliche Tages-Ø-Temperatur. Dicke Linie: geglätteter 15-Tage-Trend. Gestrichelte Linie: Ø-Temperatur des jeweiligen Kalenderjahres.",
            },
            "en": {
                "legendDaily": "Daily value",
                "legendYearAvg": "Year avg",
                "yearAvg": "Year avg {{value}}°C",
                "explanation": "Thin line: actual daily average temperature. Thick line: smoothed 15-day trend. Dashed line: average temperature of the respective calendar year.",
            },
        }
        for lang, keys in _TEMPCORR_TIMELINE_KEYS.items():
            for key, value in keys.items():
                conn.execute(
                    "INSERT OR IGNORE INTO translations(lang, ns, key, value) VALUES (?, 'tempcorr', ?, ?)",
                    (lang, f"timeline.{key}", json.dumps(value)),
                )
        # explanation-Text wurde noch innerhalb derselben Session (Jahres-Ø-Linie ergänzt)
        # erweitert – OR IGNORE hätte den älteren, schon eingefügten Wortlaut, deshalb hier gezielt überschrieben.
        for lang, keys in _TEMPCORR_TIMELINE_KEYS.items():
            conn.execute(
                "UPDATE translations SET value = ? WHERE lang = ? AND ns = 'tempcorr' AND key = 'timeline.explanation'",
                (json.dumps(keys["explanation"]), lang),
            )

        # Neue Schlüssel für die überarbeitete Bikes-Übersicht – analog zu den Patches oben.
        _BIKES_OVERVIEW_REDESIGN_KEYS = {
            "de": {
                "tabs.stock": "Lager",
                "overview.maintenanceQueueHeading": "Nächste Wartungen",
                "overview.maintenanceQueueEmpty": "Keine anstehenden Wartungen – alles im grünen Bereich.",
                "bikeCard.statusCritical": "{{count}} kritisch",
                "bikeCard.statusOk": "Im grünen Bereich",
                "componentRow.moreActions": "Weitere Aktionen",
            },
            "en": {
                "tabs.stock": "Stock",
                "overview.maintenanceQueueHeading": "Upcoming maintenance",
                "overview.maintenanceQueueEmpty": "No upcoming maintenance – everything looks good.",
                "bikeCard.statusCritical": "{{count}} critical",
                "bikeCard.statusOk": "Looking good",
                "componentRow.moreActions": "More actions",
            },
        }
        for lang, keys in _BIKES_OVERVIEW_REDESIGN_KEYS.items():
            for key, value in keys.items():
                conn.execute(
                    "INSERT OR IGNORE INTO translations(lang, ns, key, value) VALUES (?, 'bikes', ?, ?)",
                    (lang, key, json.dumps(value)),
                )

        # "Vergleich" als Sidebar-Untermenüpunkt unter "Bikes".
        _BIKES_NAV_SUBITEM_KEYS = {
            "de": {"bikesOverview": "Übersicht", "bikesCompare": "Vergleich"},
            "en": {"bikesOverview": "Overview", "bikesCompare": "Compare"},
        }
        for lang, keys in _BIKES_NAV_SUBITEM_KEYS.items():
            for key, value in keys.items():
                conn.execute(
                    "INSERT OR IGNORE INTO translations(lang, ns, key, value) VALUES (?, 'common', ?, ?)",
                    (lang, f"nav.{key}", json.dumps(value)),
                )

        # Selbst definierte Streckenabschnitte (custom_segments, siehe oben) – neuer "segments"-
        # Namespace + activitydetail.segment.* für den Markierungsflow + common.nav.segments.
        # Nutzt _flatten_translations() wie der Erstseed, damit die verschachtelten Keys nicht
        # einzeln von Hand ausgeschrieben werden müssen. ON CONFLICT DO UPDATE statt OR IGNORE:
        # der ursprüngliche Text nannte die Funktion "Segment(e)"  – ein Upsert überschreibt auch bereits (in derselben Session) über
        # OR IGNORE gesetzte Zeilen, sonst bliebe der alte Wortlaut in bestehenden DBs hängen.
        _SEGMENTS_KEYS = {
            "de": {
                "segments": {
                    "title": "Strecken-Abschnitte",
                    "subtitle": "Selbst definierte Streckenabschnitte – Bestzeiten über alle deine Fahrten",
                    "empty": "Noch keine Strecken-Abschnitte angelegt. Markiere auf einer Aktivitäts-Detailseite ein Teilstück.",
                    "deleteConfirm": "Strecken-Abschnitt wirklich löschen?",
                    "deleting": "Lösche …",
                    "notFound": "Strecken-Abschnitt nicht gefunden",
                    "noEfforts": "Noch keine Treffer für diesen Strecken-Abschnitt.",
                    "table": {"name": "Name", "distance": "Distanz", "efforts": "Treffer", "bestTime": "Bestzeit"},
                    "effortsTable": {
                        "rank": "#", "activity": "Aktivität", "date": "Datum", "time": "Zeit",
                        "speed": "Ø Speed", "hr": "Ø HF", "power": "Ø Watt",
                    },
                },
                "activitydetail": {"segment": {
                    "markButton": "Strecken-Abschnitt markieren",
                    "pickStart": "Klicke auf den Startpunkt des Strecken-Abschnitts",
                    "pickEnd": "Klicke auf den Endpunkt des Strecken-Abschnitts",
                    "confirmDistance": "Länge: {{km}} km",
                    "namePlaceholder": "Name des Strecken-Abschnitts",
                    "save": "Speichern",
                    "saving": "Speichere …",
                    "saved": "Strecken-Abschnitt gespeichert – Treffer werden im Hintergrund berechnet",
                    "viewSegment": "Strecken-Abschnitt ansehen",
                }},
                "common": {"nav": {"segments": "Strecken-Abschnitte"}},
            },
            "en": {
                "segments": {
                    "title": "Route Sections",
                    "subtitle": "Self-defined route sections – best times across all your rides",
                    "empty": "No route sections yet. Mark a section on an activity detail page.",
                    "deleteConfirm": "Really delete this route section?",
                    "deleting": "Deleting …",
                    "notFound": "Route section not found",
                    "noEfforts": "No matches for this route section yet.",
                    "table": {"name": "Name", "distance": "Distance", "efforts": "Efforts", "bestTime": "Best time"},
                    "effortsTable": {
                        "rank": "#", "activity": "Activity", "date": "Date", "time": "Time",
                        "speed": "Avg speed", "hr": "Avg HR", "power": "Avg power",
                    },
                },
                "activitydetail": {"segment": {
                    "markButton": "Mark route section",
                    "pickStart": "Click the route section's start point",
                    "pickEnd": "Click the route section's end point",
                    "confirmDistance": "Length: {{km}} km",
                    "namePlaceholder": "Route section name",
                    "save": "Save",
                    "saving": "Saving …",
                    "saved": "Route section saved – matches are being calculated in the background",
                    "viewSegment": "View route section",
                }},
                "common": {"nav": {"segments": "Route Sections"}},
            },
        }
        for lang, namespaces in _SEGMENTS_KEYS.items():
            for ns, nested in namespaces.items():
                for key, value in _flatten_translations(nested).items():
                    conn.execute(
                        """INSERT INTO translations(lang, ns, key, value) VALUES (?, ?, ?, ?)
                           ON CONFLICT(lang, ns, key) DO UPDATE SET value=excluded.value""",
                        (lang, ns, key, json.dumps(value)),
                    )

        _seed_segment_time_mode_translations(conn)

        conn.commit()

        # Ab 2026-10-01 kommen neue Migrationen nur noch als nummerierte Funktionen in
        # _MIGRATIONS – nicht mehr linear oben anhängen. Läuft bewusst als Letztes, damit jede
        # Migration das vollständige Schema samt Seed-Übersetzungen vorfindet.
        _run_migrations(conn)


def _migrate_segment_moving_time(conn) -> None:
    """Fahrzeit-Variante für Segment-Efforts: Stopps innerhalb des
    Segments zählen in time_s mit (Elapsed Time, wie Strava), in moving_time_s nicht.
    Bestehende Efforts bleiben NULL, bis sie per POST /segments/rescan neu berechnet werden."""
    cols = [r[1] for r in conn.execute("PRAGMA table_info(custom_segment_efforts)").fetchall()]
    for col in ("moving_time_s", "moving_speed_kmh"):
        if col not in cols:
            conn.execute(f"ALTER TABLE custom_segment_efforts ADD COLUMN {col} REAL")


def _seed_segment_time_mode_translations(conn) -> None:
    """Texte für den Umschalter Gesamtzeit/Fahrzeit auf den Segment-Seiten. OR IGNORE, damit
    eigene Anpassungen/importierte Übersetzungen nicht überschrieben werden."""
    keys = {
        "de": {
            "timeMode.elapsed": "Gesamtzeit",
            "timeMode.moving": "Fahrzeit",
            "timeMode.movingHint": "Fahrzeit: Stopps innerhalb des Abschnitts zählen nicht mit",
        },
        "en": {
            "timeMode.elapsed": "Elapsed time",
            "timeMode.moving": "Moving time",
            "timeMode.movingHint": "Moving time: stops within the section are not counted",
        },
    }
    for lang, entries in keys.items():
        for key, value in entries.items():
            conn.execute(
                "INSERT OR IGNORE INTO translations(lang, ns, key, value) VALUES (?, 'segments', ?, ?)",
                (lang, key, json.dumps(value)),
            )


# Alt → neu: Seiten/Namespaces auf englische Namen umgestellt
_RENAMED_TRANSLATION_NAMESPACES = {
    "strecken": "routecomparison",
    "berechnungen": "calculations",
}


def _migration_001_rename_german_translation_namespaces(conn) -> None:
    """Benennt die deutschen i18n-Namespaces in bestehenden DBs um. OR IGNORE + anschließendes
    DELETE: existiert ein Schlüssel unter dem neuen Namespace schon, gewinnt dieser, der alte
    Eintrag wird verworfen statt eine PK-Kollision auszulösen. Bei frischen Installationen
    (Seed liefert schon die neuen Namen) ein No-op."""
    for old_ns, new_ns in _RENAMED_TRANSLATION_NAMESPACES.items():
        conn.execute("UPDATE OR IGNORE translations SET ns = ? WHERE ns = ?", (new_ns, old_ns))
        conn.execute("DELETE FROM translations WHERE ns = ?", (old_ns,))


# (lang, ns, key) → (alter Seed-Wert, neuer Wert). Geschätzte Werte und Modelle sollen in der UI
# als solche erkennbar sein (Leistung ohne Powermeter, HF-basierte Trainingslast, Fitness-Score
# ohne Level-Einstufung).
_TRANSLATION_UPDATES_002 = {
    ("de", "activitydetail", "stats.estPower"): ("~ Leistung", "Geschätzte Leistung"),
    ("en", "activitydetail", "stats.estPower"): ("~ Power", "Est. power"),
    ("de", "form", "header.subtitle"): (
        "PMC · hrTSS = Dauer × (avg_HR / Schwellen-HR)² × 100",
        "HF-basierte Trainingslast (PMC) · hrTSS = Dauer × (avg_HR / Schwellen-HR)² × 100",
    ),
    ("en", "form", "header.subtitle"): (
        "PMC · hrTSS = duration × (avg HR / threshold HR)² × 100",
        "Heart-rate based training load (PMC) · hrTSS = duration × (avg HR / threshold HR)² × 100",
    ),
    ("de", "progress", "progressTab.insights.fitnessUp"): (
        "Fitness-Score bestätigt den Aufwärtstrend: aktuell {{score}} Punkte ({{level}}).",
        "Fitness-Score bestätigt den Aufwärtstrend: aktuell {{score}} Punkte.",
    ),
    ("de", "progress", "progressTab.insights.fitnessDown"): (
        "Fitness-Score zeigt zuletzt eher abwärts: aktuell {{score}} Punkte ({{level}}).",
        "Fitness-Score zeigt zuletzt eher abwärts: aktuell {{score}} Punkte.",
    ),
    ("de", "progress", "progressTab.insights.fitnessFlat"): (
        "Fitness-Score stabil bei {{score}} Punkten ({{level}}).",
        "Fitness-Score stabil bei {{score}} Punkten.",
    ),
    ("en", "progress", "progressTab.insights.fitnessUp"): (
        "Fitness score confirms the upward trend: currently {{score}} points ({{level}}).",
        "Fitness score confirms the upward trend: currently {{score}} points.",
    ),
    ("en", "progress", "progressTab.insights.fitnessDown"): (
        "Fitness score has recently trended downward: currently {{score}} points ({{level}}).",
        "Fitness score has recently trended downward: currently {{score}} points.",
    ),
    ("en", "progress", "progressTab.insights.fitnessFlat"): (
        "Fitness score stable at {{score}} points ({{level}}).",
        "Fitness score stable at {{score}} points.",
    ),
}

_TRANSLATION_INSERTS_002 = {
    ("de", "fitness", "vsLastYear"): "{{delta}} ggü. Vorjahr",
    ("en", "fitness", "vsLastYear"): "{{delta}} vs. last year",
}


def _apply_translation_changes(conn, updates: dict, inserts: dict) -> None:
    """Aktualisiert Übersetzungen, die noch dem alten Seed-Wert entsprechen, und legt neue Schlüssel an.
    Selbst angepasste Übersetzungen bleiben unangetastet; bei frischen Installationen (Seed liefert
    schon die neuen Texte) ein No-op.
    updates: (lang, ns, key) → (alter Seed-Wert, neuer Wert); inserts: (lang, ns, key) → Wert."""
    for (lang, ns, key), (old_value, new_value) in updates.items():
        conn.execute(
            "UPDATE translations SET value = ? WHERE lang = ? AND ns = ? AND key = ? AND value = ?",
            (json.dumps(new_value), lang, ns, key, json.dumps(old_value)),
        )
    for (lang, ns, key), value in inserts.items():
        conn.execute(
            "INSERT OR IGNORE INTO translations(lang, ns, key, value) VALUES (?, ?, ?, ?)",
            (lang, ns, key, json.dumps(value)),
        )


def _migration_002_mark_estimates_and_drop_fitness_levels(conn) -> None:
    """Passt Labels für Schätzwerte/Modelle an und entfernt die Level-Texte des Fitness-Fingerprints."""
    _apply_translation_changes(conn, _TRANSLATION_UPDATES_002, _TRANSLATION_INSERTS_002)
    conn.execute(
        "DELETE FROM translations WHERE ns = 'fitness' AND (key LIKE 'levels.%' OR key = 'history.tooltipLevel')"
    )


# Trend und Vorjahres-Delta auf der Fitness-Seite messen verschiedene Zeiträume – ohne Angabe wirkte
# "−5 ggü. Vorjahr" neben "Aufwärtstrend" widersprüchlich. Der Verlauf zeigt die gesamte Historie.
_TRANSLATION_UPDATES_003 = {
    ("de", "fitness", "trend.up"): ("Aufwärtstrend", "Aufwärtstrend (3 Mon.)"),
    ("de", "fitness", "trend.down"): ("Abwärtstrend", "Abwärtstrend (3 Mon.)"),
    ("de", "fitness", "trend.neutral"): ("Stabil", "Stabil (3 Mon.)"),
    ("en", "fitness", "trend.up"): ("Upward trend", "Upward trend (3 mo.)"),
    ("en", "fitness", "trend.down"): ("Downward trend", "Downward trend (3 mo.)"),
    ("en", "fitness", "trend.neutral"): ("Stable", "Stable (3 mo.)"),
    ("de", "fitness", "history.title"): ("Score-Verlauf (letzte 13 Monate)", "Score-Verlauf (gesamter Zeitraum)"),
    ("en", "fitness", "history.title"): ("Score History (last 13 months)", "Score History (all time)"),
}

_TRANSLATION_INSERTS_003 = {
    ("de", "fitness", "trendHint"): "Ø-Score der letzten 3 Monate im Vergleich zu den 3 Monaten davor",
    ("en", "fitness", "trendHint"): "Average score of the last 3 months compared with the 3 months before",
    ("de", "fitness", "vsLastYearHint"): "Aktueller Score im Vergleich zum selben Monat im Vorjahr",
    ("en", "fitness", "vsLastYearHint"): "Current score compared with the same month last year",
}


def _migration_003_clarify_fitness_periods(conn) -> None:
    """Ergänzt Zeitraum-Angaben an Trend, Vorjahres-Delta und Score-Verlauf des Fitness-Fingerprints."""
    _apply_translation_changes(conn, _TRANSLATION_UPDATES_003, _TRANSLATION_INSERTS_003)


# Texte für "Was hat sich verändert?" im Fortschritts-Tab (backend/api/analytics/period_comparison.py
# liefert die insights-Codes, das Frontend übersetzt sie unter progress.changeSummary.insights.<code>)
_CHANGE_SUMMARY_TRANSLATIONS = {
    "de": {
        "title": "Was hat sich verändert?",
        "subtitleLastYear": "Letzte {{days}} Tage im Vergleich zu denselben Tagen im Vorjahr",
        "subtitlePrevious": "Letzte {{days}} Tage im Vergleich zu den {{days}} Tagen davor",
        "daysOption": "{{days}} Tage",
        "baselineLastYear": "Vorjahr",
        "baselinePrevious": "Davor",
        "caveat": "Tempo und Effizienz hängen auch von Streckenwahl, Wind und Wetter ab.",
        "insightsTitle": "Das fällt auf",
        "insightsSubtitle": "Nur Veränderungen oberhalb fester Schwellen",
        "table": {"metric": "Kennzahl", "current": "Jetzt", "previous": "Vorher", "change": "Δ"},
        "metrics": {
            "rides": "Fahrten",
            "km": "Distanz",
            "hours": "Fahrzeit",
            "elevation": "Höhenmeter",
            "speed": "Ø Tempo",
            "hr": "Ø HF",
            "efficiency": "Effizienz (Tempo/HF)",
            "activeWeeks": "Aktive Wochen",
            "ctl": "Fitness (CTL)",
            "bestEffort": "Bestzeit {{km}} km",
        },
        "insights": {
            "not_enough_rides": "Zu wenig Fahrten für eine Aussage – nötig sind mindestens {{min}} je Zeitraum.",
            "no_notable_change": "Keine deutliche Veränderung.",
            "volume_up": "Du bist {{pct}} % mehr gefahren.",
            "volume_down": "Du bist {{pct}} % weniger gefahren.",
            "faster_similar_hr": "Du fährst {{delta}} km/h schneller bei ähnlicher Herzfrequenz.",
            "slower_similar_hr": "Du fährst {{delta}} km/h langsamer bei ähnlicher Herzfrequenz.",
            "faster": "Dein Ø-Tempo ist um {{delta}} km/h gestiegen.",
            "slower": "Dein Ø-Tempo ist um {{delta}} km/h gesunken.",
            "efficiency_up": "Deine Effizienz (Tempo pro Herzschlag) ist um {{pct}} % gestiegen.",
            "efficiency_down": "Deine Effizienz (Tempo pro Herzschlag) ist um {{pct}} % gesunken.",
            "best_efforts_improved": "Schnellere Bestzeiten über {{distances}} km.",
            "best_efforts_worse": "Langsamere Bestzeiten über {{distances}} km.",
            "fitness_up": "Deine Fitness (CTL) liegt {{delta}} Punkte höher.",
            "fitness_down": "Deine Fitness (CTL) liegt {{delta}} Punkte niedriger.",
            "consistency_up": "Du warst in {{delta}} Wochen mehr aktiv.",
            "consistency_down": "Du warst in {{delta}} Wochen weniger aktiv.",
        },
    },
    "en": {
        "title": "What changed?",
        "subtitleLastYear": "Last {{days}} days compared with the same days last year",
        "subtitlePrevious": "Last {{days}} days compared with the {{days}} days before",
        "daysOption": "{{days}} days",
        "baselineLastYear": "Last year",
        "baselinePrevious": "Before",
        "caveat": "Speed and efficiency also depend on route choice, wind and weather.",
        "insightsTitle": "What stands out",
        "insightsSubtitle": "Only changes above fixed thresholds",
        "table": {"metric": "Metric", "current": "Now", "previous": "Before", "change": "Δ"},
        "metrics": {
            "rides": "Rides",
            "km": "Distance",
            "hours": "Riding time",
            "elevation": "Elevation",
            "speed": "Avg speed",
            "hr": "Avg HR",
            "efficiency": "Efficiency (speed/HR)",
            "activeWeeks": "Active weeks",
            "ctl": "Fitness (CTL)",
            "bestEffort": "Best {{km}} km",
        },
        "insights": {
            "not_enough_rides": "Not enough rides for a statement – at least {{min}} per period are needed.",
            "no_notable_change": "No notable change.",
            "volume_up": "You rode {{pct}} % more.",
            "volume_down": "You rode {{pct}} % less.",
            "faster_similar_hr": "You ride {{delta}} km/h faster at a similar heart rate.",
            "slower_similar_hr": "You ride {{delta}} km/h slower at a similar heart rate.",
            "faster": "Your average speed went up by {{delta}} km/h.",
            "slower": "Your average speed went down by {{delta}} km/h.",
            "efficiency_up": "Your efficiency (speed per heartbeat) went up by {{pct}} %.",
            "efficiency_down": "Your efficiency (speed per heartbeat) went down by {{pct}} %.",
            "best_efforts_improved": "Faster best efforts over {{distances}} km.",
            "best_efforts_worse": "Slower best efforts over {{distances}} km.",
            "fitness_up": "Your fitness (CTL) is {{delta}} points higher.",
            "fitness_down": "Your fitness (CTL) is {{delta}} points lower.",
            "consistency_up": "You were active in {{delta}} more weeks.",
            "consistency_down": "You were active in {{delta}} fewer weeks.",
        },
    },
}


def _migration_004_add_change_summary_translations(conn) -> None:
    """Legt die Texte für "Was hat sich verändert?" an; bestehende Schlüssel bleiben unangetastet."""
    inserts = {
        (lang, "progress", f"changeSummary.{key}"): value
        for lang, nested in _CHANGE_SUMMARY_TRANSLATIONS.items()
        for key, value in _flatten_translations(nested).items()
    }
    _apply_translation_changes(conn, {}, inserts)


# Monatlicher Gesamtverlauf im Fortschritts-Tab: gleitender 12-Monats-Schnitt, bester Monat, Fahrten im Tooltip
_MONTHLY_OVERVIEW_TRANSLATIONS = {
    "de": {
        "monthlyOverviewSubtitle": "Die Linie gleicht die Saison aus und zeigt, ob du übers Jahr gesehen mehr oder weniger fährst.",
        "monthlySeries": "km pro Monat",
        "rolling12Series": "Ø letzte 12 Monate",
        "bestMonth": "Bester Monat: {{km}} km",
        "tooltip": {"rides": "Fahrten", "rolling12": "Ø letzte 12 Monate"},
    },
    "en": {
        "monthlyOverviewSubtitle": "The line evens out the seasons and shows whether you ride more or less over the year.",
        "monthlySeries": "km per month",
        "rolling12Series": "Avg last 12 months",
        "bestMonth": "Best month: {{km}} km",
        "tooltip": {"rides": "Rides", "rolling12": "Avg last 12 months"},
    },
}


def _migration_005_add_monthly_overview_translations(conn) -> None:
    """Legt die Texte für den erweiterten monatlichen Gesamtverlauf an; bestehende Schlüssel bleiben."""
    inserts = {
        (lang, "progress", f"progressTab.{key}"): value
        for lang, nested in _MONTHLY_OVERVIEW_TRANSLATIONS.items()
        for key, value in _flatten_translations(nested).items()
    }
    _apply_translation_changes(conn, {}, inserts)


# Tooltip für den gestrichelten Anlauf des 12-Monats-Schnitts (erste 11 Monate)
_TRANSLATION_INSERTS_006 = {
    ("de", "progress", "progressTab.tooltip.rollingPartial"): "Ø der ersten {{count}} Monate",
    ("en", "progress", "progressTab.tooltip.rollingPartial"): "Avg of the first {{count}} months",
}


def _migration_006_add_rolling_partial_tooltip(conn) -> None:
    """Legt den Tooltip-Text für den Anlauf des 12-Monats-Schnitts an."""
    _apply_translation_changes(conn, {}, _TRANSLATION_INSERTS_006)


# Demo-Modus: Karte in den Einstellungen, Hinweis auf der Import-Seite, Banner über jeder Seite
_DEMO_MODE_TRANSLATIONS = {
    "de": {
        "settings": {
            "title": "Demo-Modus",
            "subtitle": "Zeigt WattLoom mit erfundenen Beispieldaten. Deine eigenen Daten bleiben unverändert und sind nach dem Ausschalten wieder da.",
            "enable": "Demo-Modus einschalten",
            "disable": "Demo-Modus ausschalten",
            "switching": "Schalte um…",
            "activeHint": "Aktiv: Du siehst gerade Beispieldaten. Import ist gesperrt. Änderungen landen nur in den Beispieldaten und werden beim nächsten Einschalten verworfen.",
            "genericError": "Umschalten fehlgeschlagen",
            "importBlocked": "Im Demo-Modus ist der Import gesperrt. Schalte den Demo-Modus in den Einstellungen aus, um deine eigenen Daten zu importieren.",
        },
        "common": {
            "text": "Demo-Modus: Du siehst Beispieldaten, nicht deine eigenen.",
            "disable": "Ausschalten",
        },
    },
    "en": {
        "settings": {
            "title": "Demo mode",
            "subtitle": "Shows WattLoom with made-up sample data. Your own data stays untouched and is back as soon as you switch it off.",
            "enable": "Turn on demo mode",
            "disable": "Turn off demo mode",
            "switching": "Switching…",
            "activeHint": "Active: you are looking at sample data. Import is disabled. Changes only affect the sample data and are discarded the next time you turn it on.",
            "genericError": "Switching failed",
            "importBlocked": "Import is disabled in demo mode. Turn off demo mode in the settings to import your own data.",
        },
        "common": {
            "text": "Demo mode: you are looking at sample data, not your own.",
            "disable": "Turn off",
        },
    },
}
_DEMO_MODE_KEY_PREFIX = {"settings": "demoMode", "common": "demoBanner"}


def _migration_007_add_demo_mode_translations(conn) -> None:
    """Legt die Texte für den Demo-Modus an; bestehende Schlüssel bleiben unangetastet."""
    inserts = {
        (lang, ns, f"{_DEMO_MODE_KEY_PREFIX[ns]}.{key}"): value
        for lang, namespaces in _DEMO_MODE_TRANSLATIONS.items()
        for ns, texts in namespaces.items()
        for key, value in texts.items()
    }
    _apply_translation_changes(conn, {}, inserts)


# Temperaturverlauf-Chart auf der Aktivitäts-Detailseite (nur sichtbar, wenn die FIT-Datei Temperatur mitliefert)
_TRANSLATION_INSERTS_008 = {
    ("de", "activitydetail", "charts.tempTitle"): "Temperatur",
    ("de", "activitydetail", "charts.tooltip.temp"): "Temperatur",
    ("en", "activitydetail", "charts.tempTitle"): "Temperature",
    ("en", "activitydetail", "charts.tooltip.temp"): "Temperature",
}


def _migration_008_add_temp_chart_translations(conn) -> None:
    """Legt die Texte für das Temperaturprofil an; bestehende Schlüssel bleiben unangetastet."""
    _apply_translation_changes(conn, {}, _TRANSLATION_INSERTS_008)


# Texte zur Kettenpflege, die im Seed fehlten – Neuinstallationen zeigten den rohen Schlüssel
_TRANSLATION_INSERTS_009 = {
    ("de", "dashboard", "wear.maintenanceDue"): "Kettenpflege fällig",
    ("de", "settings", "appConfig.chainMaintenanceKmLabel"): "Ketten-Pflegeintervall",
    ("de", "settings", "appConfig.chainMaintenanceKmHint"): "Nach so vielen km seit der letzten Pflege gilt die Kette als reinigungs-/ölbedürftig",
    ("de", "settings", "appConfig.errors.chainMaintenanceKmRange"): "Ketten-Pflegeintervall: 50 – 1000 km",
    ("de", "settings", "units.km"): "km",
    ("en", "dashboard", "wear.maintenanceDue"): "Chain maintenance due",
    ("en", "settings", "appConfig.chainMaintenanceKmLabel"): "Chain maintenance interval",
    ("en", "settings", "appConfig.chainMaintenanceKmHint"): "After this many km since the last cleaning/oiling, the chain is due for maintenance",
    ("en", "settings", "appConfig.errors.chainMaintenanceKmRange"): "Chain maintenance interval: 50 – 1000 km",
    ("en", "settings", "units.km"): "km",
}


def _migration_009_add_chain_maintenance_translations(conn) -> None:
    """Legt die fehlenden Texte zur Kettenpflege an; bestehende Schlüssel bleiben unangetastet."""
    _apply_translation_changes(conn, {}, _TRANSLATION_INSERTS_009)


# Texte, die dem tatsächlichen Verhalten widersprachen (Kartenfarben, Reimport, Reset)
_TRANSLATION_UPDATES_010 = {
    ("de", "calculations", "mapSpeed.intro"): (
        "Die Route wird in Segmente gleicher Farbe aufgeteilt. Langsam = Blau, schnell = Rot.",
        "Die Route wird in Segmente gleicher Farbe aufgeteilt. Langsam = Grün, schnell = Rot.",
    ),
    ("de", "calculations", "mapSpeed.colorModelFormula"): (
        "HSL(240 − t·240, 80%, 55%) mit t = (v − v_min) / (v_max − v_min)",
        "HSL(120 − t·120, 90%, 50%) mit t = (v − v_min) / (v_max − v_min)",
    ),
    ("de", "settings", "import.confirmTextIntro"): (
        "Ein erneuter Import dupliziert Track-Punkte, Laps und Streckenvergleiche.",
        "Bereits importierte Fahrten werden neu eingelesen und nicht doppelt angelegt. Gelöschte Strava-Fahrten kommen zurück, wenn sie im Export stehen.",
    ),
    ("de", "settings", "reset.confirmText"): (
        "Alle importierten Daten werden unwiderruflich gelöscht. Wirklich fortfahren?",
        "Alle Fahrten aus dem ZIP-Import und alle anderen Sportarten werden gelöscht. Wirklich fortfahren?",
    ),
    ("de", "settings", "reset.subtitle"): (
        "Löscht alle Aktivitäten, Tracks, Laps und Bikes – persönliche Einstellungen bleiben erhalten.",
        "Löscht alle Fahrten aus dem ZIP-Import und alle anderen Sportarten. Einzeln importierte Fahrten, Bikes und Einstellungen bleiben erhalten.",
    ),
    ("en", "calculations", "mapSpeed.intro"): (
        "The route is split into segments of equal color. Slow = blue, fast = red.",
        "The route is split into segments of equal color. Slow = green, fast = red.",
    ),
    ("en", "calculations", "mapSpeed.colorModelFormula"): (
        "HSL(240 − t·240, 80%, 55%) with t = (v − v_min) / (v_max − v_min)",
        "HSL(120 − t·120, 90%, 50%) with t = (v − v_min) / (v_max − v_min)",
    ),
    ("en", "settings", "import.confirmTextIntro"): (
        "A repeated import duplicates track points, laps and route comparisons.",
        "Rides that were already imported are read in again, not duplicated. Deleted Strava rides come back if they are in the export.",
    ),
    ("en", "settings", "reset.confirmText"): (
        "All imported data will be permanently deleted. Really continue?",
        "All rides from the ZIP import and all other sports will be deleted. Really continue?",
    ),
    ("en", "settings", "reset.subtitle"): (
        "Deletes all activities, tracks, laps and bikes – personal settings are kept.",
        "Deletes all rides from the ZIP import and all other sports. Individually imported rides, bikes and settings are kept.",
    ),
}


def _migration_010_correct_outdated_texts(conn) -> None:
    """Korrigiert überholte Texte und entfernt die Empfehlung, vor einem Reimport zurückzusetzen."""
    _apply_translation_changes(conn, _TRANSLATION_UPDATES_010, {})
    conn.execute(
        "DELETE FROM translations WHERE ns = 'settings' AND key IN "
        "('import.confirmTextBeforeStrong', 'import.confirmTextStrong', 'import.confirmTextAfterStrong')"
    )


_TRANSLATION_INSERTS_011 = {
    ("de", "bikes", "componentRow.confirmDeleteQuestion"): "Teil endgültig löschen? Es gilt dann als entsorgt.",
    ("de", "bikes", "componentRow.confirmDeleteYes"): "Ja, löschen",
    ("en", "bikes", "componentRow.confirmDeleteQuestion"): "Permanently delete this part? It will then count as disposed of.",
    ("en", "bikes", "componentRow.confirmDeleteYes"): "Yes, delete",
}


def _migration_011_add_component_delete_confirmation(conn) -> None:
    """Legt die Texte der Rückfrage vor dem Löschen einer Komponente an."""
    _apply_translation_changes(conn, {}, _TRANSLATION_INSERTS_011)


# Update-Prüfung: Karte in den Einstellungen, Hinweis neben der Versionsnummer in der Sidebar
_TRANSLATION_INSERTS_012 = {
    ("de", "settings", "updateCheck.title"): "Updates",
    ("de", "settings", "updateCheck.subtitle"): "Fragt einmal am Tag bei GitHub nach, ob es eine neue Version gibt. Deine Daten werden dabei nicht übertragen. Installiert wird nichts automatisch.",
    ("de", "settings", "updateCheck.enableLabel"): "Automatisch nach Updates suchen",
    ("de", "settings", "updateCheck.checkNow"): "Jetzt prüfen",
    ("de", "settings", "updateCheck.checking"): "Prüfe…",
    ("de", "settings", "updateCheck.upToDate"): "WattLoom {{version}} ist aktuell.",
    ("de", "settings", "updateCheck.available"): "Version {{version}} ist verfügbar",
    ("de", "settings", "updateCheck.failed"): "Prüfung nicht möglich. Besteht eine Internetverbindung?",
    ("de", "common", "updateCheck.available"): "v{{version}} verfügbar",
    ("en", "settings", "updateCheck.title"): "Updates",
    ("en", "settings", "updateCheck.subtitle"): "Asks GitHub once a day whether there is a new version. None of your data is sent. Nothing is installed automatically.",
    ("en", "settings", "updateCheck.enableLabel"): "Check for updates automatically",
    ("en", "settings", "updateCheck.checkNow"): "Check now",
    ("en", "settings", "updateCheck.checking"): "Checking…",
    ("en", "settings", "updateCheck.upToDate"): "WattLoom {{version}} is up to date.",
    ("en", "settings", "updateCheck.available"): "Version {{version}} is available",
    ("en", "settings", "updateCheck.failed"): "Could not check for updates. Are you connected to the internet?",
    ("en", "common", "updateCheck.available"): "v{{version}} available",
}


def _migration_012_add_update_check_translations(conn) -> None:
    """Legt die Texte der Update-Prüfung an; bestehende Schlüssel bleiben unangetastet."""
    _apply_translation_changes(conn, {}, _TRANSLATION_INSERTS_012)


# Ordner-Importe: Karte auf der Import-Seite, Banner bei fehlgeschlagenen Dateien
_TRANSLATION_INSERTS_013 = {
    ("de", "settings", "folderImport.title"): "Importe aus dem Sync-Ordner",
    ("de", "settings", "folderImport.subtitle"): "Diese Dateien hat WattLoom automatisch aus dem Ordner „sync“ verarbeitet.",
    ("de", "settings", "folderImport.statusImported"): "Importiert",
    ("de", "settings", "folderImport.statusDuplicate"): "Schon vorhanden",
    ("de", "settings", "folderImport.statusFailed"): "Fehlgeschlagen",
    ("de", "settings", "folderImport.open"): "Aktivität öffnen →",
    ("de", "settings", "folderImport.unreadable"): "Die Datei konnte nicht gelesen werden. Vermutlich ist sie beschädigt.",
    ("de", "settings", "folderImport.failedHint"): "Fehlgeschlagene Dateien liegen im Ordner „sync/failed“. Lege sie zurück in „sync“, um es noch einmal zu versuchen.",
    ("de", "settings", "folderImport.acknowledge"): "Verstanden",
    ("de", "settings", "folderImport.acknowledgeFailed"): "Speichern fehlgeschlagen",
    ("de", "common", "folderImportBanner.text"): "Nicht importierte Dateien aus dem Sync-Ordner: {{number}}",
    ("de", "common", "folderImportBanner.details"): "Details ansehen",
    ("en", "settings", "folderImport.title"): "Imports from the sync folder",
    ("en", "settings", "folderImport.subtitle"): "WattLoom processed these files automatically from the “sync” folder.",
    ("en", "settings", "folderImport.statusImported"): "Imported",
    ("en", "settings", "folderImport.statusDuplicate"): "Already imported",
    ("en", "settings", "folderImport.statusFailed"): "Failed",
    ("en", "settings", "folderImport.open"): "Open activity →",
    ("en", "settings", "folderImport.unreadable"): "The file could not be read. It is probably damaged.",
    ("en", "settings", "folderImport.failedHint"): "Failed files are in the “sync/failed” folder. Put them back into “sync” to try again.",
    ("en", "settings", "folderImport.acknowledge"): "Got it",
    ("en", "settings", "folderImport.acknowledgeFailed"): "Saving failed",
    ("en", "common", "folderImportBanner.text"): "Files from the sync folder that were not imported: {{number}}",
    ("en", "common", "folderImportBanner.details"): "View details",
}


def _migration_013_add_folder_import_translations(conn) -> None:
    """Legt die Texte der Ordner-Import-Anzeige an; bestehende Schlüssel bleiben unangetastet."""
    _apply_translation_changes(conn, {}, _TRANSLATION_INSERTS_013)


# Gesamtwerte zählen Workouts mit: neue Aufteilungs-Texte, aus "Fahrzeit" wird "Trainingszeit"
_TRANSLATION_UPDATES_014 = {
    ("de", "dashboard", "kpi.movingTime"): ("Fahrzeit", "Trainingszeit"),
    ("de", "progress", "changeSummary.metrics.hours"): ("Fahrzeit", "Trainingszeit"),
    ("en", "dashboard", "kpi.movingTime"): ("Riding Time", "Training Time"),
    ("en", "progress", "changeSummary.metrics.hours"): ("Riding time", "Training time"),
}
_TRANSLATION_INSERTS_014 = {
    ("de", "common", "training.countSplit"): "Radtouren: {{rides}} · Workouts: {{workouts}}",
    ("de", "common", "training.hoursSplit"): "Radfahren: {{rides}} h · Workouts: {{workouts}} h",
    ("de", "progress", "changeSummary.metrics.workouts"): "Workouts",
    ("de", "progress", "changeSummary.metrics.workoutHours"): "davon Workouts",
    ("de", "calendar", "workoutCount_one"): "{{count}} Workout",
    ("de", "calendar", "workoutCount_other"): "{{count}} Workouts",
    ("en", "common", "training.countSplit"): "Rides: {{rides}} · Workouts: {{workouts}}",
    ("en", "common", "training.hoursSplit"): "Cycling: {{rides}} h · Workouts: {{workouts}} h",
    ("en", "progress", "changeSummary.metrics.workouts"): "Workouts",
    ("en", "progress", "changeSummary.metrics.workoutHours"): "of which workouts",
    ("en", "calendar", "workoutCount_one"): "{{count}} workout",
    ("en", "calendar", "workoutCount_other"): "{{count}} workouts",
}


def _migration_014_add_workout_totals_translations(conn) -> None:
    """Legt die Texte für Gesamtwerte inkl. Workouts an und passt die Zeit-Beschriftungen an."""
    _apply_translation_changes(conn, _TRANSLATION_UPDATES_014, _TRANSLATION_INSERTS_014)


# Reihenfolge = Versionsnummer. Nur anhängen, nie umnummerieren oder entfernen – PRAGMA user_version
# bestehender DBs zeigt auf diese Nummern.
_MIGRATIONS = [
    (1, _migration_001_rename_german_translation_namespaces),
    (2, _migration_002_mark_estimates_and_drop_fitness_levels),
    (3, _migration_003_clarify_fitness_periods),
    (4, _migration_004_add_change_summary_translations),
    (5, _migration_005_add_monthly_overview_translations),
    (6, _migration_006_add_rolling_partial_tooltip),
    (7, _migration_007_add_demo_mode_translations),
    (8, _migration_008_add_temp_chart_translations),
    (9, _migration_009_add_chain_maintenance_translations),
    (10, _migration_010_correct_outdated_texts),
    (11, _migration_011_add_component_delete_confirmation),
    (12, _migration_012_add_update_check_translations),
    (13, _migration_013_add_folder_import_translations),
    (14, _migration_014_add_workout_totals_translations),
]


def _run_migrations(conn, migrations=_MIGRATIONS) -> None:
    """Führt alle Migrationen mit einer Nummer größer als PRAGMA user_version aus, aufsteigend.
    Jede Migration läuft samt Versions-Update in einer eigenen Transaktion: schlägt sie fehl,
    wird sie zurückgerollt, user_version bleibt auf dem letzten erfolgreichen Stand und der
    nächste Start versucht es erneut. Der Fehler wird weitergereicht, damit das Backend nicht mit
    halb migriertem Schema startet."""
    current_version = conn.execute("PRAGMA user_version").fetchone()[0]
    for version, migration in sorted(migrations, key=lambda m: m[0]):
        if version <= current_version:
            continue
        # Explizites BEGIN: sqlite3 öffnet implizit nur vor DML eine Transaktion, ALTER TABLE & Co.
        # liefen sonst im Autocommit und ließen sich bei einem Fehler nicht zurückrollen
        conn.execute("BEGIN")
        try:
            migration(conn)
            # PRAGMA akzeptiert keine Parameter-Platzhalter – version ist ein int aus _MIGRATIONS
            conn.execute(f"PRAGMA user_version = {int(version)}")
            conn.commit()
        except Exception:
            conn.rollback()
            raise


def _migrate_onboarding_flag(conn) -> None:
    """Markiert bestehende Installationen (schon Aktivitäten oder Bikes vorhanden) automatisch
    als onboarded, damit der neue Setup-Wizard nur bei einer wirklich leeren, frischen DB
    (Docker-Erststart, neuer Selbst-Hoster) erscheint und nicht rückwirkend bestehende Nutzer
    durch den Wizard zwingt. Bewusst NICHT über "config nicht leer" geprüft –
    init_db() selbst schreibt vorher schon eigene Migrations-Marker (migrated_i18n_sport_codes
    u.ä.) in config, die sonst jede frische Installation fälschlich als "bestehend" einstufen
    würden."""
    exists = conn.execute("SELECT 1 FROM config WHERE key = 'onboarding_completed'").fetchone()
    if exists:
        return
    already_used = conn.execute(
        "SELECT EXISTS(SELECT 1 FROM activities) OR EXISTS(SELECT 1 FROM bikes)"
    ).fetchone()[0]
    if already_used:
        conn.execute(
            "INSERT INTO config(key, value) VALUES('onboarding_completed', '1')"
        )


def _flatten_translations(obj: dict, prefix: str = "") -> dict[str, str]:
    flat: dict[str, str] = {}
    for k, v in obj.items():
        dotted_key = f"{prefix}.{k}" if prefix else k
        if isinstance(v, dict):
            flat.update(_flatten_translations(v, dotted_key))
        else:
            flat[dotted_key] = v
    return flat


def _seed_translations_if_empty(conn) -> None:
    """Befüllt eine frische Installation (neue Kunden-DB, kein seed_translations.py mehr)
    mit den DE/EN-Übersetzungen aus backend/seed_data/ – sonst bliebe die
    komplette UI ohne jeden Text, da translations die einzige Quelle für i18next ist (siehe
    backend/api/translations.py). Läuft nur, wenn die Tabelle wirklich leer ist, überschreibt
    also nie eigene Anpassungen/importierte Sprachen."""
    count = conn.execute("SELECT COUNT(*) FROM translations").fetchone()[0]
    if count > 0:
        return

    for lang in ("de", "en"):
        seed_file = SEED_DATA_DIR / f"translations_{lang}.json"
        if not seed_file.is_file():
            continue
        payload = json.loads(seed_file.read_text(encoding="utf-8"))
        for ns, nested in payload.items():
            for key, value in _flatten_translations(nested).items():
                conn.execute(
                    "INSERT INTO translations(lang, ns, key, value) VALUES (?, ?, ?, ?)",
                    (lang, ns, key, json.dumps(value)),
                )
    conn.commit()

    db_info = conn.execute("PRAGMA database_list").fetchone()
    db_name = db_info[2] if db_info and db_info[2] else ":memory:"
    print(f"DB initialisiert: {db_name}")


if __name__ == "__main__":
    init_db()
