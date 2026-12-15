import { kcal, optionalGrams } from "../format";
import type { MenuItem } from "../types";

interface Props {
  items: MenuItem[];
}

/** Every dish for the meal that fits the user's preferences, highest protein first. */
export function DishTable({ items }: Props) {
  const sorted = [...items].sort((a, b) => (b.protein_g ?? -1) - (a.protein_g ?? -1));
  if (sorted.length === 0) {
    return <p className="notice">No dishes match your preferences for this meal.</p>;
  }
  return (
    <div className="table-scroll">
      <table className="dish-table">
        <thead>
          <tr>
            <th scope="col">Dish</th>
            <th scope="col">Serving</th>
            <th scope="col" className="num">
              Protein
            </th>
            <th scope="col" className="num">
              Calories
            </th>
            <th scope="col" className="num">
              Carbs
            </th>
            <th scope="col" className="num">
              Fat
            </th>
          </tr>
        </thead>
        <tbody>
          {sorted.map((item) => (
            <tr key={`${item.station}-${item.name}`}>
              <td>
                <div className="dish-name">
                  {item.name}
                  {item.is_vegan && <span className="badge badge--vegan badge--small">Vegan</span>}
                </div>
                <span className="dish-meta">{item.station}</span>
              </td>
              <td>{item.serving_size ?? "—"}</td>
              <td className="num">
                {optionalGrams(item.protein_g)}
                {item.protein_source === "estimate" && <span className="est"> est.</span>}
              </td>
              <td className="num">{kcal(item.calories)}</td>
              <td className="num">{optionalGrams(item.carbs_g)}</td>
              <td className="num">{optionalGrams(item.fat_g)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
