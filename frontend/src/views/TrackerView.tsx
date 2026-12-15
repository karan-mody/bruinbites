import { type CSSProperties, type FormEvent, useCallback, useEffect, useState } from "react";
import { AnimatedNumber } from "../components/AnimatedNumber";
import { api } from "../api";
import { TargetProgress } from "../components/TargetProgress";
import { formatDate, grams, mealLabel, servingsLabel } from "../format";
import { MAX_SERVINGS, MIN_SERVINGS, stepServings } from "../macros";
import { isoDate, LOG_MEALS, monthWeeks, parseIsoDate } from "../tracker";
import type { CalendarResponse, LogDay, Period } from "../types";

const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

interface Props {
  signedIn: boolean;
  /** Today in the user's time zone; injectable for tests. */
  today?: string;
}

const EMPTY_FOOD = { name: "", meal: "snack", calories: "", protein: "", carbs: "", fat: "" };

/** Month calendar of logged macros against goals, plus the selected day's log. */
export function TrackerView({ signedIn, today = isoDate(new Date()) }: Props) {
  const [month, setMonth] = useState(() => {
    const d = parseIsoDate(today);
    return { year: d.getFullYear(), month: d.getMonth() };
  });
  const [selected, setSelected] = useState(today);
  const [calendar, setCalendar] = useState<CalendarResponse>();
  const [day, setDay] = useState<LogDay>();
  const [food, setFood] = useState(EMPTY_FOOD);
  const [error, setError] = useState<string>();

  const weeks = monthWeeks(month.year, month.month);
  const start = weeks[0][0];
  const end = weeks.at(-1)!.at(-1)!;

  const reload = useCallback(() => {
    if (!signedIn) return;
    Promise.all([api.calendar(start, end), api.logDay(selected)])
      .then(([cal, log]) => {
        setCalendar(cal);
        setDay(log);
        setError(undefined);
      })
      .catch((err: Error) => setError(err.message));
  }, [signedIn, start, end, selected]);

  useEffect(reload, [reload]);

  if (!signedIn) {
    return (
      <p className="notice">
        Verify your school email (at the top of the page) to keep a meal log. Then you can log
        combos and planned meals, add your own foods, and see your macros over time here.
      </p>
    );
  }

  const shiftMonth = (delta: number) => {
    const d = new Date(month.year, month.month + delta, 1);
    setMonth({ year: d.getFullYear(), month: d.getMonth() });
  };

  const change = (action: Promise<unknown>) =>
    action.then(reload).catch((err: Error) => setError(err.message));

  const addFood = (event: FormEvent) => {
    event.preventDefault();
    change(
      api.addLog([
        {
          date: selected,
          meal: food.meal,
          name: food.name,
          hall: null,
          servings: 1,
          calories: Number(food.calories),
          protein_g: Number(food.protein),
          carbs_g: Number(food.carbs || 0),
          fat_g: Number(food.fat || 0),
          fiber_g: 0,
        },
      ]),
    ).then(() => setFood(EMPTY_FOOD));
  };

  const byDate = new Map(calendar?.days.map((d) => [d.date, d]));
  const goals = calendar?.goals;
  const monthName = new Date(month.year, month.month, 1).toLocaleDateString("en-US", {
    month: "long",
    year: "numeric",
  });
  const inMonth = (iso: string) => parseIsoDate(iso).getMonth() === month.month;

  return (
    <>
      {error && (
        <p className="notice" role="alert">
          {error}
        </p>
      )}

      {calendar && (
        <section className="tracker-stats" aria-label="Tracker summary">
          <Stat i={0} label="Current streak" value={calendar.streaks.current} format={days} />
          <Stat i={1} label="Longest streak" value={calendar.streaks.longest} format={days} />
          <Stat
            i={2}
            label="Days on target"
            value={calendar.summary.days_on_target}
            format={(v) => `${Math.round(v)} / ${calendar.summary.days_logged}`}
          />
          <Stat i={3} label="Avg protein" value={calendar.summary.average.protein_g} format={grams} />
          <Stat i={4} label="Avg calories" value={calendar.summary.average.calories} />
        </section>
      )}
      {goals && goals.protein_g === null && (
        <p className="notice">Set your goals on the Daily plan tab to see which days hit them.</p>
      )}

      <section className="tracker-calendar" aria-label="Calendar">
        <header className="tracker-calendar__header">
          <button type="button" className="link-button" onClick={() => shiftMonth(-1)} aria-label="Previous month">
            ‹ Prev
          </button>
          <h2>{monthName}</h2>
          <button type="button" className="link-button" onClick={() => shiftMonth(1)} aria-label="Next month">
            Next ›
          </button>
        </header>
        <div className="calendar-grid" role="grid">
          {[...WEEKDAYS, "Week avg"].map((w) => (
            <span key={w} className="calendar-grid__weekday" role="columnheader">
              {w}
            </span>
          ))}
          {weeks.map((week, i) => (
            <div key={week[0]} className="calendar-grid__row" role="row">
              {week.map((iso, d) => {
                const stats = byDate.get(iso);
                const future = iso > today;
                const tone = !stats?.entries ? "empty" : stats.on_target ? "on" : "logged";
                return (
                  <button
                    key={iso}
                    type="button"
                    role="gridcell"
                    disabled={future}
                    aria-selected={iso === selected}
                    aria-label={`${formatDate(iso)}${stats?.entries ? `, ${Math.round(stats.totals.protein_g)}g protein` : ""}${stats?.on_target ? ", on target" : ""}`}
                    className={[
                      "calendar-day",
                      `calendar-day--${tone}`,
                      inMonth(iso) ? "" : "calendar-day--outside",
                      iso === selected ? "is-selected" : "",
                      iso === today ? "is-today" : "",
                    ].join(" ")}
                    style={{ "--i": i * 7 + d } as CSSProperties}
                    onClick={() => setSelected(iso)}
                  >
                    <span className="calendar-day__number">{parseIsoDate(iso).getDate()}</span>
                    {stats?.entries ? (
                      <>
                        <span className="calendar-day__protein">{grams(stats.totals.protein_g)}</span>
                        <span className="calendar-day__cal">{Math.round(stats.totals.calories)} cal</span>
                      </>
                    ) : null}
                  </button>
                );
              })}
              <WeekAverage week={calendar?.weeks[i]} />
            </div>
          ))}
        </div>
        <p className="fine-print">
          Green days hit your goals: protein at least 95% of the goal and calories no more than
          110%. Averages only count days with something logged.
        </p>
      </section>

      {day && (
        <section className="tracker-day" aria-label="Day log">
          <h2>
            {selected === today ? "Today" : formatDate(selected)}
            <small> · {grams(day.totals.protein_g)} protein · {Math.round(day.totals.calories)} cal</small>
          </h2>
          {day.goals.protein_g !== null && (
            <div className="plan-summary">
              <TargetProgress
                rows={[
                  { label: "Protein", value: day.totals.protein_g, target: day.goals.protein_g, unit: "g" },
                  { label: "Calories", value: day.totals.calories, target: day.goals.calories, unit: "" },
                  { label: "Carbs", value: day.totals.carbs_g, target: day.goals.carbs_g, unit: "g" },
                  { label: "Fat", value: day.totals.fat_g, target: day.goals.fat_g, unit: "g" },
                ]}
              />
            </div>
          )}

          {day.entries.length === 0 ? (
            <p className="notice">
              Nothing logged yet. Use "Log this meal" on a combo or plan, or add a food below.
            </p>
          ) : (
            <ul className="log-list">
              {day.entries.map((entry, i) => (
                <li key={entry.id} style={{ "--i": i } as CSSProperties}>
                  <span className="log-list__meal">{mealLabel(entry.meal)}</span>
                  <div className="dish-info">
                    <span className="dish-name">{entry.name}</span>
                    <span className="dish-meta">
                      {Math.round(entry.calories * entry.servings)} cal ·{" "}
                      {grams(entry.carbs_g * entry.servings)} carbs · {grams(entry.fat_g * entry.servings)} fat
                    </span>
                  </div>
                  <div className="servings" aria-label={`Servings of ${entry.name}`}>
                    <button
                      type="button"
                      aria-label={`Fewer servings of ${entry.name}`}
                      disabled={entry.servings <= MIN_SERVINGS}
                      onClick={() => change(api.updateLog(entry.id, stepServings(entry.servings, -1)))}
                    >
                      −
                    </button>
                    <span className="servings__count">{servingsLabel(entry.servings)}</span>
                    <button
                      type="button"
                      aria-label={`More servings of ${entry.name}`}
                      disabled={entry.servings >= MAX_SERVINGS}
                      onClick={() => change(api.updateLog(entry.id, stepServings(entry.servings, 1)))}
                    >
                      +
                    </button>
                  </div>
                  <span className="dish-protein">{grams(entry.protein_g * entry.servings)}</span>
                  <button
                    type="button"
                    className="link-button"
                    aria-label={`Remove ${entry.name}`}
                    onClick={() => change(api.deleteLog(entry.id))}
                  >
                    Remove
                  </button>
                </li>
              ))}
            </ul>
          )}

          <form className="custom-food" onSubmit={addFood} aria-label="Add your own food">
            <h3>Add your own food</h3>
            <div className="prefs__row">
              <label className="field">
                <span>Food</span>
                <input
                  required
                  placeholder="e.g. Protein shake"
                  value={food.name}
                  onChange={(e) => setFood({ ...food, name: e.target.value })}
                />
              </label>
              <label className="field field--narrow">
                <span>Meal</span>
                <select value={food.meal} onChange={(e) => setFood({ ...food, meal: e.target.value })}>
                  {LOG_MEALS.map((m) => (
                    <option key={m} value={m}>
                      {m === "snack" ? "Snack" : mealLabel(m)}
                    </option>
                  ))}
                </select>
              </label>
              {(
                [
                  ["calories", "Calories"],
                  ["protein", "Protein (g)"],
                  ["carbs", "Carbs (g)"],
                  ["fat", "Fat (g)"],
                ] as const
              ).map(([key, label]) => (
                <label key={key} className="field field--narrow">
                  <span>{label}</span>
                  <input
                    type="number"
                    min={0}
                    step="any"
                    required={key === "calories" || key === "protein"}
                    value={food[key]}
                    onChange={(e) => setFood({ ...food, [key]: e.target.value })}
                  />
                </label>
              ))}
            </div>
            <button type="submit" className="primary-button">
              Add to {selected === today ? "today" : formatDate(selected)}
            </button>
          </form>
        </section>
      )}
    </>
  );
}

const days = (v: number) => `${Math.round(v)} ${Math.round(v) === 1 ? "day" : "days"}`;

function Stat({
  i,
  label,
  value,
  format,
}: {
  i: number;
  label: string;
  value: number;
  format?: (v: number) => string;
}) {
  return (
    <div className="tracker-stat" style={{ "--i": i } as CSSProperties}>
      <span>{label}</span>
      <strong>
        <AnimatedNumber value={value} format={format} />
      </strong>
    </div>
  );
}

function WeekAverage({ week }: { week: Period | undefined }) {
  return (
    <div className="calendar-week" role="gridcell">
      {week && week.days_logged > 0 ? (
        <>
          <strong>{grams(week.average.protein_g)}</strong>
          <span>{Math.round(week.average.calories)} cal</span>
          <span>
            {week.days_on_target}/{week.days_logged} on target
          </span>
        </>
      ) : (
        <span>—</span>
      )}
    </div>
  );
}
