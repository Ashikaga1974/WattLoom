from fastapi import APIRouter, HTTPException
from pydantic import Field, create_model
from backend.api.translations import SUPPORTED_LANGUAGES
from backend.database import db_connection

_LANGUAGE_CODES = {lang["code"] for lang in SUPPORTED_LANGUAGES}

router = APIRouter(prefix="/settings", tags=["settings"])

# Feldname → (Zieltyp, Default). Default=None bedeutet: kein Wert bis Nutzer einträgt.
_FIELDS: dict[str, tuple[type, object]] = {
    "language":            (str,   "de"),
    "weight_kg":           (float, None),
    "birth_year":          (int,   None),
    "tz_offset":           (int,   None),
    "hr_max":              (int,   185),
    "bezier_tension":      (float, 0.2),
    "sparkline_weeks":     (int,   8),
    "speed_color_buckets": (int,   20),
    "track_simplify_m":    (int,   5),
    "yearly_km_goal":      (float, None),
    "weekly_hours_goal":   (float, None),
    "default_bike_id":     (str,   "stevens"),
    "crr":                 (float, 0.004),
    "cda":                 (float, 0.32),
    "bike_kg":             (float, 8.0),
    "threshold_hr_pct":    (float, 0.85),
    "ctl_days":            (int,   42),
    "atl_days":            (int,   7),
    "max_plausible_speed_ms": (float, 25.0),
    "wear_warning_pct":    (float, 90.0),
    "path_match_radius_km": (float, 0.5),
    "comparison_simplify": (int,   20),
    "block_hours":         (int,   3),
    "volume_trend_weeks":  (int,   4),
    "chart_height_mini":   (int,   100),
    "chart_height_compact": (int,  140),
    "chart_height":        (int,   200),
    "chart_height_dense":  (int,   220),
    "comparison_colors":   (str,   "#f97316,#3b82f6,#22c55e,#a855f7,#eab308"),
    # HF-Korrektur für Sportler unter Betablockern (z.B. Bisoprolol): dämpfen den HF-Anstieg
    # unter Belastung, echte Anstrengung liegt daher oft über dem, was die HF zeigt. Rein
    # empirisch vom Nutzer selbst kalibriert (kein Ableitungsformel) – siehe zones.py.
    "hr_correction_enabled": (int,   0),
    "hr_correction_pct":     (float, 8.0),
    "hr_correction_since":   (str,   None),
    # Ketten-Pflegeintervall (Reinigen/Ölen) – unabhängig vom Verschleiß-/Austausch-Intervall
    # (km_threshold der Komponente selbst)
    "chain_maintenance_km":  (float, 300.0),
    # Erholungszeit-Schätzung pro Aktivität/Workout (grobe Heuristik, keine HRV-Messung):
    # recovery_h = recovery_base_h × (hrTSS/100) × IF^recovery_if_exponent, siehe
    # backend/api/analytics/_shared.py: estimate_recovery_hours()
    "recovery_base_h":       (float, 6.0),
    "recovery_if_exponent":  (float, 2.0),
    # Setup-Wizard beim allerersten Start (Profil + erstes Bike anlegen). Default 0 heißt
    # "Wizard noch nicht durchlaufen" – init_db() setzt das Flag für bereits bestehende
    # Installationen (vorhandene Aktivitäten/Bikes/Config) automatisch auf 1.
    "onboarding_completed":  (int,   0),
    # Tägliche Anfrage an GitHub, ob es ein neues Release gibt (backend/update_check.py)
    "update_check_enabled":  (int,   1),
}


# Fachliche Wertegrenzen (inklusiv) für physikalisch/domänenmäßig unplausible Eingaben –
# reine Typprüfung würde z.B. crr=100 oder weight_kg=-50 klaglos akzeptieren. Bewusst nur
# für Felder mit einem echten physikalisch sinnvollen Bereich, nicht für jedes Setting.
_CONSTRAINTS: dict[str, tuple[float, float]] = {
    "weight_kg":  (30, 300),      # kg, Körpergewicht
    "birth_year": (1920, 2015),   # analog zur Frontend-Validierung (PersonalDataCard.tsx)
    "hr_max":     (100, 240),     # bpm, analog zur Frontend-Validierung
    "crr":        (0.001, 0.02),  # Rollwiderstandskoeffizient, siehe power_estimator.py
    "cda":        (0.1, 1.5),     # m², Luftwiderstandsfläche
    "bike_kg":    (2, 40),        # kg, Fahrradgewicht inkl. Anbauteile
}

# Pydantic-Modell aus _FIELDS abgeleitet – Typen nur einmal definiert
SettingsUpdate = create_model(
    "SettingsUpdate",
    **{
        k: (t | None, Field(default=None, **({"ge": lo, "le": hi} if k in _CONSTRAINTS else {})))
        for k, (t, _) in _FIELDS.items()
        for (lo, hi) in [_CONSTRAINTS.get(k, (None, None))]
    },
)


def _load_settings(conn) -> dict:
    rows = conn.execute("SELECT key, value FROM config").fetchall()
    data = {r["key"]: r["value"] for r in rows}
    return {
        key: typ(data[key]) if key in data else default
        for key, (typ, default) in _FIELDS.items()
    }


@router.get("")
def get_settings():
    with db_connection() as conn:
        return _load_settings(conn)


@router.post("")
def update_settings(body: SettingsUpdate):
    if body.language is not None and body.language not in _LANGUAGE_CODES:
        raise HTTPException(status_code=400, detail={"code": "invalid_language", "message": f"language muss eine von {sorted(_LANGUAGE_CODES)} sein"})
    with db_connection() as conn:
        for key in _FIELDS:
            val = getattr(body, key, None)
            if val is not None:
                conn.execute(
                    "INSERT INTO config(key, value) VALUES(?, ?) "
                    "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                    (key, str(val)),
                )
            elif key in body.model_fields_set:
                # Explizit null → auf Default zurücksetzen (Eintrag löschen)
                conn.execute("DELETE FROM config WHERE key = ?", (key,))
        conn.commit()
        return _load_settings(conn)
