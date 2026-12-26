from pathlib import Path

from fastapi.responses import FileResponse


def index_response(dist_dir: Path) -> FileResponse:
    """Liefert die index.html des gebauten Frontends, die der Browser nicht zwischenspeichern darf.

    Seiten und API-Endpunkte teilen sich Pfade (z.B. /activities/123). Läge die HTML-Seite im
    Browser-Cache, bekäme der fetch() der App auf denselben Pfad nach einem Reload HTML statt JSON.
    """
    return FileResponse(dist_dir / "index.html", headers={"Cache-Control": "no-store"})
