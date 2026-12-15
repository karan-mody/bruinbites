import type { CalorieSplit } from "../types";

const SEGMENTS: { key: keyof CalorieSplit; label: string }[] = [
  { key: "protein", label: "Protein" },
  { key: "carbs", label: "Carbs" },
  { key: "fat", label: "Fat" },
];

/** Stacked bar showing the share of calories from protein, carbs and fat. */
export function MacroBar({ split }: { split: CalorieSplit }) {
  const summary = SEGMENTS.map(({ key, label }) => `${label} ${Math.round(split[key])}%`).join(
    ", ",
  );
  return (
    <div className="macro-bar">
      <div className="macro-bar__track" role="img" aria-label={`Calories from ${summary}`}>
        {SEGMENTS.map(({ key }) => (
          <span
            key={key}
            className={`macro-bar__segment macro-bar__segment--${key}`}
            style={{ width: `${split[key]}%` }}
          />
        ))}
      </div>
      <ul className="macro-bar__legend">
        {SEGMENTS.map(({ key, label }) => (
          <li key={key}>
            <span className={`dot dot--${key}`} aria-hidden="true" />
            {label} {Math.round(split[key])}%
          </li>
        ))}
      </ul>
    </div>
  );
}
