import { type CSSProperties, useEffect, useState } from "react";
import { api } from "../api";
import { ComboCard } from "../components/ComboCard";
import { DemoBanner } from "../components/DemoBanner";
import { DishTable } from "../components/DishTable";
import { HallPicker } from "../components/HallPicker";
import { MealTabs } from "../components/MealTabs";
import { formatDate, mealLabel } from "../format";
import type { Preferences } from "../preferences";
import { entriesFor } from "../tracker";
import type { CombosResponse, Dish, HallSummary, MenuResponse } from "../types";

const HALL_KEY = "bruinbites.hall";

type Status = "loading" | "ready" | "error";

interface Props {
  halls: HallSummary[];
  prefs: Preferences;
  canLog?: boolean;
}

/** Top combos for one hall and one meal, plus every matching dish. */
export function CombosView({ halls, prefs, canLog = false }: Props) {
  const [savedHall, setHall] = useState(() => localStorage.getItem(HALL_KEY));
  // The remembered hall if it belongs to this school, else its first hall with a menu.
  const hall =
    halls.find((h) => h.slug === savedHall)?.slug ??
    (halls.find((h) => h.latest_menu_date) ?? halls[0])?.slug;
  const [dates, setDates] = useState<string[]>([]);
  const [date, setDate] = useState<string>();
  const [meal, setMeal] = useState<string>();
  const [combos, setCombos] = useState<CombosResponse>();
  const [menu, setMenu] = useState<MenuResponse>();
  const [status, setStatus] = useState<Status>("loading");
  const [error, setError] = useState<string>();

  useEffect(() => {
    setDate(undefined);
    setMeal(undefined);
    if (hall) api.dates(hall).then(setDates).catch(() => setDates([]));
  }, [hall]);

  useEffect(() => {
    if (!hall) return;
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

  const activeMeal = combos?.meal;
  const dishes = activeMeal && menu ? (menu.meals[activeMeal] ?? []) : [];
  const dietLabel = prefs.diet === "any" ? "" : `${prefs.diet} `;

  return (
    <>
      <section className="controls" aria-label="Menu filters">
        {hall && <HallPicker halls={halls} selected={hall} onSelect={selectHall} />}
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

      {status === "error" && (
        <p className="notice" role="alert">
          {error}
        </p>
      )}

      {!combos && status === "loading" && hall && (
        <div className="combo-grid" aria-hidden="true">
          {[0, 1, 2].map((i) => (
            <div key={i} className="skeleton-card" style={{ "--i": i } as CSSProperties}>
              <span className="skeleton skeleton--title" />
              <span className="skeleton" />
              <span className="skeleton" />
              <span className="skeleton skeleton--short" />
            </div>
          ))}
        </div>
      )}

      {combos && status !== "error" && (
        <>
          {combos.is_demo && <DemoBanner what={`This ${combos.hall.name} menu`} />}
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
                    onLog={
                      canLog
                        ? (plate: Dish[], servings: number[]) =>
                            api.addLog(
                              entriesFor(plate, servings, {
                                date: combos.date,
                                meal: combos.meal,
                                hall: combos.hall.slug,
                              }),
                            )
                        : undefined
                    }
                  />
                ))}
              </div>
            )}
            <p className="fine-print">
              Each combo is one dish from up to three different stations. Nutrition is per
              the hall's listed serving; use − and + to adjust portions. Values marked "est." are
              hand-entered estimates for dishes without a nutrition page.
            </p>
          </section>

          <section>
            <h2>All matching dishes</h2>
            <DishTable items={dishes} />
          </section>
        </>
      )}
    </>
  );
}
