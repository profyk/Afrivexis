FROM python:3.15-slim-bookworm AS build
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
RUN pip install --no-cache-dir uv==0.14.0
WORKDIR /srv
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
COPY app ./app
COPY scripts/__init__.py scripts/first_admins.py scripts/demo.py ./scripts/

FROM python:3.15-slim-bookworm
RUN useradd --uid 10001 --no-create-home afrivexis
WORKDIR /srv
COPY --from=build --chown=root:root /srv /srv
ENV PATH=/srv/.venv/bin:$PATH PYTHONUNBUFFERED=1
USER 10001
# One process each. Add replicas in Railway, not workers here, so memory and database connections stay easy to count.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --no-access-log --timeout-graceful-shutdown 20"]
