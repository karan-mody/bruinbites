import type { CSSProperties } from "react";
import { percentOf } from "../targets";
import { AnimatedNumber } from "./AnimatedNumber";

interface Row {
  label: string;
  value: number;
  target: number | null;
  unit: string;
}

/** Day totals against the user's targets, one bar per nutrient. */
export function TargetProgress({ rows }: { rows: Row[] }) {
  return (
    <ul className="target-progress">
      {rows
        .filter((row): row is Row & { target: number } => row.target !== null)
        .map(({ label, value, target, unit }, i) => {
          const pct = percentOf(value, target);
          const tone = pct >= 95 && pct <= 105 ? "on" : pct > 105 ? "over" : "under";
          return (
            <li key={label} style={{ "--i": i } as CSSProperties}>
              <div className="target-progress__label">
                <span>{label}</span>
                <span>
                  <strong>
                    <AnimatedNumber value={value} />
                    {unit}
                  </strong>{" "}
                  / {Math.round(target)}
                  {unit} <span className={`pct pct--${tone}`}>{pct}%</span>
                </span>
              </div>
              <div
                className="target-progress__track"
                role="progressbar"
                aria-label={label}
                aria-valuenow={pct}
                aria-valuemin={0}
                aria-valuemax={100}
              >
                <span
                  className={`target-progress__fill target-progress__fill--${tone}`}
                  style={{ width: `${Math.min(pct, 100)}%` }}
                />
              </div>
            </li>
          );
        })}
    </ul>
  );
}
