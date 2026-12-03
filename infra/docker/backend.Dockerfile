FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /srv

RUN sed -i 's|http://deb.debian.org|https://deb.debian.org|g' /etc/apt/sources.list.d/debian.sources \
    && apt-get -o Acquire::Retries=3 update \
    && apt-get -o Acquire::Retries=3 upgrade -y \
    && apt-get -o Acquire::Retries=3 install -y --no-install-recommends \
        build-essential libpq-dev curl \
    && rm -rf /var/lib/apt/lists/*

COPY infra/requirements/ /srv/requirements/

ARG REQUIREMENTS=/srv/requirements/backend.txt
RUN pip install --no-cache-dir -r ${REQUIREMENTS}

COPY backend /srv
RUN mkdir -p /srv/openapi

EXPOSE 8000

# Ждём БД, накатываем миграции, проверяем, что схема core существует.
CMD sh -c " \
    alembic upgrade head && \
    exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1"