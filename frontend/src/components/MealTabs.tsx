import { mealLabel } from "../format";
import { useIndicator } from "../motion";

interface Props {
  meals: string[];
  selected: string;
  onSelect: (meal: string) => void;
}

export function MealTabs({ meals, selected, onSelect }: Props) {
  const ref = useIndicator<HTMLDivElement>(".meal-tab--active", [selected, meals.join()]);
  return (
    <div className="meal-tabs" role="tablist" aria-label="Meal" ref={ref}>
      {meals.map((meal) => (
        <button
          key={meal}
          role="tab"
          aria-selected={meal === selected}
          className={meal === selected ? "meal-tab meal-tab--active" : "meal-tab"}
          onClick={() => onSelect(meal)}
        >
          {mealLabel(meal)}
        </button>
      ))}
    </div>
  );
}
