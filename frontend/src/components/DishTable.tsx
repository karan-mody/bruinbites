import { grams } from "../format";
import type { MenuItem } from "../types";

interface Props {
  items: MenuItem[];
}

/** Every vegetarian dish for the meal, highest protein first. */
export function DishTable({ items }: Props) {
  const sorted = [...items].sort((a, b) => (b.protein_g ?? -1) - (a.protein_g ?? -1));
  return (
    <table className="dish-table">
      <thead>
        <tr>
          <th scope="col">Dish</th>
          <th scope="col">Station</th>
          <th scope="col" className="num">
            Protein (est.)
          </th>
        </tr>
      </thead>
      <tbody>
        {sorted.map((item) => (
          <tr key={`${item.station}-${item.name}`}>
            <td>
              {item.name}
              {item.is_vegan && <span className="badge badge--vegan badge--small">Vegan</span>}
            </td>
            <td>{item.station}</td>
            <td className="num">{item.protein_g === null ? "—" : grams(item.protein_g)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
