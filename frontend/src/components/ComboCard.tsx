import { useState } from "react";
import { grams, servingsLabel } from "../format";
import { MAX_SERVINGS, MIN_SERVINGS, plateTotals, stepServings } from "../macros";
import type { Combo } from "../types";
import { MacroBar } from "./MacroBar";

interface Props {
  combo: Combo;
  rank: number;
}

export function ComboCard({ combo, rank }: Props) {
  const [servings, setServings] = useState(() => combo.dishes.map(() => 1));
  const totals = plateTotals(combo.dishes, servings);
  const adjust = (index: number, direction: 1 | -1) =>
    setServings((current) =>
      current.map((value, i) => (i === index ? stepServings(value, direction) : value)),
    );

  return (
    <article className="combo-card" aria-label={`Combo ${rank}`}>
      <header className="combo-card__header">
        <span className="combo-card__rank">#{rank}</span>
        <div className="combo-card__total">
          <strong data-testid="total-protein">{grams(totals.protein_g)}</strong>
          <span>protein</span>
        </div>
      </header>

      <ul className="combo-card__dishes">
        {combo.dishes.map((dish, i) => (
          <li key={dish.name}>
            <div className="dish-info">
              <span className="dish-name">{dish.name}</span>
              <span className="dish-meta">
                {dish.station}
                {dish.serving_size && <> · {dish.serving_size}</>}
                {dish.protein_source === "estimate" && <> · est.</>}
              </span>
            </div>
            <div className="servings" aria-label={`Servings of ${dish.name}`}>
              <button
                type="button"
                aria-label={`Fewer servings of ${dish.name}`}
                disabled={servings[i] <= MIN_SERVINGS}
                onClick={() => adjust(i, -1)}
              >
                −
              </button>
              <span className="servings__count">{servingsLabel(servings[i])}</span>
              <button
                type="button"
                aria-label={`More servings of ${dish.name}`}
                disabled={servings[i] >= MAX_SERVINGS}
                onClick={() => adjust(i, 1)}
              >
                +
              </button>
            </div>
            <span className="dish-protein">{grams(dish.protein_g * servings[i])}</span>
          </li>
        ))}
      </ul>

      <dl className="macro-grid">
        <div>
          <dt>Calories</dt>
          <dd>{Math.round(totals.calories)}</dd>
        </div>
        <div>
          <dt>Carbs</dt>
          <dd>{grams(totals.carbs_g)}</dd>
        </div>
        <div>
          <dt>Fat</dt>
          <dd>{grams(totals.fat_g)}</dd>
        </div>
        <div>
          <dt>Fiber</dt>
          <dd>{grams(totals.fiber_g)}</dd>
        </div>
      </dl>

      {totals.split ? (
        <MacroBar split={totals.split} />
      ) : (
        <p className="combo-card__note">Some dishes have no nutrition data, so totals are partial.</p>
      )}

      {combo.is_vegan && <span className="badge badge--vegan">Vegan</span>}
    </article>
  );
}
