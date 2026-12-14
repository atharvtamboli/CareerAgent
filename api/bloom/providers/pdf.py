from io import BytesIO

from pypdf import PdfReader

from api.bloom.errors import ResumeError
from api.bloom.limits import MAX_PAGES, MAX_TEXT_CHARS
from api.bloom.schemas.resumes import ExtractedResume


def extract_pdf(data: bytes) -> ExtractedResume:
    """Read page text only. PDF actions, attachments and links are never followed."""
    try:
        reader = PdfReader(BytesIO(data), strict=True)
        if reader.is_encrypted:
            raise ResumeError(
                "encrypted_pdf", "Upload a PDF without password protection."
            )
        count = len(reader.pages)
        if count > MAX_PAGES:
            raise ResumeError(
                "too_many_pages",
                f"Upload a resume with at most {MAX_PAGES} pages.",
                413,
            )
        pages = []
        empty_pages = []
        length = 0
        for number, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()
            if not text:
                empty_pages.append(number)
            length += len(text) + (2 if pages else 0)
            if length > MAX_TEXT_CHARS:
                raise ResumeError(
                    "too_much_text", "The extracted resume exceeds the text limit.", 413
                )
            pages.append(text)
        if count == len(empty_pages):
            raise ResumeError(
                "no_text", "Export a PDF with selectable text or apply OCR and retry."
            )
        return ExtractedResume(
            text="\n\n".join(pages), page_count=count, pages_without_text=empty_pages
        )
    except ResumeError:
        raise
    except Exception:
        # Parser exceptions can include fragments of the private document.
        raise ResumeError(
            "malformed_pdf", "The PDF could not be read. Re-export it and retry."
        ) from None


if __name__ == "__main__":
    import sys, json
    from core.sandbox import limit_child

    # anyio.run_process has no preexec hook, so the worker caps itself first.
    limit_child()
    try:
        result = extract_pdf(sys.stdin.buffer.read())
        payload = result.model_dump()
    except ResumeError as exc:
        payload = {"error": exc.args}
    sys.stdout.buffer.write(json.dumps(payload).encode())
