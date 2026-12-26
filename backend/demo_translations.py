"""
Englische Beispielnamen für die Demo-Daten.

Der Demo-Seed ist deutsch. Bei englischer Oberfläche werden die Namen nach dem Befüllen ersetzt,
sonst stünden deutsche Fahrten, Lagerorte und Einkäufe in einer sonst englischen App.
"""
import sqlite3

_NAME_COLUMNS = [
    ("activities", "name"),
    ("other_activities", "name"),
    ("pr_events", "activity_name"),
    ("storage_locations", "name"),
    ("purchases", "name"),
    ("purchases", "notes"),
    ("bikes", "description"),
    ("custom_segments", "name"),
]

ENGLISH_NAMES = {
    "Feierabendrunde Rurtal": "After-work loop Rur valley",
    "Eifel Panorama & Höhenmeter": "Eifel panorama & climbing",
    "Grundlagenrunde Flachland": "Flat endurance ride",
    "Intervalle am Mergelland": "Mergelland intervals",
    "Sonntags-Ausfahrt Rursee": "Sunday ride Lake Rursee",
    "Gravelrunde Vennbahn & Wald": "Gravel loop Vennbahn & forest",
    "Regenerations-Spin am Abend": "Evening recovery spin",
    "Herbst-Gravel Schotter & Pfade": "Autumn gravel & trails",
    "Core & Stabi für Radsportler": "Core & stability for cyclists",
    "Werkstatt-Regal": "Workshop shelf",
    "Ersatzteilkiste Schrank": "Spare parts box",
    "KMC X11-EL Kette 11-fach Gold": "KMC X11-EL chain 11-speed gold",
    "Muc-Off C3 Ceramic Kettenöl Dry 120ml": "Muc-Off C3 Ceramic chain lube dry 120 ml",
    "Vorrat für Saison 2026": "Stock for the 2026 season",
    "Tubeless-Setup": "Tubeless setup",
    "Im Werkstattschrank": "In the workshop cabinet",
    "Aero-Rennrad für schnelle Straßenrunden": "Aero road bike for fast road rides",
    "Allwetter- & Schotterrad für Herbst und Winter": "All-weather gravel bike for autumn and winter",
    "Rursee Ufer Sprint": "Rursee shore sprint",
}


def translate_demo_names(conn: sqlite3.Connection) -> None:
    """Ersetzt die deutschen Beispielnamen in der übergebenen Demo-DB durch englische (ohne commit)."""
    for table, column in _NAME_COLUMNS:
        conn.executemany(
            f"UPDATE {table} SET {column} = ? WHERE {column} = ?",
            [(english, german) for german, english in ENGLISH_NAMES.items()],
        )
