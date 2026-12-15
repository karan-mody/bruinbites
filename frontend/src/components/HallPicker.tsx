import type { HallSummary } from "../types";

interface Props {
  halls: HallSummary[];
  selected: string;
  onSelect: (slug: string) => void;
}

const GROUPS: { kind: HallSummary["kind"]; label: string }[] = [
  { kind: "residential", label: "Dining halls" },
  { kind: "takeout", label: "Takeout" },
];

export function HallPicker({ halls, selected, onSelect }: Props) {
  return (
    <label className="field">
      <span>Dining hall</span>
      <select value={selected} onChange={(e) => onSelect(e.target.value)}>
        {GROUPS.map(({ kind, label }) => (
          <optgroup key={kind} label={label}>
            {halls
              .filter((hall) => hall.kind === kind)
              .map((hall) => (
                <option key={hall.slug} value={hall.slug}>
                  {hall.name}
                  {hall.latest_menu_date ? "" : " (no menu yet)"}
                  {hall.latest_menu_is_demo ? " (demo menu)" : ""}
                </option>
              ))}
          </optgroup>
        ))}
      </select>
    </label>
  );
}
