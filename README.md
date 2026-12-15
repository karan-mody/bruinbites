# BruinBites

**Find the highest-protein vegetarian plates at UCLA dining halls, every day.**

BruinBites scrapes the daily menu from [UCLA Dining](https://dining.ucla.edu/), estimates
protein for each dish, and recommends the top 3 vegetarian combos you can build from
different stations for each meal.

![BruinBites screenshot](docs/screenshot.png)

<p align="center"><img src="docs/screenshot-mobile.png" alt="BruinBites on mobile" width="300"></p>

## Features

- **Menu scraper** for Bruin Plate that extracts every dish with its meal, station, and
  vegetarian/vegan tags.
- **Protein estimates** from a hand-curated table, matched to dish names by keyword (most
  specific match wins, so "Tofu Scramble" beats "Tofu").
- **Combo ranking** that builds plates from different stations and returns the top 3 by
  total protein, with a diversity rule so the results aren't near-duplicates.
- **REST API** (FastAPI) with auto-generated docs at `/docs`.
- **Responsive web UI** (React + TypeScript) with meal tabs, a day picker, and a full list
  of vegetarian dishes sorted by protein.

## Tech stack

| Layer    | Tech                                              |
| -------- | ------------------------------------------------- |
| Scraper  | Python, Requests, BeautifulSoup                   |
| Backend  | FastAPI, SQLAlchemy 2.0, Pydantic                 |
| Database | SQLite (local), any SQLAlchemy URL such as Postgres in production |
| Frontend | React 19, TypeScript, Vite                        |
| Testing  | pytest, Vitest, React Testing Library             |
| CI       | GitHub Actions (lint, tests, type check, build)   |

## How it works

```
dining.ucla.edu ──► scraper (parse HTML) ──► database ◄── protein_estimates.json
                                                │
                                   FastAPI (combo ranking)
                                                │
                                        React frontend
```

1. `app/scraper/parser.py` walks the hall page in order: meal heading, then station, then
   dish cards, reading diet tags from the menu icons. Parsing is pure (HTML in, data out),
   so it's tested against a saved page without network access.
2. `app/ingest.py` saves the menu. Dishes are stored once in `menu_items` and linked to
   each day/meal/station in `menu_offerings`, so protein data is entered once per dish.
   Re-scraping a day replaces it, which makes daily cron runs safe.
3. `app/combos.py` scores every combination of vegetarian dishes from distinct stations
   and greedily picks the top 3, skipping any combo that shares more than one dish with a
   combo already picked.

### Database schema

| Table               | Purpose                                                        |
| ------------------- | -------------------------------------------------------------- |
| `dining_halls`      | Halls (slug, name, menu URL)                                   |
| `menu_items`        | Each unique dish: diet flags, tags, protein and its source     |
| `menu_offerings`    | When/where a dish is served: hall, date, meal period, station  |
| `protein_estimates` | Hand-entered keyword → grams of protein per serving            |

## Running locally

Requires Python 3.11+ and Node 20+.

```bash
# 1. Backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

python -m app.cli scrape          # scrape today's Bruin Plate menu
# or, if the dining halls are closed (e.g. during break):
python -m app.cli load-sample     # load demo menu data, no network needed

uvicorn app.main:app --reload     # API at http://localhost:8000 (docs at /docs)

# 2. Frontend (in a second terminal)
cd frontend
npm install
npm run dev                       # open http://localhost:5173
```

Other CLI commands:

```bash
python -m app.cli scrape --date 2027-01-06          # a specific day
python -m app.cli load-html saved_page.html --date 2027-01-06
python -m app.cli estimates                          # re-apply protein_estimates.json
```

### Tests

```bash
cd backend && pytest        # parser, protein matching, ingest, ranking, API
cd frontend && npm test     # UI components
```

## API

| Endpoint                                   | Description                                    |
| ------------------------------------------ | ---------------------------------------------- |
| `GET /api/halls`                           | Supported dining halls                         |
| `GET /api/halls/{slug}/dates`              | Days with saved menus                          |
| `GET /api/halls/{slug}/menu?date=&vegetarian=` | Menu grouped by meal                       |
| `GET /api/halls/{slug}/combos?date=&meal=&size=3&limit=3` | Top protein combos for a meal   |

`date` defaults to today, falling back to the most recent saved menu.

## Deploying (free tier)

- **API:** Render web service, root `backend`, start command
  `uvicorn app.main:app --host 0.0.0.0 --port $PORT`. Set `DATABASE_URL` to a free Postgres
  (e.g. Neon) and `CORS_ORIGINS` to the frontend URL.
- **Frontend:** Vercel, root `frontend`, with `VITE_API_URL` set to the API URL.

## Roadmap

- [ ] All dining halls (add entries to `app/scraper/halls.py`; the page layout is shared)
- [ ] Daily auto-updates via a scheduled GitHub Action that runs `python -m app.cli scrape`
- [ ] Use UCLA's per-dish nutrition pages for exact protein (`protein_source = "nutrition"`
      is already supported and is never overwritten by estimates)
- [ ] Protein goal tracker

## Notes

Protein values are estimates for a typical serving and are meant as a guide. Menu data
belongs to UCLA Dining; this is a student project and is not affiliated with UCLA.
