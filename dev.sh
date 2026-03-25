#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$PROJECT_ROOT"

if [ -d .venv ]; then
  source .venv/bin/activate
fi

POSTGRES_SERVICE=${POSTGRES_SERVICE:-postgresql@18}
DB_NAME=${DB_NAME:-tffinder}
DB_USER=${DB_USER:-${USER}}
HOMEBREW_PREFIX=$(brew --prefix)
POSTGRES_PREFIX=$(brew --prefix "$POSTGRES_SERVICE")
DATA_DIR=${POSTGRES_DATA_DIR:-"$HOMEBREW_PREFIX/var/${POSTGRES_SERVICE}"}
PATH="$POSTGRES_PREFIX/bin:$PATH"
SHARE_SRC="$POSTGRES_PREFIX/share/postgresql"
SHARE_DST="$HOMEBREW_PREFIX/share/${POSTGRES_SERVICE}"
LIB_DST="$HOMEBREW_PREFIX/lib/${POSTGRES_SERVICE}"
PGVECTOR_PREFIX=""
SHARE_PARENT=$(dirname "$SHARE_DST")
if [ ! -d "$SHARE_PARENT" ]; then
  if ! mkdir -p "$SHARE_PARENT"; then
    echo "Create directory $SHARE_PARENT (e.g. sudo mkdir -p $SHARE_PARENT && sudo chown -R $USER $SHARE_PARENT)" >&2
    exit 1
  fi
fi
if [ -e "$SHARE_DST" ] && [ ! -L "$SHARE_DST" ]; then
  if ! rm -rf "$SHARE_DST"; then
    echo "Remove $SHARE_DST (e.g. sudo rm -rf $SHARE_DST) so we can link it to $SHARE_SRC" >&2
    exit 1
  fi
fi
ln -snf "$SHARE_SRC" "$SHARE_DST"
# Ensure pkglibdir path resolves to actual libraries
LIB_PARENT=$(dirname "$LIB_DST")
if [ ! -d "$LIB_PARENT" ]; then
  if ! mkdir -p "$LIB_PARENT"; then
    echo "Create directory $LIB_PARENT (e.g. sudo mkdir -p $LIB_PARENT && sudo chown -R $USER $LIB_PARENT)" >&2
    exit 1
  fi
fi
if ! ln -snf "$POSTGRES_PREFIX/lib/postgresql" "$LIB_DST"; then
  echo "Create symlink: sudo ln -snf $POSTGRES_PREFIX/lib/postgresql $LIB_DST" >&2
  exit 1
fi

# Ensure pgvector SQL + libs are visible if installed via Homebrew
if brew list pgvector >/dev/null 2>&1; then
  PGVECTOR_PREFIX=$(brew --prefix pgvector)
  PGVECTOR_SHARE="$PGVECTOR_PREFIX/share/${POSTGRES_SERVICE}/extension"
  PGVECTOR_LIB="$PGVECTOR_PREFIX/lib/${POSTGRES_SERVICE}"
  if [ -d "$PGVECTOR_SHARE" ]; then
    mkdir -p "$SHARE_DST/extension"
    for f in "$PGVECTOR_SHARE"/vector*.sql "$PGVECTOR_SHARE"/vector.control; do
      [ -e "$f" ] || continue
      ln -snf "$f" "$SHARE_DST/extension/$(basename "$f")"
    done
  fi
  if [ -d "$PGVECTOR_LIB" ] && [ -f "$PGVECTOR_LIB/vector.dylib" ]; then
    mkdir -p "$LIB_DST"
    ln -snf "$PGVECTOR_LIB/vector.dylib" "$LIB_DST/vector.dylib"
  fi
else
  echo "pgvector is not installed. Run 'brew install pgvector' to enable embeddings." >&2
fi
export PGTZDATA="$SHARE_SRC/timezone"
DB_URL_DEFAULT="postgresql+psycopg://${DB_USER}@localhost:5432/${DB_NAME}"
export TFFINDER_DATABASE_URL=${TFFINDER_DATABASE_URL:-$DB_URL_DEFAULT}

mkdir -p "$DATA_DIR"
if [ ! -w "$DATA_DIR" ]; then
  echo "Cannot write to $DATA_DIR. Run: sudo chown -R $USER '$DATA_DIR'" >&2
  exit 1
fi

if [ ! -f "$DATA_DIR/PG_VERSION" ]; then
  echo "Initializing PostgreSQL data directory at $DATA_DIR"
  "$POSTGRES_PREFIX/bin/initdb" -D "$DATA_DIR" -L "$SHARE_SRC"
fi

if ! pg_isready >/dev/null 2>&1; then
  echo "Starting PostgreSQL..."
  "$POSTGRES_PREFIX/bin/pg_ctl" -D "$DATA_DIR" -l "$DATA_DIR/server.log" start
  sleep 3
fi

if ! pg_isready >/dev/null 2>&1; then
  echo "PostgreSQL failed to start. Check $DATA_DIR/server.log" >&2
  exit 1
fi

if ! psql -lqt | cut -d \| -f 1 | grep -qw "$DB_NAME"; then
  createdb "$DB_NAME"
fi

psql "$DB_NAME" -c 'CREATE EXTENSION IF NOT EXISTS vector;' >/dev/null

python -m tffinder.cli initdb || true
python -m tffinder.cli harvest || true

uvicorn tffinder.api:app --reload &
API_PID=$!

cd frontend
npm run dev &
FE_PID=$!

trap "kill $API_PID $FE_PID" EXIT
wait
