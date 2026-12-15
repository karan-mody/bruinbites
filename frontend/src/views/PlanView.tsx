import { type FormEvent, useEffect, useState } from "react";
import { api } from "../api";
import { DemoBanner } from "../components/DemoBanner";
import { PlanMealCard } from "../components/PlanMealCard";
import { TargetProgress } from "../components/TargetProgress";
import { formatDate, mealLabel } from "../format";
import type { Preferences } from "../preferences";
import { loadTargets, PLAN_MEALS, saveTargets, type Targets } from "../targets";
import { entriesFor, goalsFromTargets } from "../tracker";
import type { HallSummary, PlannedMeal, PlanResponse } from "../types";

interface Props {
  halls: HallSummary[];
  prefs: Preferences;
  school: string;
  /** True when signed in: goals sync to the account and meals can be logged. */
  signedIn?: boolean;
}

const numberOrNull = (value: string) => (value ? Number(value) : null);

/** Enter daily targets and get a breakfast/lunch/dinner plan across halls. */
export function PlanView({ halls, prefs, school, signedIn = false }: Props) {
  const [targets, setTargets] = useState<Targets>(() => loadTargets());
  const [draft, setDraft] = useState<Targets>(targets);
  const [plan, setPlan] = useState<PlanResponse>();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string>();

  // Saved hall choices from another school don't apply here.
  const hallKey = halls.map((h) => h.slug).join(",");
  useEffect(() => {
    if (!hallKey) return;
    const own = new Set(hallKey.split(","));
    const scoped = { ...targets, halls: targets.halls.filter((h) => own.has(h)) };
    let cancelled = false;
    setLoading(true);
    api
      .plan(scoped, prefs, school)
      .then((response) => {
        if (cancelled) return;
        setPlan(response);
        setError(undefined);
      })
      .catch((err: Error) => !cancelled && setError(err.message))
      .finally(() => !cancelled && setLoading(false));
    return () => {
      cancelled = true;
    };
  }, [targets, prefs, school, hallKey]);

  const submit = (event: FormEvent) => {
    event.preventDefault();
    saveTargets(draft);
    setTargets(draft);
    if (signedIn) api.setGoals(goalsFromTargets(draft)).catch(() => undefined);
  };

  const toggle = (list: string[], value: string) =>
    list.includes(value) ? list.filter((v) => v !== value) : [...list, value];

  const hallsWithMenus = halls.filter((h) => h.latest_menu_date);

  return (
    <>
      <form className="plan-form" onSubmit={submit} aria-label="Daily targets">
        <div className="prefs__row">
          <label className="field field--narrow">
            <span>Protein (g)</span>
            <input
              type="number"
              min={10}
              max={500}
              required
              value={draft.protein}
              onChange={(e) => setDraft({ ...draft, protein: Number(e.target.value) })}
            />
          </label>
          <label className="field field--narrow">
            <span>Calories</span>
            <input
              type="number"
              min={500}
              max={10000}
              step={50}
              required
              value={draft.calories}
              onChange={(e) => setDraft({ ...draft, calories: Number(e.target.value) })}
            />
          </label>
          <label className="field field--narrow">
            <span>Carbs (g)</span>
            <input
              type="number"
              min={0}
              placeholder="Any"
              value={draft.carbs ?? ""}
              onChange={(e) => setDraft({ ...draft, carbs: numberOrNull(e.target.value) })}
            />
          </label>
          <label className="field field--narrow">
            <span>Fat (g)</span>
            <input
              type="number"
              min={0}
              placeholder="Any"
              value={draft.fat ?? ""}
              onChange={(e) => setDraft({ ...draft, fat: numberOrNull(e.target.value) })}
            />
          </label>
        </div>

        <fieldset className="prefs__group">
          <legend>Meals</legend>
          <div className="chips">
            {PLAN_MEALS.map((meal) => (
              <button
                key={meal}
                type="button"
                aria-pressed={draft.meals.includes(meal)}
                className={draft.meals.includes(meal) ? "chip is-selected" : "chip"}
                onClick={() => setDraft({ ...draft, meals: toggle(draft.meals, meal) })}
              >
                {mealLabel(meal)}
              </button>
            ))}
          </div>
        </fieldset>

        {hallsWithMenus.length > 1 && (
          <fieldset className="prefs__group">
            <legend>Only these halls (leave empty for all)</legend>
            <div className="chips">
              {hallsWithMenus.map((hall) => (
                <button
                  key={hall.slug}
                  type="button"
                  aria-pressed={draft.halls.includes(hall.slug)}
                  className={draft.halls.includes(hall.slug) ? "chip is-selected" : "chip"}
                  onClick={() => setDraft({ ...draft, halls: toggle(draft.halls, hall.slug) })}
                >
                  {hall.name}
                </button>
              ))}
            </div>
          </fieldset>
        )}

        <button type="submit" className="primary-button" disabled={draft.meals.length === 0}>
          Plan my day
        </button>
      </form>

      {error && (
        <p className="notice" role="alert">
          {error}
        </p>
      )}

      {plan && !error && (
        <section aria-busy={loading}>
          <h2>
            Your plan
            <small> · {formatDate(plan.date)}</small>
          </h2>

          {plan.is_demo && <DemoBanner what="At least one hall in this plan" />}
          <div className="plan-summary">
            <TargetProgress
              rows={[
                {
                  label: "Protein",
                  value: plan.totals.protein_g,
                  target: plan.targets.protein_g,
                  unit: "g",
                },
                {
                  label: "Calories",
                  value: plan.totals.calories,
                  target: plan.targets.calories,
                  unit: "",
                },
                { label: "Carbs", value: plan.totals.carbs_g, target: plan.targets.carbs_g, unit: "g" },
                { label: "Fat", value: plan.totals.fat_g, target: plan.targets.fat_g, unit: "g" },
              ]}
            />
          </div>

          {plan.missing_meals.length > 0 && (
            <p className="notice">
              Nothing matching your preferences is served for{" "}
              {plan.missing_meals.map(mealLabel).join(" and ")} that day.
            </p>
          )}

          <div className="plan-grid">
            {plan.meals.map((meal, i) => (
              <PlanMealCard
                key={meal.meal}
                meal={meal}
                index={i}
                onLog={
                  signedIn
                    ? (m: PlannedMeal) =>
                        api.addLog(
                          entriesFor(
                            m.dishes,
                            m.dishes.map((d) => d.servings),
                            { date: plan.date, meal: m.meal, hall: m.hall.slug },
                          ),
                        )
                    : undefined
                }
              />
            ))}
          </div>
          <p className="fine-print">
            Servings are multiples of the hall's listed serving size (2× = two servings). The plan
            only uses dishes with published nutrition, and never repeats a dish.
          </p>
        </section>
      )}
    </>
  );
}
