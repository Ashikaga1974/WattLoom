"""
Starttest für den PyInstaller-Build: startet das fertige Programm wie ein Nutzer und prüft,
ob Oberfläche und API antworten, die Version stimmt und die DB im Nutzerverzeichnis landet.
Läuft im Release-Workflow für Windows und Linux, nur mit der Standardbibliothek.

Arbeitet auf einer Kopie in einem Temp-Ordner – der Start legt download/ und sync/ neben dem
Programm an, die nicht im Release-Archiv landen sollen. Echte Nutzerdaten bleiben unberührt.

Nutzung:
    python scripts/smoke_test_build.py dist/WattLoom
"""
import argparse
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PORT = 8000  # fest in launcher.py
BASE_URL = f"http://localhost:{PORT}"
START_TIMEOUT_S = 60


def expected_version() -> str:
    """Liest die Version aus backend/main.py, ohne das Modul zu importieren (würde die DB anlegen)."""
    source = (REPO_ROOT / "backend" / "main.py").read_text(encoding="utf-8")
    match = re.search(r'FastAPI\([^)]*version="([^"]+)"', source)
    if not match:
        raise SystemExit("Version in backend/main.py nicht gefunden")
    return match.group(1)


def is_port_in_use() -> bool:
    """True, wenn schon etwas auf dem Port antwortet – der Test würde sonst die falsche Instanz prüfen."""
    with socket.socket() as probe:
        probe.settimeout(1)
        return probe.connect_ex(("127.0.0.1", PORT)) == 0


def fetch(path: str) -> str:
    with urllib.request.urlopen(BASE_URL + path, timeout=5) as response:
        return response.read().decode("utf-8")


def wait_until_ready(process: subprocess.Popen) -> None:
    """Wartet auf die erste Antwort; bricht ab, wenn das Programm vorher endet oder zu lange braucht."""
    deadline = time.monotonic() + START_TIMEOUT_S
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"Programm beendet mit Code {process.returncode}")
        try:
            fetch("/openapi.json")
            return
        except OSError:
            time.sleep(0.5)
    raise RuntimeError(f"Keine Antwort nach {START_TIMEOUT_S} s")


def check_running_app(user_data_base: Path) -> None:
    version = json.loads(fetch("/openapi.json"))["info"]["version"]
    if version != expected_version():
        raise RuntimeError(f"Version {version} statt {expected_version()}")

    page = fetch("/")
    assets = re.findall(r'(?:src|href)="(/assets/[^"]+)"', page)
    if 'id="root"' not in page or not assets:
        raise RuntimeError("Startseite liefert nicht die gebaute Oberfläche")
    for asset in assets:
        fetch(asset)

    json.loads(fetch("/settings"))
    database = user_data_base / "WattLoom" / "data" / "mybiking.db"
    if not database.is_file():
        raise RuntimeError(f"Datenbank fehlt unter {database}")


def run_smoke_test(build_dir: Path) -> None:
    if is_port_in_use():
        raise SystemExit(f"Port {PORT} ist belegt – laufendes WattLoom zuerst beenden")

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        app_dir = Path(tmp) / "app"
        user_data_base = Path(tmp) / "userdata"
        user_data_base.mkdir()
        shutil.copytree(build_dir, app_dir, symlinks=True)

        env = {**os.environ, "APPDATA": str(user_data_base), "XDG_DATA_HOME": str(user_data_base)}
        env.pop("WATTLOOM_DATA_DIR", None)
        if sys.platform != "win32":
            env.setdefault("BROWSER", "true")  # `true` statt eines echten Browsers

        executable = app_dir / ("WattLoom.exe" if sys.platform == "win32" else "WattLoom")
        log_path = Path(tmp) / "output.log"
        with log_path.open("wb") as log:
            process = subprocess.Popen([str(executable)], cwd=app_dir, env=env, stdout=log, stderr=subprocess.STDOUT)
            try:
                wait_until_ready(process)
                check_running_app(user_data_base)
            except (OSError, RuntimeError, ValueError, KeyError) as error:
                print(log_path.read_text(encoding="utf-8", errors="replace"))
                raise SystemExit(f"Starttest fehlgeschlagen: {error}") from error
            finally:
                process.terminate()
                try:
                    process.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
    print(f"Starttest ok: Version {expected_version()}")


if __name__ == "__main__":
    # Windows-Konsole (cp1252) kann evtl. nicht jedes Zeichen aus dem Programm-Log ausgeben
    sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build_dir", type=Path, help="Ordner mit dem fertigen Build, z.B. dist/WattLoom")
    run_smoke_test(parser.parse_args().build_dir)
