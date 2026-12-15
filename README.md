# BruinBites

**Find the highest-protein plates at every UCLA dining hall, with full macros.**

BruinBites scrapes the daily menus and nutrition facts from [UCLA Dining](https://dining.ucla.edu/)
and recommends the top 3 combos you can build from different stations for each meal,
filtered by your diet, allergens and ingredient dislikes, with a complete macro breakdown
and adjustable portions.

![Top combos view](docs/screenshot.png)

![Daily plan view](docs/screenshot-plan.png)

<p align="center"><img src="docs/screenshot-mobile.png" alt="BruinBites on mobile" width="300"></p>

## Features

- **Every dining hall:** the four residential halls (Bruin Plate, De Neve, Epicuria,
  Spice Kitchen) and seven takeout spots, scraped with one command.
- **Exact nutrition:** each dish's UCLA nutrition page is scraped once for its serving
  size, calories, protein, carbs, fat, fiber, sugar, sodium, ingredients and allergens.
  Hand-entered protein estimates are the fallback for dishes without one.
- **Food preferences:** vegetarian, vegan or anything; allergens to avoid; ingredients to
  exclude (matched against dish names and ingredient lists). Saved in the browser.
- **Combo ranking:** builds plates from different stations and ranks them by total
  protein or protein per calorie, with an optional calorie cap and a diversity rule so the
  top 3 aren't near-duplicates.
- **Macro breakdown per meal:** total calories, protein, carbs, fat and fiber for each
  combo, plus the share of calories from each macro.
- **Adjustable portions:** +/- buttons change servings per dish (half-serving steps) and
  recalculate the totals live.
- **Goal-based daily meal plan:** enter protein and calorie targets (carbs and fat
  optional) and get breakfast, lunch and dinner across halls, with servings, that land
  close to them. Restrict it to certain halls or meals if you like.
- **Daily auto-updates:** a scheduled job scrapes every hall for today and tomorrow each
  morning and fetches nutrition for any new dishes.
- **REST API** (FastAPI) with auto-generated docs at `/docs`.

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
dining.ucla.edu ──► menu scraper ──────┐
  (hall pages)                         ▼
                                   database ◄── protein_estimates.json (fallback)
dining.ucla.edu ──► nutrition ─────────┘
  (dish pages)        scraper          │
                          FastAPI (preferences, combo ranking, macros)
                                       │
                         React frontend (portions, macro split)
```

1. `app/scraper/parser.py` walks the hall page in order: meal heading, then station, then
   dish cards, reading diet tags from the menu icons. Parsing is pure (HTML in, data out),
   so it's tested against a saved page without network access.
2. `app/scraper/nutrition.py` parses each dish's nutrition page. Pages are fetched only
   for dishes not seen before, with a delay between requests.
3. `app/ingest.py` saves everything. Dishes are stored once in `menu_items` (keyed by
   UCLA's recipe id) and linked to each day/meal/station in `menu_offerings`, so
   nutrition is fetched once per dish. Re-scraping a day replaces it, which makes daily
   cron runs safe. Real nutrition data always wins over estimates.
4. `app/preferences.py` filters dishes by diet, allergens (normalized from both menu icons
   and nutrition pages) and excluded words.
5. `app/combos.py` scores every combination of eligible dishes from distinct stations and
   greedily picks the top 3, skipping any combo that shares more than one dish with a
   combo already picked. It also computes macro totals and the calorie split.
6. `app/planner.py` plans a day: it builds candidate plates per meal at every hall
   (including 1.5x/2x of each plate's main dish), keeps the most promising ~40 per meal,
   searches every breakfast x lunch x dinner combination for the lowest penalty against
   the targets (protein shortfall weighs most, then excess calories, plus a meal-balance
   term; no dish twice), then fine-tunes portions in half-serving steps.
7. `app/jobs.py` runs scrapes for the CLI and the daily job, using Los Angeles time so a
   UTC server doesn't scrape "tomorrow" in the evening.

### Database schema

| Table               | Purpose                                                        |
| ------------------- | -------------------------------------------------------------- |
| `dining_halls`      | Halls (slug, name, menu URL)                                   |
| `menu_items`        | Each unique dish: diet flags, allergens, ingredients, serving size, calories and macros, and where the protein value came from |
| `menu_offerings`    | When/where a dish is served: hall, date, meal period, station  |
| `protein_estimates` | Hand-entered keyword → grams of protein per serving            |

## Running locally

Requires Python 3.11+ and Node 20+.

```bash
# 1. Backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

python -m app.cli scrape --hall all   # scrape today's menus + nutrition for every hall
# or, if the dining halls are closed (e.g. during break):
python -m app.cli load-sample     # demo menus for two halls with nutrition, no network

uvicorn app.main:app --reload     # API at http://localhost:8000 (docs at /docs)

# 2. Frontend (in a second terminal)
cd frontend
npm install
npm run dev                       # open http://localhost:5173
```

Other CLI commands:

```bash
python -m app.cli scrape --hall de-neve --date 2027-01-06   # one hall, a specific day
python -m app.cli scrape --skip-nutrition            # menus only (faster)
python -m app.cli nutrition                          # fetch nutrition still missing
python -m app.cli daily                              # what the scheduled job runs
python -m app.cli load-html saved_page.html --date 2027-01-06
python -m app.cli estimates                          # re-apply protein_estimates.json
```

### Tests

```bash
cd backend && pytest        # parsers, preferences, ingest, ranking, macros, API
cd frontend && npm test     # components, portion math, saved preferences
```

## API

| Endpoint                         | Description                                          |
| -------------------------------- | ---------------------------------------------------- |
| `GET /api/halls`                 | All halls, with the date of each one's latest menu   |
| `GET /api/halls/{slug}/dates`    | Days with saved menus                                |
| `GET /api/halls/{slug}/menu`     | Menu grouped by meal, with nutrition per dish        |
| `GET /api/halls/{slug}/combos`   | Top combos for a meal, with macro totals             |
| `GET /api/plan`                  | A day's meal plan across halls for given targets     |

Shared query parameters:

| Param      | Example            | Meaning                                                  |
| ---------- | ------------------ | -------------------------------------------------------- |
| `date`     | `2027-01-06`       | Defaults to today, else the most recent saved menu       |
| `diet`     | `vegan`            | `vegetarian` (default), `vegan` or `any`                 |
| `avoid`    | `milk,soy`         | Allergens: milk, eggs, soy, wheat, gluten, peanuts, tree_nuts, sesame, fish, shellfish |
| `exclude`  | `mushroom,olive`   | Words to keep out of dish names and ingredients          |

Combo-only parameters: `meal`, `size` (dishes per plate, default 3), `limit` (default 3),
`rank_by` (`protein` or `lean`), `max_calories`.

Plan parameters: `protein` and `calories` (required), `carbs`, `fat`, `meals`
(default `breakfast,lunch,dinner`), `halls` (comma-separated slugs, default all).
Example: `/api/plan?protein=150&calories=2200&diet=vegan&avoid=soy`.

## Deploying (free tier)

- **API:** Render web service, root `backend`, start command
  `uvicorn app.main:app --host 0.0.0.0 --port $PORT`. Set `DATABASE_URL` to a free Postgres
  (e.g. Neon) and `CORS_ORIGINS` to the frontend URL.
- **Frontend:** Vercel, root `frontend`, with `VITE_API_URL` set to the API URL.
- **Daily updates:** add a `DATABASE_URL` repository secret. The
  [Daily menu scrape](.github/workflows/daily-scrape.yml) workflow then runs every
  morning at 5 AM Pacific (and on demand from the Actions tab). GitHub Actions is used
  instead of an in-app scheduler because free hosting tiers put idle servers to sleep.

## Roadmap

- [x] All dining halls and takeout spots
- [x] Exact nutrition and serving sizes from UCLA's per-dish pages
- [x] Food preferences, macro breakdown and adjustable portions
- [x] Daily auto-updates via a scheduled GitHub Action
- [x] Goal-based daily meal planner
- [ ] More schools: pluggable menu sources and school-email sign-up
- [ ] Log what you actually ate and track progress over the week
- [ ] Database migrations with Alembic (for now, delete `bruinbites.db` after schema changes)

## Notes

Nutrition comes from UCLA's published values; dishes marked "est." use hand-entered
estimates and are meant as a guide. Menu data
belongs to UCLA Dining; this is a student project and is not affiliated with UCLA.
