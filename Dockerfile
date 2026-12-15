FROM python:3.13-slim
COPY --from=ghcr.io/astral-sh/uv:0.11.6 /uv /usr/local/bin/uv
WORKDIR /srv/catalog
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project --no-cache
COPY app app
COPY migrations migrations
COPY alembic.ini .
ENV PATH="/srv/catalog/.venv/bin:${PATH}"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0"]
