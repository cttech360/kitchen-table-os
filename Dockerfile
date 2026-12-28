FROM python:3.13-slim
COPY --from=ghcr.io/astral-sh/uv:0.14 /uv /usr/local/bin/uv
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never HF_HUB_DISABLE_TELEMETRY=1 HOME=/data
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --extra voice --no-cache
COPY kitchen kitchen
COPY vault-template vault-template
COPY docker-entrypoint.sh /usr/local/bin/
RUN chmod +x /usr/local/bin/docker-entrypoint.sh
ENV KT_BIND=0.0.0.0 KT_VAULT=/vault KT_DATA=/data KT_DOCKER=1
EXPOSE 7940
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s CMD ["/app/.venv/bin/python", "-c", "import urllib.request;urllib.request.urlopen('http://127.0.0.1:7940/healthz',timeout=4)"]
ENTRYPOINT ["docker-entrypoint.sh"]
CMD ["/app/.venv/bin/python", "-m", "kitchen"]
