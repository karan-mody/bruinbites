import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import App from "./App";
import type { CombosResponse, MenuResponse } from "./types";

const hall = { slug: "bruin-plate", name: "Bruin Plate", url: "https://dining.ucla.edu/bruin-plate/" };

const combos: CombosResponse = {
  hall,
  date: "2027-01-06",
  meal: "dinner",
  available_meals: ["lunch", "dinner"],
  combos: [
    {
      total_protein_g: 42,
      is_vegan: false,
      dishes: [
        { name: "Grilled Tempeh Skewers", station: "Simply Grilled", protein_g: 17, is_vegan: true },
        { name: "Paneer Tikka Salad", station: "Farmstand", protein_g: 14, is_vegan: false },
        { name: "Margherita Pizza", station: "Stone Fired", protein_g: 11, is_vegan: false },
      ],
    },
  ],
};

const menu: MenuResponse = {
  hall,
  date: "2027-01-06",
  meals: {
    dinner: [
      {
        name: "Brown Rice",
        station: "Harvest",
        is_vegetarian: true,
        is_vegan: true,
        protein_g: 4,
        protein_source: "estimate",
        tags: ["Vegan"],
      },
      {
        name: "Grilled Tempeh Skewers",
        station: "Simply Grilled",
        is_vegetarian: true,
        is_vegan: true,
        protein_g: 17,
        protein_source: "estimate",
        tags: ["Vegan"],
      },
    ],
  },
};

function mockApi(overrides: Record<string, unknown> = {}) {
  const routes: Record<string, unknown> = {
    "/api/halls/bruin-plate/dates": ["2027-01-06"],
    "/api/halls/bruin-plate/combos": combos,
    "/api/halls/bruin-plate/menu": menu,
    ...overrides,
  };
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => {
      const path = url.split("?")[0];
      const body = routes[path];
      return body instanceof Error
        ? new Response(JSON.stringify({ detail: body.message }), { status: 404 })
        : new Response(JSON.stringify(body), { status: 200 });
    }),
  );
}

afterEach(() => vi.unstubAllGlobals());

test("shows the top combos with total protein", async () => {
  mockApi();
  render(<App />);
  const card = await screen.findByRole("article", { name: "Combo 1" });
  expect(within(card).getByText("42g")).toBeInTheDocument();
  expect(within(card).getByText("Paneer Tikka Salad")).toBeInTheDocument();
  expect(screen.getByRole("heading", { name: /Top 1 combos for Dinner/ })).toBeInTheDocument();
});

test("lists vegetarian dishes sorted by protein", async () => {
  mockApi();
  render(<App />);
  const table = await screen.findByRole("table");
  const rows = within(table).getAllByRole("row").slice(1);
  expect(rows[0]).toHaveTextContent("Grilled Tempeh Skewers");
  expect(rows[1]).toHaveTextContent("Brown Rice");
});

test("marks the selected meal tab and refetches when another is clicked", async () => {
  mockApi();
  render(<App />);
  expect(await screen.findByRole("tab", { name: "Dinner" })).toHaveAttribute("aria-selected", "true");

  fireEvent.click(screen.getByRole("tab", { name: "Lunch" }));
  await waitFor(() =>
    expect(fetch).toHaveBeenCalledWith(expect.stringContaining("/combos?meal=lunch")),
  );
});

test("shows the API error message", async () => {
  mockApi({ "/api/halls/bruin-plate/combos": new Error("No menus saved for Bruin Plate yet") });
  render(<App />);
  expect(await screen.findByRole("alert")).toHaveTextContent("No menus saved for Bruin Plate yet");
});
