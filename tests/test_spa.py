"""Tests für die Auslieferung der index.html (backend/spa.py)."""
from backend.spa import index_response


def test_index_html_must_not_be_cached(tmp_path):
    index = tmp_path / "index.html"
    index.write_text("<html></html>")

    response = index_response(tmp_path)

    assert response.path == index
    assert response.headers["cache-control"] == "no-store"
    assert response.media_type == "text/html"
