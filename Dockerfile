# The digest fixes the exact image. Update the tag and the digest together.
FROM python:3.15-slim-trixie@sha256:614f36057c9e5cc2d5e0f537d9e6986170e27bc010d05aefe969ab3e11da9f5f

# uv installs the locked runtime dependencies. The digest fixes the exact image;
# update the tag and the digest together with the uv version in ci.yml.
COPY --from=ghcr.io/astral-sh/uv:0.13.12@sha256:9a080616fc96583cc7014041433121eec66b0e00d255a25b4d9ba81397716fbb /uv /bin/uv

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    UV_PYTHON_DOWNLOADS=never \
    UV_NO_CACHE=1

WORKDIR /app

RUN useradd --create-home --uid 10001 appuser

# Runtime dependencies only (no dev group), installed from uv.lock before the
# source, so that this layer is reused while the lock file stays the same.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

# The project itself, installed as a regular package rather than an editable one.
COPY src ./src
RUN uv sync --locked --no-dev --no-editable

ENV PATH="/app/.venv/bin:$PATH"

COPY migrations ./migrations
COPY alembic.ini .

USER appuser

EXPOSE 8000

CMD ["python", "-m", "uvicorn", "vora_oiap.main:app", "--host", "0.0.0.0", "--port", "8000"]
