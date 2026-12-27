FROM python:3.15-slim-bookworm AS build
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
RUN pip install --no-cache-dir uv==0.14.0
WORKDIR /srv
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
COPY match_worker ./match_worker

FROM python:3.15-slim-bookworm
RUN useradd --uid 10001 --no-create-home afrivexis
WORKDIR /srv
COPY --from=build --chown=root:root /srv /srv
ENV PATH=/srv/.venv/bin:$PATH PYTHONUNBUFFERED=1
USER 10001
# It opens no port: the database is its only contact with the rest. Copies can run side by side.
CMD ["python", "-m", "match_worker.worker"]
