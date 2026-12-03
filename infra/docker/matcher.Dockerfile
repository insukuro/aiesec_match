FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv

RUN sed -i 's|http://deb.debian.org|https://deb.debian.org|g' /etc/apt/sources.list.d/debian.sources \
    && apt-get -o Acquire::Retries=3 update \
    && apt-get -o Acquire::Retries=3 upgrade -y \
    && rm -rf /var/lib/apt/lists/*

COPY infra/requirements/ /srv/requirements/
ARG REQUIREMENTS=/srv/requirements/matcher.txt
RUN pip install --no-cache-dir -r ${REQUIREMENTS}

COPY matcher /srv

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]