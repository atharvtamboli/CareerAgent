import json
import logging
import os
import secrets
import traceback

# Largest request the API accepts: a 2 MiB résumé plus multipart overhead.
BODY_LIMIT = 2_162_688


def production(secret):
    hosted = os.getenv("CAREER_ENV") == "production"
    if hosted and (not secret or len(secret) < 32 or len(set(secret)) < 12):
        raise RuntimeError(
            "Generate a random CAREER_SESSION_SECRET of at least 32 characters"
        )
    return hosted


def audit(request_id, method, status):
    logging.getLogger("career").info(
        json.dumps(
            dict(
                request_id=request_id,
                method=method
                if method in {"GET", "POST", "PATCH", "DELETE", "PUT"}
                else "other",
                status=status,
            )
        )
    )


def report_failure(request_id, error=None):
    """Record a failure without request data. Frames name code, never values."""
    if error is not None:
        logging.getLogger("career").error(
            json.dumps(
                dict(
                    request_id=request_id,
                    error=type(error).__name__,
                    frames="".join(traceback.format_tb(error.__traceback__))[-4000:],
                )
            )
        )
    if os.getenv("SENTRY_DSN"):
        import sentry_sdk

        sentry_sdk.capture_message("API error " + request_id, level="error")


class BodyLimit:
    """Reject oversized bodies before they are spooled, with or without Content-Length."""

    def __init__(self, app, limit=BODY_LIMIT):
        self.app = app
        self.limit = limit

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope.get("path") in {
            "/api/v1/resumes/extract",
            "/api/v1/resumes/review",
        }:  # bounded streaming parser
            return await self.app(scope, receive, send)
        from starlette.exceptions import HTTPException
        from starlette.responses import JSONResponse

        declared = dict(scope.get("headers") or ()).get(b"content-length", b"")
        if declared.isdigit() and int(declared) > self.limit:
            refusal = JSONResponse({"detail": "Request too large"}, 413)
            return await refusal(scope, receive, send)
        received = 0

        async def guarded():
            nonlocal received
            message = await receive()
            received += len(message.get("body", b""))
            if received > self.limit:
                raise HTTPException(413, "Request too large")
            return message

        await self.app(scope, guarded, send)


def install(app):
    from fastapi import Request
    from fastapi.exceptions import RequestValidationError
    from starlette.responses import JSONResponse

    if os.getenv("SENTRY_DSN"):
        import sentry_sdk

        sentry_sdk.init(
            dsn=os.environ["SENTRY_DSN"],
            default_integrations=False,
            auto_enabling_integrations=False,
            send_default_pii=False,
            traces_sample_rate=0,
            max_breadcrumbs=0,
        )
    hosted = production(os.getenv("CAREER_SESSION_SECRET"))
    database_url = os.getenv("DATABASE_URL", "")
    if hosted and not database_url.startswith("postgresql+asyncpg://"):
        raise RuntimeError("Production requires PostgreSQL")
    if hosted and ":localdemo@" in database_url:
        raise RuntimeError(
            "Production requires a POSTGRES_PASSWORD other than localdemo"
        )

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        return JSONResponse({"detail": "Invalid input"}, 422)

    # Added before the policy middleware so the policy wraps it and decorates its responses.
    app.add_middleware(BodyLimit)

    @app.middleware("http")
    async def policy(request: Request, call_next):
        rid = secrets.token_hex(16)
        if (
            request.method not in {"GET", "HEAD", "OPTIONS"}
            and (
                request.headers.get("sec-fetch-site", "same-origin") != "same-origin"
                or request.headers.get("x-career-request") != "1"
            )
            and request.url.path != "/api/v1/billing/webhook"
        ):
            response = JSONResponse({"detail": "Same-origin request required"}, 403)
        else:
            try:
                response = await call_next(request)
            except Exception as error:
                report_failure(rid, error)
                response = JSONResponse(
                    {"detail": "Internal error", "request_id": rid}, 500
                )
            else:
                if response.status_code >= 500:
                    report_failure(rid)
        response.headers.update(
            {
                "X-Request-ID": rid,
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "Referrer-Policy": "no-referrer",
                "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'; base-uri 'none'",
                "X-Frame-Options": "DENY",
                "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=()",
            }
        )
        if hosted:
            response.headers["Strict-Transport-Security"] = (
                "max-age=31536000; includeSubDomains"
            )
        audit(rid, request.method, response.status_code)
        return response
