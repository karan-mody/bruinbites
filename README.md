# BruinBites

**Find the highest-protein plates in your college dining halls, with full macros.**

BruinBites reads the daily menus and nutrition facts from college dining sites, starting
with UCLA and now covering 13 California schools, including every UC campus with
undergraduate dining except UC Merced. Pick your school (or verify your student
email), and it recommends the top 3 combos you can build from different stations for each
meal, plans a whole day of meals to hit your protein and calorie targets, filters
everything by your diet, allergens and ingredient dislikes, and keeps a meal log with a
calendar of your macros over time.

![Top combos view](docs/screenshot.png)

![Dark mode](docs/screenshot-dark.png)

![Daily plan view](docs/screenshot-plan.png)

![Tracker calendar](docs/screenshot-tracker.png)

![A verified Pitzer student's view](docs/screenshot-school.png)

![Verifying a school email](docs/screenshot-verify.png)

<p align="center"><img src="docs/screenshot-mobile.png" alt="BruinBites on mobile" width="300"></p>

## Features

- **13 schools, 46 dining locations:** UCLA, UC Berkeley, UC Davis, UC Irvine,
  UC San Diego, UC Santa Barbara, UC Santa Cruz, UC Riverside, Claremont McKenna,
  Scripps, Pitzer, Santa Clara and Pepperdine. Claremont students also see the
  other colleges' halls they can eat at. See [school coverage](docs/school-coverage.md).
- **Pluggable menu sources:** one plug-in per menu system (9 so far: UCLA's site,
  FoodPro, Bon Appétit, Nutrislice, MyDiningHub, and the Berkeley, Davis, San Diego and
  Santa Barbara sites), so adding a school on a supported system is a config entry.
- **Student sign-in by school email:** enter your school address, get a 6-digit code,
  and the site remembers you and shows your school's halls in your school's colors.
- **Every dining hall:** at UCLA, the four residential halls (Bruin Plate, De Neve,
  Epicuria, Spice Kitchen) and seven takeout spots, scraped with one command.
- **Exact nutrition:** each dish's nutrition page is scraped once for its serving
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
- **Meal log and tracker:** log a combo or planned meal with one click (with the
  servings you picked), or add your own foods. The Tracker tab shows a month calendar
  colored by whether each day hit your goals, weekly and monthly averages, the day's log
  with editable servings, and your current and longest streaks.
- **Daily auto-updates:** a scheduled job scrapes every hall for today and tomorrow each
  morning and fetches nutrition for any new dishes.
- **REST API** (FastAPI) with auto-generated docs at `/docs`.

## Design

A minimal, calm interface: neutral surfaces, one accent color (the student's school
color), Inter for type, and generous spacing. It follows the system's light or dark mode.

Motion is small and purposeful: pages fade up when you switch tabs, cards and calendar
days arrive one after another, macro and goal bars fill in, protein and calorie totals
count up (and glide when you change servings), and a pill slides under the active tab.
Loading menus show shimmering placeholders. Everything animated switches off when the
system asks for reduced motion, and the tests run with motion off.

![Before and after the redesign](docs/redesign-before-after.png)

## Tech stack

| Layer    | Tech                                              |
| -------- | ------------------------------------------------- |
| Scrapers | Python, Requests, BeautifulSoup (one plug-in per menu system) |
| Backend  | FastAPI, SQLAlchemy 2.0, Pydantic                 |
| Database | SQLite (local), any SQLAlchemy URL such as Postgres in production |
| Frontend | React 19, TypeScript, Vite, plain CSS (custom properties, light/dark) |
| Testing  | pytest, Vitest, React Testing Library             |
| Auth     | Email codes (HMAC-hashed), session tokens, Resend for email |
| CI       | GitHub Actions (lint, tests, type check, build)   |

## How it works

```
 UCLA site ──┐
 FoodPro   ──┤
 Bon Appétit─┤  menu source     schools.py
 Nutrislice ─┼──► plug-ins ──►  (which halls,   ──► database ◄── protein_estimates.json
 MyDiningHub─┤                   which plug-in)         │           (fallback)
 Berkeley, ──┘
 Davis, UCSD,
 UCSB sites
                                                        ▼
                     FastAPI (school scoping, sign-in, preferences, combos, planner)
                                                        │
                     React frontend (school picker, portions, macro split, daily plan)
```

1. `app/schools.py` lists each school: its email domains, its halls, which menu system
   it uses and that system's settings (a FoodPro location number, a Bon Appétit café
   URL...). Halls can be shared between schools, like the Claremont Colleges'.
