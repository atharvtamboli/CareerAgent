import anyio
from anyio import to_process

from api.bloom.errors import ResumeError
from api.bloom.limits import MAX_FILE_BYTES, PARSE_SECONDS
from api.bloom.providers.pdf import extract_pdf
from api.bloom.schemas.resumes import ExtractedResume


async def extract_resume(
    filename: str, media_type: str, data: bytes
) -> ExtractedResume:
    if not filename.lower().endswith(".pdf") or media_type.lower() != "application/pdf":
        raise ResumeError(
            "unsupported_file",
            "Select a .pdf file with media type application/pdf.",
            415,
        )
    if not data:
        raise ResumeError("empty_file", "The uploaded file is empty.")
    if len(data) > MAX_FILE_BYTES:
        raise ResumeError("file_too_large", "Upload a PDF of at most 5 MiB.", 413)
    if not data.startswith(b"%PDF-"):
        raise ResumeError(
            "invalid_signature", "The uploaded file has no PDF header.", 415
        )
    if not data.rstrip().endswith(b"%%EOF"):
        raise ResumeError(
            "malformed_pdf", "The PDF is incomplete. Re-export it and retry."
        )
    try:
        with anyio.fail_after(PARSE_SECONDS):
            return await to_process.run_sync(extract_pdf, data, cancellable=True)
    except TimeoutError:
        raise ResumeError(
            "parse_timeout", "The PDF took too long to read. Simplify it and retry."
        ) from None
    except anyio.BrokenWorkerProcess:
        raise ResumeError(
            "parse_failed", "The PDF worker stopped. Re-export the PDF and retry."
        ) from None
