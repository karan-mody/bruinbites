import { useEffect, useState } from "react";
import { api } from "./api";
import { ComboCard } from "./components/ComboCard";
import { DishTable } from "./components/DishTable";
import { HallPicker } from "./components/HallPicker";
import { MealTabs } from "./components/MealTabs";
import { PreferencesPanel } from "./components/PreferencesPanel";
import { formatDate, mealLabel } from "./format";
import { loadPreferences, type Preferences, savePreferences } from "./preferences";
import type { CombosResponse, HallSummary, MenuResponse } from "./types";

const DEFAULT_HALL = "bruin-plate";
const HALL_KEY = "bruinbites.hall";

type Status = "loading" | "ready" | "error";

export default function App() {
  const [halls, setHalls] = useState<HallSummary[]>([]);
  const [hall, setHall] = useState(() => localStorage.getItem(HALL_KEY) ?? DEFAULT_HALL);
  const [dates, setDates] = useState<string[]>([]);
  const [date, setDate] = useState<string>();
  const [meal, setMeal] = useState<string>();
  const [prefs, setPrefs] = useState<Preferences>(() => loadPreferences());
  const [combos, setCombos] = useState<CombosResponse>();
  const [menu, setMenu] = useState<MenuResponse>();
  const [status, setStatus] = useState<Status>("loading");
  const [error, setError] = useState<string>();

  useEffect(() => {
    api.halls().then(setHalls).catch(() => setHalls([]));
  }, []);

  useEffect(() => {
    api.dates(hall).then(setDates).catch(() => setDates([]));
  }, [hall]);

  useEffect(() => {
    let cancelled = false;
    setStatus("loading");
    Promise.all([api.combos(hall, prefs, date, meal), api.menu(hall, prefs, date)])
      .then(([combosResponse, menuResponse]) => {
        if (cancelled) return;
        setCombos(combosResponse);
        setMenu(menuResponse);
        setStatus("ready");
      })
      .catch((err: Error) => {
        if (cancelled) return;
        setError(err.message);
        setStatus("error");
      });
    return () => {
      cancelled = true;
    };
  }, [hall, date, meal, prefs]);

  const selectHall = (slug: string) => {
    localStorage.setItem(HALL_KEY, slug);
    setHall(slug);
    setDate(undefined);
    setMeal(undefined);
  };

  const updatePrefs = (next: Preferences) => {
    savePreferences(next);
    setPrefs(next);
  };

  const activeMeal = combos?.meal;
  const dishes = activeMeal && menu ? (menu.meals[activeMeal] ?? []) : [];
  const dietLabel = prefs.diet === "any" ? "" : `${prefs.diet} `;

  return (
    <div className="page">
      <header className="site-header">
        <h1>
          Bruin<span>Bites</span>
        </h1>
        <p>The highest-protein plates at UCLA dining halls, with full macros.</p>
      </header>

      <main>
        <section className="controls" aria-label="Menu filters">
          {halls.length > 0 && <HallPicker halls={halls} selected={hall} onSelect={selectHall} />}
          {dates.length > 0 && (
            <label className="field">
              <span>Day</span>
              <select
                value={date ?? combos?.date ?? ""}
                onChange={(e) => {
                  setDate(e.target.value);
                  setMeal(undefined);
                }}
              >
                {dates.map((d) => (
                  <option key={d} value={d}>
                    {formatDate(d)}
                  </option>
                ))}
              </select>
            </label>
          )}
        </section>

        <PreferencesPanel prefs={prefs} onChange={updatePrefs} />

        {status === "error" && (
          <p className="notice" role="alert">
            {error}
          </p>
        )}

        {combos && status !== "error" && (
          <>
            <MealTabs meals={combos.available_meals} selected={combos.meal} onSelect={setMeal} />

            <section aria-busy={status === "loading"}>
              <h2>
                Top {dietLabel}combos for {mealLabel(combos.meal)}
                <small>
                  {" "}
                  · {combos.hall.name} · {formatDate(combos.date)}
                </small>
              </h2>
              {combos.combos.length === 0 ? (
                <p className="notice">
                  No combos match your preferences for this meal. Try removing a filter.
                </p>
              ) : (
                <div className="combo-grid">
                  {combos.combos.map((combo, i) => (
                    <ComboCard
                      key={combo.dishes.map((d) => d.name).join("|")}
                      combo={combo}
                      rank={i + 1}
                    />
                  ))}
                </div>
              )}
              <p className="fine-print">
                Each combo is one dish from up to three different stations. Nutrition is per
                UCLA's listed serving; use − and + to adjust portions. Values marked "est." are
                hand-entered estimates for dishes without a nutrition page.
              </p>
            </section>

            <section>
              <h2>All matching dishes</h2>
              <DishTable items={dishes} />
            </section>
          </>
        )}
      </main>

      <footer className="site-footer">
        Menu and nutrition data from{" "}
        <a href="https://dining.ucla.edu/" target="_blank" rel="noreferrer">
          UCLA Dining
        </a>
        . Not affiliated with UCLA.
      </footer>
    </div>
  );
}
