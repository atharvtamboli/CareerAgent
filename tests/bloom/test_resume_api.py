import logging

import anyio
import pytest

from api.bloom.limits import (
    MAX_CONCURRENT_UPLOADS,
    MAX_FILE_BYTES,
    MAX_PAGES,
    MAX_REQUEST_BYTES,
)
from api.bloom.services import resumes

pytestmark = pytest.mark.anyio
URL = "/api/v1/resumes/extract"


async def upload(client, data, filename="resume.pdf", mime="application/pdf"):
    return await client.post(URL, files={"file": (filename, data, mime)})


def assert_error(response, status, code):
    assert response.status_code == status, response.text
    assert response.json()["code"] == code
    assert set(response.json()) == {"code", "message"}
    assert response.headers["cache-control"] == "no-store"


async def test_health_and_openapi(client):
    assert (await client.get("/health")).json() == {"status": "ok"}
    spec = (await client.get("/openapi.json")).json()
    content = spec["paths"][URL]["post"]["requestBody"]["content"]
    assert content["multipart/form-data"]["schema"]["required"] == ["file"]


async def test_extract_hidden_in_production(client, pdf, monkeypatch):
    monkeypatch.setenv("CAREER_ENV", "production")
    assert_error(await upload(client, pdf("Synthetic Student")), 404, "not_found")


async def test_pages_in_order_and_private_response(client, pdf, caplog):
    caplog.set_level(logging.INFO)
    response = await upload(
        client, pdf("Synthetic Student", "", "Campus project"), "PrivateName.PDF"
    )
    assert response.status_code == 200, response.text
    assert response.json() == {
        "text": "Synthetic Student\n\n\n\nCampus project",
        "page_count": 3,
        "pages_without_text": [2],
    }
    assert response.headers["cache-control"] == "no-store"
    assert "resume_extracted" in caplog.text
    assert "Synthetic Student" not in caplog.text
    assert "PrivateName" not in caplog.text


@pytest.mark.parametrize(
    ("filename", "mime", "data", "status", "code"),
    [
        ("resume.doc", "application/pdf", b"data", 415, "unsupported_file"),
        ("resume.pdf", "text/plain", b"data", 415, "unsupported_file"),
        ("resume.pdf", "application/pdf", b"", 422, "empty_file"),
        ("resume.pdf", "application/pdf", b"plain text", 415, "invalid_signature"),
        ("resume.pdf", "application/pdf", b"%PDF-1.7\n", 422, "malformed_pdf"),
        (
            "resume.pdf",
            "application/pdf",
            b"%PDF-1.7\nPrivateText\n%%EOF",
            422,
            "malformed_pdf",
        ),
    ],
)
async def test_file_validation(client, filename, mime, data, status, code):
    response = await upload(client, data, filename, mime)
    assert_error(response, status, code)
    assert "PrivateText" not in response.text


async def test_valid_file_at_size_limit(client, pdf):
    data = pdf("Project")
    # Whitespace following the end marker is valid PDF padding.
    response = await upload(client, data.ljust(MAX_FILE_BYTES))
    assert response.status_code == 200, response.text
    assert response.json()["text"] == "Project"


async def test_file_over_limit(client):
    assert_error(
        await upload(client, b"x" * (MAX_FILE_BYTES + 1)), 413, "file_too_large"
    )


async def test_streamed_request_has_hard_limit(client):
    async def body():
        yield b'--b\r\nContent-Disposition: form-data; name="file"; filename="r.pdf"\r\n\r\n'
        for _ in range(MAX_REQUEST_BYTES // 65536 + 1):
            yield b"x" * 65536
        yield b"\r\n--b--\r\n"

    response = await client.post(
        URL, content=body(), headers={"Content-Type": "multipart/form-data; boundary=b"}
    )
    assert_error(response, 413, "request_too_large")


async def test_encrypted_document(client, pdf):
    assert_error(
        await upload(client, pdf("private", password="synthetic")), 422, "encrypted_pdf"
    )


async def test_pages_without_text(client, pdf):
    assert_error(await upload(client, pdf("", "")), 422, "no_text")


async def test_image_only_resume(client, pdf):
    assert_error(await upload(client, pdf(None)), 422, "no_text")


async def test_incomplete_form(client, pdf):
    body = (
        b'--b\r\nContent-Disposition: form-data; name="file"; filename="r.pdf"\r\n\r\n'
    )
    body += pdf("Sample") + b"\r\n--b\r\n"
    response = await client.post(
        URL, content=body, headers={"Content-Type": "multipart/form-data; boundary=b"}
    )
    assert_error(response, 400, "invalid_form")


async def test_page_limit(client, pdf):
    assert_error(
        await upload(client, pdf(*([""] * (MAX_PAGES + 1)))), 413, "too_many_pages"
    )


async def test_text_limit(client, pdf):
    data = pdf(*(["x" * 5001] * 20))
    assert_error(await upload(client, data), 413, "too_much_text")


async def test_wrong_envelope(client):
    assert_error(
        await client.post(URL, json={"file": "sample"}), 415, "unsupported_request"
    )


async def test_missing_boundary(client):
    response = await client.post(
        URL, content=b"resume", headers={"Content-Type": "multipart/form-data"}
    )
    assert_error(response, 400, "invalid_form")


async def test_wrong_field_name(client):
    response = await client.post(
        URL, files={"resume": ("r.pdf", b"data", "application/pdf")}
    )
    assert_error(response, 400, "missing_file")


async def test_multiple_files(client):
    response = await client.post(
        URL, files=[("file", ("a.pdf", b"a")), ("file", ("b.pdf", b"b"))]
    )
    assert_error(response, 400, "invalid_form")


async def test_worker_deadline_releases_slot(client, app, pdf, monkeypatch):
    async def slow_worker(*args, **kwargs):
        await anyio.sleep_forever()

    monkeypatch.setattr(resumes.anyio, "run_process", slow_worker)
    monkeypatch.setattr(resumes, "PARSE_SECONDS", 0.02)
    assert_error(await upload(client, pdf("Document")), 422, "parse_timeout")
    assert app.state.upload_slots.borrowed_tokens == 0


async def test_full_capacity_returns_busy(client, app):
    slots = app.state.upload_slots
    for token in range(MAX_CONCURRENT_UPLOADS):
        slots.acquire_on_behalf_of_nowait(token)
    try:
        assert_error(await upload(client, b""), 503, "busy")
    finally:
        for token in range(MAX_CONCURRENT_UPLOADS):
            slots.release_on_behalf_of(token)
