#!/usr/bin/env bash
set -euo pipefail

WAIT_FOR_DB="${WAIT_FOR_DB:-1}"
RUN_INITDB="${RUN_INITDB:-1}"
RUN_HARVEST_ON_START="${RUN_HARVEST_ON_START:-0}"

function wait_for_db() {
  python - <<'PY'
import os
import sys
import time
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError

url = os.environ.get("TFFINDER_DATABASE_URL")
if not url:
    sys.exit(0)

engine = create_engine(url)
for attempt in range(60):
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        break
    except OperationalError:
        time.sleep(1)
else:
    raise SystemExit("Database never became available")
PY
}

if [ "$WAIT_FOR_DB" = "1" ]; then
  wait_for_db
fi

if [ "$RUN_INITDB" = "1" ]; then
  python -m tffinder.cli initdb || true
fi

if [ "$RUN_HARVEST_ON_START" = "1" ]; then
  python -m tffinder.cli harvest || true
fi

exec "$@"
