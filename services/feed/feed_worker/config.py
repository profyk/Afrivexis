"""Settings come from the environment, the same names as in services/api."""
from __future__ import annotations

import os

DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql://postgres:postgres@127.0.0.1:54322/postgres")
ENVIRONMENT = os.environ.get("ENVIRONMENT", "local")
SENTRY_DSN = os.environ.get("SENTRY_DSN", "")
LISTS_AT_ONCE = max(1, int(os.environ.get("FEED_LISTS_AT_ONCE", "3")))  # one connection each. For more people, first add copies of the worker
