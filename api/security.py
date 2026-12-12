import json
import logging
import os
import secrets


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


def install(app):
    from fastapi import Request
    from fastapi.exceptions import RequestValidationError
    from starlette.responses import JSONResponse

    hosted = production(os.getenv("CAREER_SESSION_SECRET"))
    if hosted and not os.getenv("DATABASE_URL", "").startswith("postgresql+asyncpg://"):
        raise RuntimeError("Production requires PostgreSQL")

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        return JSONResponse({"detail": "Invalid input"}, 422)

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
            response = await call_next(request)
        response.headers.update(
            {
                "X-Request-ID": rid,
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "Referrer-Policy": "no-referrer",
                "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'; base-uri 'none'",
                "X-Frame-Options": "DENY",
            }
        )
        if hosted:
            response.headers["Strict-Transport-Security"] = "max-age=31536000"
        audit(rid, request.method, response.status_code)
        return response
