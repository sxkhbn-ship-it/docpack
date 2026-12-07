"""FastAPI TestClient coverage for the local Web UI API."""

from __future__ import annotations

from fastapi.testclient import TestClient

from docpack import __version__, web
from docpack.web import MAX_FILE_BYTES, MAX_TOTAL_BYTES, create_app


def test_index_and_health() -> None:
    client = TestClient(create_app())

    index = client.get("/")
    assert index.status_code == 200
    assert "text/html" in index.headers.get("content-type", "")
    assert "docpack" in index.text
    assert "/api/pack" in index.text

    health = client.get("/api/health")
    assert health.status_code == 200
    payload = health.json()
    assert payload["status"] == "ok"
    assert payload["version"] == __version__


def test_api_pack_multi_upload_and_same_name_isolation() -> None:
    client = TestClient(create_app())
    files = [
        ("files", ("notes.txt", b"ALPHA unique content one", "text/plain")),
        ("files", ("guide.md", b"# Beta guide\nSecond file body", "text/markdown")),
        # Same original filename as the first upload; content must not be overwritten.
        ("files", ("notes.txt", b"GAMMA unique content two", "text/plain")),
    ]
    response = client.post(
        "/api/pack",
        files=files,
        data={"output_format": "markdown"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["file_count"] == 3
    assert body["chunk_count"] >= 1
    combined = "\n".join(chunk["content"] for chunk in body["chunks"])
    assert "ALPHA unique content one" in combined
    assert "GAMMA unique content two" in combined
    assert "Second file body" in combined or "Beta guide" in combined

    relative_paths = [doc["relative_path"] for doc in body["documents"]]
    # Each same-name upload is stored in its own slot directory (f000, f002, ...).
    notes_paths = [p for p in relative_paths if p.replace("\\", "/").endswith("notes.txt")]
    assert len(notes_paths) == 2
    normalized = {p.replace("\\", "/") for p in notes_paths}
    assert len(normalized) == 2


def test_api_pack_rejects_oversize_file(monkeypatch) -> None:
    monkeypatch.setattr(web, "MAX_FILE_BYTES", 64)
    client = TestClient(create_app())
    response = client.post(
        "/api/pack",
        files=[("files", ("huge.txt", b"x" * 128, "text/plain"))],
    )
    assert response.status_code == 413
    detail = response.json()["detail"]
    assert "exceeds size limit" in detail
    assert "huge.txt" in detail


def test_api_pack_rejects_oversize_total(monkeypatch) -> None:
    monkeypatch.setattr(web, "MAX_FILE_BYTES", 64)
    monkeypatch.setattr(web, "MAX_TOTAL_BYTES", 80)
    client = TestClient(create_app())
    response = client.post(
        "/api/pack",
        files=[
            ("files", ("a.txt", b"a" * 50, "text/plain")),
            ("files", ("b.txt", b"b" * 50, "text/plain")),
        ],
    )
    assert response.status_code == 413
    assert "Total upload size exceeds limit" in response.json()["detail"]


# Imported so a typo in constant names fails at collection time.
assert MAX_FILE_BYTES > 0 and MAX_TOTAL_BYTES > MAX_FILE_BYTES
