"""Public catalogue API for the local pilot. Reads only the employer database."""

import base64
import binascii
import json
import os
import sqlite3
import re
from contextlib import closing, asynccontextmanager
from starlette.concurrency import run_in_threadpool
from pathlib import Path
from urllib.parse import urlsplit
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError


class Opening(BaseModel):
    name_verified: bool | None = None
    board_slug: str | None = None
    city: str | None = None
    country: str | None = None
    posted_at: str | None = None
    verification: str = "unknown"
    source_links: list[str] = []
    company: str
    id: str
    title: str
    location: str
    employer_url: str | None


class Page(BaseModel):
    unavailable_sources: int = 0
    items: list[Opening]
    next_cursor: str | None


class OpeningDetail(Opening):
    description: str
    last_seen: str | None


def opening_record(row):
    company, job_id, title, location, url = row[:5]
    try:
        parsed = urlsplit(url or "")
        safe = (
            parsed.scheme == "https"
            and parsed.hostname
            and not parsed.username
            and not parsed.password
        )
    except ValueError:
        safe = False
    return dict(
        company=company,
        id=job_id,
        title=title,
        location=location or "",
        employer_url=url if safe else None,
    )


def create_api(path: Path) -> FastAPI:
    postgres = None

    @asynccontextmanager
    async def lifespan(app):
        nonlocal postgres
        if os.environ.get("DATABASE_URL"):
            from api.postgres import Catalogue
            from psycopg_pool import ConnectionPool
            from psycopg.rows import dict_row

            app.state.pool = ConnectionPool(
                os.environ["DATABASE_URL"].replace("+asyncpg", ""),
                min_size=1,
                max_size=5,
                kwargs={"row_factory": dict_row},
                open=True,
            )
            app.state.limits = ConnectionPool(
                os.environ["DATABASE_URL"].replace("+asyncpg", ""),
                min_size=0,
                max_size=2,
                kwargs={"row_factory": dict_row},
                open=True,
            )
            postgres = Catalogue(os.environ["DATABASE_URL"])
        try:
            yield
        finally:
            if postgres:
                app.state.limits.close()
                app.state.pool.close()
                await postgres.engine.dispose()
                postgres = None

    hosted = os.getenv("CAREER_ENV") == "production"
    app = FastAPI(
        title="CareerAgent catalogue",
        version="1.0",
        lifespan=lifespan,
        # The schema and interactive consoles are development aids only.
        docs_url=None if hosted else "/docs",
        redoc_url=None if hosted else "/redoc",
        openapi_url=None if hosted else "/openapi.json",
    )

    from api.security import install

    install(app)
    app.state.catalogue = path
    from api.workspace import router

    app.include_router(router)
    from api.billing import router as billing

    app.include_router(billing)
    from api.connections import router as connections

    app.include_router(connections)

    import anyio
    from fastapi.responses import JSONResponse
    from api.bloom.api.resumes import router as uploads
    from api.bloom.errors import ResumeError
    from api.bloom.limits import MAX_CONCURRENT_UPLOADS

    app.state.upload_slots = anyio.CapacityLimiter(MAX_CONCURRENT_UPLOADS)
    app.include_router(uploads)

    @app.exception_handler(ResumeError)
    async def rejected(request, exc):
        return JSONResponse(
            {"code": exc.code, "message": exc.message},
            status_code=exc.status,
            headers={"Cache-Control": "no-store"},
        )

    @app.get("/health")
    @app.get("/healthz")
    @app.get("/api/v1/health/live")
    def live():
        return {"status": "ok"}

    @app.get("/readyz")
    @app.get("/api/v1/health/ready")
    async def ready():
        def check_local():
            with closing(
                sqlite3.connect(
                    path.resolve().as_uri() + "?mode=ro", uri=True, timeout=2
                )
            ) as db:
                db.execute(
                    "SELECT company,id,title,location,url FROM jobs WHERE active=1 LIMIT 1"
                ).fetchone()

        try:
            if postgres:
                await postgres.rows("", "", "", 1)
            else:
                await run_in_threadpool(check_local)
        except (SQLAlchemyError, sqlite3.Error, OSError):
            raise HTTPException(503, "Employer catalogue temporarily unavailable")
        return {"status": "ready"}

    @app.get("/api/v1/openings", response_model=Page)
    async def openings(
        q: str = Query("", max_length=160),
        location: str = Query("", max_length=120),
        employment: str = Query("", max_length=80),
        days: int = Query(0, ge=0, le=365),
        remote: bool = False,
        employer: str = Query("", max_length=200),
        workplace: Literal["", "remote", "hybrid", "on-site"] = "",
        role: Literal["", "internship"] = "",
        cursor: str = Query("", max_length=4096),
        limit: int = Query(25, ge=1, le=100),
    ):
        key = json.dumps(
            [q, employer, workplace, role, location, employment, days, remote],
            ensure_ascii=True,
        )
        company, job_id = "", ""
        if cursor:
            try:
                values = json.loads(
                    base64.b64decode(cursor, altchars=b"-_", validate=True)
                )
                if (
                    not isinstance(values, list)
                    or len(values) != 3
                    or not all(isinstance(v, str) for v in values)
                    or values[0] != key
                ):
                    raise ValueError
                _, company, job_id = values
            except (ValueError, TypeError, binascii.Error):
                raise HTTPException(422, "Invalid search cursor")

        def local_rows():
            with closing(
                sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
            ) as db:
                db.row_factory = sqlite3.Row
                return [
                    dict(r)
                    for r in db.execute(
                        """SELECT company,id,title,location,url FROM jobs
                    WHERE active=1 AND (?='' OR lower(company)=lower(?)) ORDER BY company,id""",
                        (employer, employer),
                    )
                ], 0

        from core.discovery_search import search

        try:
            cached, failed = (
                await postgres.cached(employer)
                if postgres
                else await run_in_threadpool(local_rows)
            )
            matched = await run_in_threadpool(
                search,
                cached,
                q,
                location,
                days,
                employment,
                "remote" if remote else workplace,
                role,
            )
            rows = [r for r in matched if (r["company"], r["id"]) > (company, job_id)][
                : limit + 1
            ]
        except (SQLAlchemyError, sqlite3.Error, OSError):
            raise HTTPException(503, "Employer catalogue temporarily unavailable")
        items = []
        for row in rows[:limit]:
            base = opening_record(
                (
                    row["company"],
                    row["id"],
                    row["title"],
                    row["location"],
                    row.get("apply_url") or row["url"],
                )
            )
            links = [
                u
                for u in row["links"]
                if opening_record(("", "", "", "", u))["employer_url"]
            ]
            items.append(
                Opening(
                    **base,
                    posted_at=row.get("posted_at"),
                    name_verified=row.get("name_verified"),
                    board_slug=row.get("slug"),
                    city=row.get("city"),
                    country=row.get("country"),
                    verification=row.get("verification") or "unknown",
                    source_links=links,
                )
            )
        token = None
        if len(rows) > limit:
            token = base64.urlsafe_b64encode(
                json.dumps([key, items[-1].company, items[-1].id]).encode()
            ).decode()
        return Page(items=items, next_cursor=token, unavailable_sources=failed)

    @app.get("/api/v1/openings/detail", response_model=OpeningDetail)
    async def opening_detail(
        company: str = Query(min_length=1, max_length=200),
        job_id: str = Query(min_length=1, max_length=256),
    ):
        def local_row():
            with closing(
                sqlite3.connect(
                    path.resolve().as_uri() + "?mode=ro", uri=True, timeout=2
                )
            ) as db:
                return db.execute(
                    """SELECT company,id,title,location,url,description,seen FROM jobs
                    WHERE active=1 AND company=? AND id=?""",
                    (company, job_id),
                ).fetchone()

        try:
            row = (
                await postgres.detail(company, job_id)
                if postgres
                else await run_in_threadpool(local_row)
            )
        except (SQLAlchemyError, sqlite3.Error, OSError):
            raise HTTPException(503, "Employer catalogue temporarily unavailable")
        if row is None:
            raise HTTPException(404, "Opening unavailable")
        return OpeningDetail(
            **opening_record(row),
            name_verified=row[7] if postgres else None,
            board_slug=row[8] if postgres else None,
            city=row[9] if postgres else None,
            country=row[10] if postgres else None,
            description=(row[5] or "")[:100000],
            last_seen=row[6],
        )

    return app


app = create_api(
    Path(
        os.environ.get(
            "CAREER_CATALOGUE_PATH",
            Path(__file__).resolve().parents[1] / "career.sqlite",
        )
    )
)
