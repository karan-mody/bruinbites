import { grams } from "../format";
import type { Combo } from "../types";

interface Props {
  combo: Combo;
  rank: number;
}

export function ComboCard({ combo, rank }: Props) {
  return (
    <article className="combo-card" aria-label={`Combo ${rank}`}>
      <header className="combo-card__header">
        <span className="combo-card__rank">#{rank}</span>
        <div className="combo-card__total">
          <strong>{grams(combo.total_protein_g)}</strong>
          <span>protein</span>
        </div>
      </header>
      <ul className="combo-card__dishes">
        {combo.dishes.map((dish) => (
          <li key={dish.name}>
            <div>
              <span className="dish-name">{dish.name}</span>
              <span className="dish-station">{dish.station}</span>
            </div>
            <span className="dish-protein">{grams(dish.protein_g)}</span>
          </li>
        ))}
      </ul>
      {combo.is_vegan && <span className="badge badge--vegan">Vegan</span>}
    </article>
  );
}
