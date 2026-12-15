import { useEffect, useState } from "react";
import { api } from "./api";
import { ComboCard } from "./components/ComboCard";
import { DishTable } from "./components/DishTable";
import { MealTabs } from "./components/MealTabs";
import { formatDate, mealLabel } from "./format";
import type { CombosResponse, MenuResponse } from "./types";

const HALL = "bruin-plate";

type Status = "loading" | "ready" | "error";

export default function App() {
  const [dates, setDates] = useState<string[]>([]);
  const [date, setDate] = useState<string>();
  const [meal, setMeal] = useState<string>();
  const [combos, setCombos] = useState<CombosResponse>();
  const [menu, setMenu] = useState<MenuResponse>();
  const [status, setStatus] = useState<Status>("loading");
  const [error, setError] = useState<string>();

  useEffect(() => {
    api.dates(HALL).then(setDates).catch(() => setDates([]));
  }, []);

  useEffect(() => {
    let cancelled = false;
    setStatus("loading");
    Promise.all([api.combos(HALL, date, meal), api.menu(HALL, date)])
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
  }, [date, meal]);

  const activeMeal = combos?.meal;
  const dishes = activeMeal && menu ? (menu.meals[activeMeal] ?? []) : [];

  return (
    <div className="page">
      <header className="site-header">
        <h1>
          Bruin<span>Bites</span>
        </h1>
        <p>The highest-protein vegetarian plates at UCLA dining halls.</p>
      </header>

      <main>
        <section className="controls" aria-label="Menu filters">
          <div className="hall-name">{combos?.hall.name ?? "Bruin Plate"}</div>
          {dates.length > 0 && (
            <label className="date-picker">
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
                Top {combos.combos.length} combos for {mealLabel(combos.meal)}
                <small> · {formatDate(combos.date)}</small>
              </h2>
              {combos.combos.length === 0 ? (
                <p className="notice">No vegetarian dishes with protein data for this meal.</p>
              ) : (
                <div className="combo-grid">
                  {combos.combos.map((combo, i) => (
                    <ComboCard key={combo.dishes.map((d) => d.name).join("|")} combo={combo} rank={i + 1} />
                  ))}
                </div>
              )}
              <p className="fine-print">
                Each combo is one dish from up to three different stations. Protein values are
                hand-entered estimates per typical serving.
              </p>
            </section>

            <section>
              <h2>All vegetarian dishes</h2>
              <DishTable items={dishes} />
            </section>
          </>
        )}
      </main>

      <footer className="site-footer">
        Menu data from{" "}
        <a href="https://dining.ucla.edu/" target="_blank" rel="noreferrer">
          UCLA Dining
        </a>
        . Not affiliated with UCLA.
      </footer>
    </div>
  );
}
