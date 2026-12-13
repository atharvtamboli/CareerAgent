FROM python:3.11-slim AS build
WORKDIR /src
COPY requirements.txt .
COPY api/requirements.txt api/
RUN pip install --no-cache-dir --prefix=/install -r api/requirements.txt gunicorn==27.0.1
FROM python:3.11-slim AS runtime
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
COPY --from=build /install /usr/local

WORKDIR /srv
RUN useradd -m -u 10001 career && mkdir /data && chown career /data
COPY *.py alembic.ini ./
COPY api api
COPY core core
COPY migrations migrations
COPY worker worker
COPY ops ops
COPY templates templates
COPY static static
USER career
FROM runtime AS worker
CMD ["python","-m","worker.runner"]
FROM runtime AS api
CMD ["uvicorn","api.main:app","--host","0.0.0.0","--port","8000","--no-access-log"]