2. `app/sources/` has one plug-in per menu system. Each turns a hall's day into the same
   list of dishes (meal, station, diet and allergen tags, and nutrition when the menu
   includes it). Parsing is pure (HTML or JSON in, data out), so every plug-in is tested
   against saved sample pages without network access. Systems that keep nutrition on a
   separate page per dish (UCLA, FoodPro) fetch it only for dishes not seen before, with
   a delay between requests.
3. `app/ingest.py` saves everything. Dishes are stored once per school in `menu_items`
   (keyed by the menu system's dish id) and linked to each day/meal/station in `menu_offerings`, so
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
8. `app/auth.py` handles sign-in. The email must be at one of the school's domains
   (subdomains count). The 6-digit code expires in 10 minutes, allows 5 guesses, can be
   re-sent after 60 seconds, and is stored only as an HMAC. A correct code returns a
   30-day session token, also stored hashed. Every API request is about one school:
   `?school=`, else the signed-in student's school, else UCLA.
9. `app/tracking.py` powers the meal log. Each entry copies the dish's nutrition per
   serving when it's logged, so history stays right even if a menu changes. A day is on
   target when protein reaches 95% of the goal and calories stay under 110%; the
   calendar endpoint returns daily totals, Monday-to-Sunday weekly averages, an overall
   average and streaks.

### Database schema

| Table               | Purpose                                                        |
| ------------------- | -------------------------------------------------------------- |
| `dining_halls`      | Halls (slug, name, menu URL, school)                           |
| `menu_items`        | Each unique dish at a school: diet flags, allergens, ingredients, serving size, calories and macros, and where the protein value came from |
| `menu_offerings`    | When/where a dish is served: hall, date, meal period, station  |
| `protein_estimates` | Hand-entered keyword → grams of protein per serving            |
| `students`          | Verified students: email, school and daily goals               |
| `verification_codes`| Hashed one-time codes with expiry and attempt count            |
| `auth_sessions`     | Hashed session tokens with expiry                              |
| `log_entries`       | What a student ate: day, meal, food, servings, nutrition per serving |

## Running locally

Requires Python 3.11+ and Node 20+.

```bash
# 1. Backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

python -m app.cli daily --days-ahead 0   # scrape today's menus + nutrition at every school
# or, if the dining halls are closed (e.g. during break):
python -m app.cli load-sample     # demo menus (2 UCLA halls + 1 Claremont café), no network
                                  # shown with a "Demo data" label on the site

uvicorn app.main:app --reload     # API at http://localhost:8000 (docs at /docs)

# 2. Frontend (in a second terminal)
cd frontend
npm install
npm run dev                       # open http://localhost:5173
```

Demo menus from `load-sample` are labeled "Demo data" on the site and "(demo menu)" in
the hall picker, so they can't be mistaken for what a hall is serving. A real scrape of
the same hall and day replaces them; delete `backend/bruinbites.db` to clear them
entirely. After pulling a version with database changes, delete `bruinbites.db` and
re-run your scrape or `load-sample` (there are no migrations yet).

Signing in locally: verification codes are printed in the API's terminal instead of being
emailed (`[email] to=you@ucla.edu code=123456`). To send real email, set
`EMAIL_BACKEND=resend`, `RESEND_API_KEY` and `EMAIL_FROM`. Always set `SECRET_KEY` to a
long random value in production.

Other CLI commands:

```bash
python -m app.cli scrape --hall de-neve --date 2027-01-06   # one hall, a specific day
python -m app.cli scrape --skip-nutrition            # menus only (faster)
python -m app.cli nutrition                          # fetch nutrition still missing
python -m app.cli daily                              # what the scheduled job runs
python -m app.cli daily --school ucsc --school ucr    # only some schools
python -m app.cli load-html saved_page.html --date 2027-01-06
python -m app.cli estimates                          # re-apply protein_estimates.json
```

### Tests

```bash
cd backend && pytest        # plug-in parsers, sign-in, tracker stats, ranking, planner, API
cd frontend && npm test     # components, sign-in, logging and tracker, portion math
```

## API

| Endpoint                         | Description                                          |
| -------------------------------- | ---------------------------------------------------- |
| `GET /api/schools`               | Supported schools, their email domains and colors    |
| `GET /api/halls`                 | A school's halls, with each one's latest menu date   |
| `GET /api/halls/{slug}/dates`    | Days with saved menus                                |
| `GET /api/halls/{slug}/menu`     | Menu grouped by meal, with nutrition per dish        |
| `GET /api/halls/{slug}/combos`   | Top combos for a meal, with macro totals             |
| `GET /api/plan`                  | A day's meal plan across a school's halls            |
| `POST /api/auth/start`           | Email a code: `{"email", "school"}`                  |
| `POST /api/auth/verify`          | Trade the code for a token: `{"email", "code"}`      |
| `GET /api/me`                    | The signed-in student (`Authorization: Bearer ...`)  |
| `POST /api/auth/logout`          | End the session                                      |
| `PUT /api/me/goals`              | Save daily protein/calorie (and carb/fat) goals      |
| `GET /api/log?date=`             | A day's log with totals against goals                |
| `POST /api/log`                  | Log one or more foods                                |
| `PATCH /api/log/{id}`, `DELETE`  | Change servings or remove an entry                   |
| `GET /api/log/calendar`          | Daily totals, weekly averages and streaks (`start`, `end`) |

Shared query parameters:

| Param      | Example            | Meaning                                                  |
| ---------- | ------------------ | -------------------------------------------------------- |
| `school`   | `ucsc`             | For halls and plans; defaults to your school, else UCLA  |
| `date`     | `2027-01-06`       | Defaults to today, else the most recent saved menu       |
| `diet`     | `vegan`            | `vegetarian` (default), `vegan` or `any`                 |
| `avoid`    | `milk,soy`         | Allergens: milk, eggs, soy, wheat, gluten, peanuts, tree_nuts, sesame, fish, shellfish |
| `exclude`  | `mushroom,olive`   | Words to keep out of dish names and ingredients          |

Combo-only parameters: `meal`, `size` (dishes per plate, default 3), `limit` (default 3),
`rank_by` (`protein` or `lean`), `max_calories`.

Plan parameters: `protein` and `calories` (required), `carbs`, `fat`, `meals`
(default `breakfast,lunch,dinner`), `halls` (comma-separated slugs, default all of the
school's halls).
Example: `/api/plan?protein=150&calories=2200&diet=vegan&avoid=soy`.

## Deploying (free tier)

- **API:** Render web service, root `backend`, start command
  `uvicorn app.main:app --host 0.0.0.0 --port $PORT`. Set `DATABASE_URL` to a free Postgres
  (e.g. Neon), `CORS_ORIGINS` to the frontend URL, `SECRET_KEY` to a random value, and
  `EMAIL_BACKEND=resend` with `RESEND_API_KEY` and `EMAIL_FROM` for real sign-in emails.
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
- [x] More schools: pluggable menu sources and school-email sign-up
- [ ] UT Austin and the Ivy League (several use Nutrislice, which already has a plug-in)
- [x] Meal log, tracker calendar, averages and streaks
- [ ] Database migrations with Alembic (for now, delete `bruinbites.db` after schema changes)

## Notes

Nutrition comes from each dining service's published values; dishes marked "est." use
hand-entered estimates and are meant as a guide. Menu data belongs to each school's dining
service; this is a student project and is not affiliated with any school.
