FROM python:3.12-slim-bookworm

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

RUN useradd --create-home --uid 10001 appuser

COPY pyproject.toml .
COPY src ./src

# Install the application and runtime dependencies only (no dev extra).
RUN python -m pip install --no-cache-dir .
COPY migrations ./migrations
COPY alembic.ini .

USER appuser

EXPOSE 8000

CMD ["python", "-m", "uvicorn", "vora_oiap.main:app", "--host", "0.0.0.0", "--port", "8000"]
