import { grams, mealLabel, servingsLabel } from "../format";
import type { PlannedMeal } from "../types";
import type { CSSProperties } from "react";
import { AnimatedNumber } from "./AnimatedNumber";
import { LogButton } from "./LogButton";

interface Props {
  meal: PlannedMeal;
  index?: number;
  onLog?: (meal: PlannedMeal) => Promise<unknown>;
}

export function PlanMealCard({ meal, index = 0, onLog }: Props) {
  return (
    <article
      className="plan-meal"
      aria-label={mealLabel(meal.meal)}
      style={{ "--i": index } as CSSProperties}
    >
      <header className="plan-meal__header">
        <div>
          <h3>{mealLabel(meal.meal)}</h3>
          <span className="plan-meal__hall">{meal.hall.name}</span>
        </div>
        <div className="plan-meal__totals">
          <strong>
            <AnimatedNumber value={meal.totals.protein_g} format={grams} />
          </strong>{" "}
          protein
          <span>{Math.round(meal.totals.calories)} cal</span>
        </div>
      </header>
      <ul className="plan-meal__dishes">
        {meal.dishes.map((dish) => (
          <li key={dish.name}>
            <span className="servings-badge">{servingsLabel(dish.servings)}</span>
            <div className="dish-info">
              <span className="dish-name">{dish.name}</span>
              <span className="dish-meta">
                {dish.station}
                {dish.serving_size && <> · {dish.serving_size} per serving</>}
              </span>
            </div>
            <span className="dish-protein">{grams(dish.protein_g * dish.servings)}</span>
          </li>
        ))}
      </ul>
      <p className="plan-meal__macros">
        Carbs {grams(meal.totals.carbs_g)} · Fat {grams(meal.totals.fat_g)} · Fiber{" "}
        {grams(meal.totals.fiber_g)}
      </p>
      {onLog && <LogButton label={`Log ${mealLabel(meal.meal).toLowerCase()}`} onLog={() => onLog(meal)} />}
    </article>
  );
}
