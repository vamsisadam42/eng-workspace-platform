FROM python:3.12-slim

ARG INSTALL_PSYCOPG=0

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HOME=/tmp

WORKDIR /app

RUN groupadd -g 10001 ewp && useradd -u 10001 -g ewp -M -s /usr/sbin/nologin ewp

RUN if [ "$INSTALL_PSYCOPG" = "1" ]; then pip install --no-cache-dir "psycopg[binary]==3.2.3"; fi

COPY tools /app/tools

USER 10001:10001

CMD ["python", "-m", "tools.server"]
