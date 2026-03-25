# Transformers Finder

A small asynchronous CLI that searches several popular Transformers retailers (Amazon, Target, Walmart, BigBadToyStore, TFSource, ShowZStore, TFDirect) and lines up prices/ratings for the same figure.

## Features

- Parallel fetching with `aiohttp` so every retailer is queried at once.
- A polite crawling layer that rate limits requests per host, adds jittery spacing, and retries with backoff.
- Basic HTML/JSON parsers per-store that extract title, price, rating and review counts.
- Persistent SQLite cache so repeated searches reuse the same listings instead of hitting retailer sites again.
- Fuzzy grouping logic that consolidates matches for the same figure and highlights the cheapest store.
- Aggregated ratings/reviews per group to act as a lightweight "consolidated reviews" snapshot.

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

## React UI

A Vite + React + TypeScript frontend lives under `frontend/`. It leans on a neon/metallic Transformers theme and consumes the `/api/search` endpoint.

```bash
cd frontend
npm install
npm run dev
```

Vite is configured to proxy `/api` calls to `http://localhost:8000`, so run the FastAPI server alongside the frontend dev server. Build with `npm run build` when you want a production bundle.

## Project structure

- `src/tffinder/scrapers/`: one scraper per retailer plus shared plumbing.
- `src/tffinder/politeness.py`: throttling/retry logic shared by every scraper.
- `src/tffinder/storage.py`: SQLite-backed cache layer to persist listings per query.
- `src/tffinder/finder.py`: orchestrates scrapers, caching, clustering logic and acts as core service.
- `src/tffinder/cli.py`: Typer/Rich based interface.
- `src/tffinder/api.py`: FastAPI service surfacing finder data to the React UI.
- `frontend/`: Vite React SPA with a Transformers-themed UI consuming the API.

## Extending

1. Create a new scraper in `src/tffinder/scrapers/` (inherit from `BaseScraper`).
2. Plug it into `TransformerFinder` inside `finder.py`.
3. Add any extra dependencies/selectors as needed.

Consider adding retries, rate limiting, caching, proxy rotation or headless browser automation if the basic HTTP approach is not sufficient for a target retailer.
