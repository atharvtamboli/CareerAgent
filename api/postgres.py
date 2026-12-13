"""Async Postgres catalogue access for the staged REST API."""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine


class Catalogue:
    def __init__(self, url):
        self.engine = create_async_engine(
            url, pool_size=3, max_overflow=2, pool_pre_ping=True
        )

    async def rows(self, q, company, job_id, limit, employer="", workplace="", role=""):
        statement = text("""SELECT company,id,title,location,url FROM catalogue_jobs
            WHERE active AND (company,id)>(:company,:job_id) AND
            (:q='' OR strpos(lower(title),lower(:q))>0 OR strpos(lower(company),lower(:q))>0
            OR strpos(lower(coalesce(location,'')),lower(:q))>0)
            AND (:employer='' OR lower(company)=lower(:employer))
            AND (:workplace='' OR strpos(lower(coalesce(location,'') || ' ' || title),:workplace)>0)
            AND (:role='' OR title ~* '(^|[^[:alnum:]_])intern(ship)?s?([^[:alnum:]_]|$)')
            ORDER BY company,id LIMIT :limit""")
        async with self.engine.connect() as db:
            return (
                await db.execute(
                    statement,
                    dict(
                        q=q,
                        company=company,
                        job_id=job_id,
                        limit=limit,
                        employer=employer,
                        workplace=workplace,
                        role=role,
                    ),
                )
            ).all()

    async def detail(self, company, job_id):
        statement = text("""SELECT company,id,title,location,url,description,seen FROM catalogue_jobs
            WHERE active AND company=:company AND id=:job_id""")
        async with self.engine.connect() as db:
            return (
                await db.execute(statement, {"company": company, "job_id": job_id})
            ).one_or_none()
