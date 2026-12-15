import { fireEvent, render, screen } from "@testing-library/react";
import { combo } from "../test/fixtures";
import { ComboCard } from "./ComboCard";

test("adjusting servings updates the dish and the totals", () => {
  render(<ComboCard combo={combo} rank={1} />);
  expect(screen.getByTestId("total-protein")).toHaveTextContent("52g");

  fireEvent.click(screen.getByRole("button", { name: "More servings of Grilled Tempeh Skewers" }));

  expect(screen.getByText("1.5×")).toBeInTheDocument();
  expect(screen.getByTestId("total-protein")).toHaveTextContent("63g"); // 51.9 + 11.25
  expect(screen.getByText("1065")).toBeInTheDocument(); // 910 + 155 calories
});

test("cannot go below half a serving", () => {
  render(<ComboCard combo={combo} rank={1} />);
  const fewer = screen.getByRole("button", { name: "Fewer servings of Margherita Pizza" });
  fireEvent.click(fewer);
  expect(screen.getByText("0.5×")).toBeInTheDocument();
  expect(fewer).toBeDisabled();
});

test("shows serving sizes", () => {
  render(<ComboCard combo={combo} rank={1} />);
  expect(screen.getByText(/2 skewers/)).toBeInTheDocument();
});
