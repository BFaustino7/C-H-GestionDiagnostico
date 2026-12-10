FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    HOME=/app

WORKDIR /app

RUN addgroup --system app && adduser --system --ingroup app app

RUN python -m pip install --upgrade pip uv

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

ENV PATH="/app/.venv/bin:$PATH"

COPY . .

RUN mkdir -p /app/media /app/staticfiles /app/.gunicorn \
    && python manage.py collectstatic --noinput --settings=nucleo.settings.dev \
    && chmod +x /app/docker/entrypoint.sh \
    && chown -R app:app /app/media /app/staticfiles /app/.gunicorn

USER app

EXPOSE 8000

ENTRYPOINT ["/app/docker/entrypoint.sh"]
