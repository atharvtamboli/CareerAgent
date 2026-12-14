import logging
import os
from collections.abc import AsyncGenerator

import anyio
from fastapi import APIRouter, Request, Response
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser

from api.bloom.errors import ResumeError
from api.bloom.limits import MAX_FILE_BYTES, MAX_REQUEST_BYTES
from api.bloom.schemas.resumes import ErrorResponse, ExtractedResume
from api.bloom.services.resumes import extract_resume

router = APIRouter(prefix="/api/v1/resumes", tags=["resumes"])
logger = logging.getLogger(__name__)


class ResumeFormParser(MultiPartParser):
    # The bounded stream keeps private uploads in RAM, including files over 1 MiB.
    spool_max_size = MAX_REQUEST_BYTES

    def __init__(self, request: Request):
        self.complete = False
        super().__init__(
            request.headers, self.bounded_body(request), max_files=1, max_fields=0
        )

    def on_end(self) -> None:
        self.complete = True

    async def bounded_body(self, request: Request) -> AsyncGenerator[bytes, None]:
        size = 0
        async for chunk in request.stream():
            size += len(chunk)
            if size > MAX_REQUEST_BYTES:
                raise ResumeError(
                    "request_too_large",
                    "The upload exceeds the request size limit.",
                    413,
                )
            yield chunk
        # python-multipart accepts a missing closing boundary at end of stream.
        if not self.complete:
            raise MultiPartException("Incomplete upload.")


async def read_upload(request: Request) -> tuple[str, str, bytes]:
    if (
        request.headers.get("content-type", "").partition(";")[0].strip().lower()
        != "multipart/form-data"
    ):
        raise ResumeError(
            "unsupported_request", "Use multipart/form-data with one file field.", 415
        )
    try:
        with anyio.fail_after(30):
            form = await ResumeFormParser(request).parse()
    except MultiPartException:
        raise ResumeError(
            "invalid_form", "Supply exactly one PDF in the file field.", 400
        ) from None
    except TimeoutError:
        raise ResumeError(
            "upload_timeout", "The upload timed out. Try again.", 408
        ) from None
    try:
        file = form.get("file")
        if not isinstance(file, UploadFile):
            raise ResumeError("missing_file", "Supply a PDF in the file field.", 400)
        return (
            file.filename or "",
            file.content_type or "",
            await file.read(MAX_FILE_BYTES + 1),
        )
    finally:
        await form.close()


upload_options = dict(
    responses={
        status: {"model": ErrorResponse} for status in (400, 408, 413, 415, 422, 503)
    },
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "multipart/form-data": {
                    "schema": {
                        "type": "object",
                        "required": ["file"],
                        "properties": {"file": {"type": "string", "format": "binary"}},
                    }
                }
            },
        }
    },
)


@router.post("/extract", response_model=ExtractedResume, **upload_options)
async def extract(request: Request, response: Response) -> ExtractedResume:
    """Extract selectable text from a resume for the current request.

    Anonymous parsing is a development convenience: the signed-in workspace
    endpoints (/me/resume, /resumes/review) do the same work per account with a
    per-user throttle. In production this unauthenticated parser is not served.
    """
    if os.getenv("CAREER_ENV") == "production":
        raise ResumeError("not_found", "Not found", 404)
    return await parse_upload(request, response)


async def parse_upload(request: Request, response: Response) -> ExtractedResume:
    slots = request.app.state.upload_slots
    try:
        slots.acquire_nowait()
    except anyio.WouldBlock:
        raise ResumeError(
            "busy", "Resume extraction is busy. Retry shortly.", 503
        ) from None
    try:
        filename, media_type, data = await read_upload(request)
        result = await extract_resume(filename, media_type, data)
    finally:
        slots.release()
    response.headers["Cache-Control"] = "no-store"
    logger.info("resume_extracted")
    return result
