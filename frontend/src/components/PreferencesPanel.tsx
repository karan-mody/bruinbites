import { useState } from "react";
import { useIndicator } from "../motion";
import { ALLERGENS, type Diet, type Preferences, type RankBy } from "../preferences";

interface Props {
  prefs: Preferences;
  onChange: (prefs: Preferences) => void;
}

const DIETS: { value: Diet; label: string }[] = [
  { value: "vegetarian", label: "Vegetarian" },
  { value: "vegan", label: "Vegan" },
  { value: "any", label: "Anything" },
];

const RANKINGS: { value: RankBy; label: string }[] = [
  { value: "protein", label: "Most protein" },
  { value: "lean", label: "Most protein per calorie" },
];

export function PreferencesPanel({ prefs, onChange }: Props) {
  const dietRef = useIndicator<HTMLDivElement>(".segmented__option.is-active", [prefs.diet]);
  // Keep the raw text while typing; commit the parsed list on blur or Enter.
  const [excludeText, setExcludeText] = useState(prefs.exclude.join(", "));
  const update = (patch: Partial<Preferences>) => onChange({ ...prefs, ...patch });

  const toggleAllergen = (key: string) =>
    update({
      avoid: prefs.avoid.includes(key)
        ? prefs.avoid.filter((a) => a !== key)
        : [...prefs.avoid, key],
    });

  const commitExclude = () =>
    update({
      exclude: excludeText
        .split(",")
        .map((word) => word.trim())
        .filter(Boolean),
    });

  return (
    <section className="prefs" aria-label="Food preferences">
      <fieldset className="prefs__group">
        <legend>Diet</legend>
        <div className="segmented" ref={dietRef}>
          {DIETS.map(({ value, label }) => (
            <button
              key={value}
              type="button"
              aria-pressed={prefs.diet === value}
              className={prefs.diet === value ? "segmented__option is-active" : "segmented__option"}
              onClick={() => update({ diet: value })}
            >
              {label}
            </button>
          ))}
        </div>
      </fieldset>

      <fieldset className="prefs__group">
        <legend>Avoid</legend>
        <div className="chips">
          {ALLERGENS.map(({ key, label }) => (
            <button
              key={key}
              type="button"
              aria-pressed={prefs.avoid.includes(key)}
              className={prefs.avoid.includes(key) ? "chip is-active" : "chip"}
              onClick={() => toggleAllergen(key)}
            >
              {label}
            </button>
          ))}
        </div>
      </fieldset>

      <div className="prefs__row">
        <label className="field">
          <span>Exclude ingredients</span>
          <input
            type="text"
            placeholder="e.g. mushroom, olive"
            value={excludeText}
            onChange={(e) => setExcludeText(e.target.value)}
            onBlur={commitExclude}
            onKeyDown={(e) => e.key === "Enter" && commitExclude()}
          />
        </label>

        <label className="field">
          <span>Rank by</span>
          <select
            value={prefs.rankBy}
            onChange={(e) => update({ rankBy: e.target.value as RankBy })}
          >
            {RANKINGS.map(({ value, label }) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </label>

        <label className="field field--narrow">
          <span>Max calories</span>
          <input
            type="number"
            min={100}
            step={50}
            placeholder="No limit"
            value={prefs.maxCalories ?? ""}
            onChange={(e) =>
              update({ maxCalories: e.target.value ? Number(e.target.value) : null })
            }
          />
        </label>
      </div>
    </section>
  );
}
