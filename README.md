# Transformers Finder

A small asynchronous CLI that searches several popular Transformers retailers (Amazon, Target, Walmart, BigBadToyStore, TFSource, ShowZStore, TFDirect) and lines up prices/ratings for the same figure.

## Features

- Parallel fetching with `aiohttp` so every retailer is queried at once.
- A polite crawling layer that rate limits requests per host, adds jittery spacing, and retries with backoff.
- Bulk harvest mode that walks retailer catalog pages and records every listing in Postgres (with pgvector embeddings) so you can build historical price intelligence.
- Basic HTML/JSON parsers per-store that extract title, price, rating and review counts.
- Persistent SQLite cache for the CLI plus a Postgres catalog for the React UI/recommendations.
- Fuzzy grouping logic plus pgvector-based similarity matching to consolidate matches and highlight the cheapest store.
- Aggregated ratings/reviews per group to act as a lightweight "consolidated reviews" snapshot.
- Neon-styled React UI that now includes a recommendations grid sourced from the harvested catalog.

> ⚠️ Retail sites often change their markup and can block scraping. Treat the scrapers as best-effort helpers that may need tweaks (selectors, headers, delays, proxies) before running against production traffic.

## Getting started

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

Run a search:

```bash
python -m tffinder "Legacy United Optimus Prime"
# or with the installed entrypoint
tffinder "MP-44 Optimus"
```

Useful options:

- `--limit / -l`: number of listings to keep per retailer (default 5).
- `--cache-minutes`: how long to reuse cached listings before the finder refetches (default 240 minutes).
- `--refresh`: ignore cache entirely and force a fresh scan.

The CLI prints one table per matched figure, sorted by the cheapest available price. Any aggregated rating/review totals are also shown, and a warning is emitted if a retailer fails to load.

## API server

A FastAPI service is available for the frontend (or any other client) and exposes the cached comparison groups.

```bash
uvicorn tffinder.api:app --reload
```

- Endpoint: `GET /api/search?query=<figure>&refresh=<bool>`
- Returns structured groups, cheapest offer, aggregated ratings, and per-retailer error messages.

The API reuses the SQLite cache so repeated queries stay offline until the cache expires.

### Catalog harvesting & Postgres setup

The recommendation feed and historical data use PostgreSQL 16+ with the `pgvector` extension.

1. Install Postgres 16 (or newer) and enable pgvector:

   ```bash
   brew install postgresql@16
   brew install pgvector
   createdb tffinder
   psql tffinder -c 'CREATE EXTENSION IF NOT EXISTS vector;'
   ```

2. Export a database URL (or edit `TFFINDER_DATABASE_URL` in your shell):

   ```bash
   export TFFINDER_DATABASE_URL="postgresql+psycopg://postgres:postgres@localhost:5432/tffinder"
   ```

3. Create the schema:

   ```bash
   tffinder initdb
   ```

4. Run the polite bulk harvester (this respects the rate limiter and paginates through each retailer):

   ```bash
   tffinder harvest
   ```

Any harvested listings are automatically deduplicated, normalized, embedded, and linked into canonical products. The React UI will surface them in the "Energon-Powered Picks" section.

## React UI

A Vite + React + TypeScript frontend lives under `frontend/`. It leans on a neon/metallic Transformers theme and consumes the `/api/search` endpoint.

```bash
cd frontend
npm install
npm run dev
```

Vite is configured to proxy `/api` calls to `http://localhost:8000`, so run the FastAPI server alongside the frontend dev server. Build with `npm run build` when you want a production bundle.

### GUI overview

The React UI (under `frontend/`) keeps things simple:
- **Search bar**: type any figure name and the SPA calls `GET /api/search`.
- **Results grid**: each matched product shows the cheapest offer, per-retailer rows, and rating/review counts.
- **Energon Picks**: a recommendation section populated from the harvested catalog (`/api/recommendations`).

All cards link back to the original retailer page so you can buy where it’s cheapest.

## Docker workflow

You can run the entire stack (Postgres + API + frontend) with Docker:

```bash
cp .env.example .env        # adjust credentials if desired
docker compose up --build
```

- Postgres (with pgvector) persists data inside the `postgres-data` volume; credentials come from `.env`.
- The backend listens on `http://localhost:8000` and exposes the CLI via `docker compose exec backend python -m tffinder.cli ...`.
- The frontend is served by nginx on `http://localhost:5173`, proxies `/api/*` calls to the backend, and serves the production build.
- Set `RUN_HARVEST_ON_START=1` in `.env` if you want the container to trigger a harvest run during startup (defaults to `0` to keep boots snappy).

To rebuild after code changes, run `docker compose up --build backend frontend`.

## Project structure

- `src/tffinder/scrapers/`: one scraper per retailer plus shared plumbing.
- `src/tffinder/politeness.py`: throttling/retry logic shared by every scraper.
- `src/tffinder/storage.py`: SQLite-backed cache layer for the CLI.
- `src/tffinder/db/`: SQLAlchemy models + pgvector integration for the catalog.
- `src/tffinder/harvest/`: slow-but-polite crawler that records every retailer listing.
- `src/tffinder/finder.py`: orchestrates scrapers, caching, clustering logic and acts as core service.
- `src/tffinder/api.py`: FastAPI service surfacing finder data plus aggregated recommendations for the React UI.
- `frontend/`: Vite React SPA with a Transformers-themed UI consuming the API.
- `tests/`: unit + integration tests (requires `pytest`, `pytest-asyncio`).

## Extending

1. Create a new scraper in `src/tffinder/scrapers/` (inherit from `BaseScraper`).
2. Plug it into `TransformerFinder` inside `finder.py`.
3. Add any extra dependencies/selectors as needed.

Consider adding retries, rate limiting, caching, proxy rotation or headless browser automation if the basic HTTP approach is not sufficient for a target retailer.

## Tests & linting

Install dev extras and run Ruff + Pytest (Postgres-backed tests require pgvector; the included fixtures fall back to SQLite for unit tests).

```bash
pip install -e .[dev]
ruff check .
pytest
```
