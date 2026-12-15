import { mealLabel } from "../format";

interface Props {
  meals: string[];
  selected: string;
  onSelect: (meal: string) => void;
}

export function MealTabs({ meals, selected, onSelect }: Props) {
  return (
    <div className="meal-tabs" role="tablist" aria-label="Meal">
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
