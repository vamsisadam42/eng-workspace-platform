FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HOME=/tmp

WORKDIR /app

RUN groupadd -g 10001 ewp && useradd -u 10001 -g ewp -M -s /usr/sbin/nologin ewp

COPY core-api/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY core-api/ewp_core /app/ewp_core
COPY core-api/seed.py /app/seed.py
COPY platform/manifests/apps.json /app/platform/manifests/apps.json

USER 10001:10001
EXPOSE 8000

HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=5 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health',timeout=2).status==200 else 1)"

CMD ["python", "-m", "uvicorn", "ewp_core.app:get_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--no-server-header"]
