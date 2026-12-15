import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import App from "./App";
import { combos, deNeve, hall, menu } from "./test/fixtures";

function mockApi(overrides: Record<string, unknown> = {}) {
  const routes: Record<string, unknown> = {
    "/api/halls": [hall, deNeve],
    "/api/halls/bruin-plate/dates": ["2027-01-06"],
    "/api/halls/bruin-plate/combos": combos,
    "/api/halls/bruin-plate/menu": menu,
    ...overrides,
  };
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => {
      const body = routes[url.split("?")[0]];
      return body instanceof Error || body === undefined
        ? new Response(JSON.stringify({ detail: body?.toString().replace("Error: ", "") }), {
            status: 404,
          })
        : new Response(JSON.stringify(body), { status: 200 });
    }),
  );
}

const lastUrl = (path: string) =>
  vi
    .mocked(fetch)
    .mock.calls.map(([url]) => String(url))
    .filter((url) => url.startsWith(path))
    .at(-1) ?? "";

beforeEach(() => localStorage.clear());
afterEach(() => vi.unstubAllGlobals());

test("shows the top combos with macros", async () => {
  mockApi();
  render(<App />);
  const card = await screen.findByRole("article", { name: "Combo 1" });
  expect(within(card).getByTestId("total-protein")).toHaveTextContent("52g");
  expect(within(card).getByText("Paneer Tikka Salad")).toBeInTheDocument();
  expect(within(card).getByText("910")).toBeInTheDocument(); // calories
  expect(within(card).getByRole("img", { name: /Calories from Protein/ })).toBeInTheDocument();
});

test("lists matching dishes sorted by protein", async () => {
  mockApi();
  render(<App />);
  const table = await screen.findByRole("table");
  const rows = within(table).getAllByRole("row").slice(1);
  expect(rows[0]).toHaveTextContent("Grilled Tempeh Skewers");
  expect(rows[1]).toHaveTextContent("Brown Rice");
});

test("refetches when another meal tab is clicked", async () => {
  mockApi();
  render(<App />);
  expect(await screen.findByRole("tab", { name: "Dinner" })).toHaveAttribute("aria-selected", "true");
  fireEvent.click(screen.getByRole("tab", { name: "Lunch" }));
  await waitFor(() => expect(lastUrl("/api/halls/bruin-plate/combos")).toContain("meal=lunch"));
});

test("sends preferences to the API and remembers them", async () => {
  mockApi();
  render(<App />);
  await screen.findByRole("article", { name: "Combo 1" });

  fireEvent.click(screen.getByRole("button", { name: "Vegan" }));
  fireEvent.click(screen.getByRole("button", { name: "Soy" }));

  await waitFor(() => {
    const url = lastUrl("/api/halls/bruin-plate/combos");
    expect(url).toContain("diet=vegan");
    expect(url).toContain("avoid=soy");
  });
  expect(JSON.parse(localStorage.getItem("bruinbites.preferences")!)).toMatchObject({
    diet: "vegan",
    avoid: ["soy"],
  });
});

test("switching halls loads that hall's menu", async () => {
  mockApi({ "/api/halls/de-neve/combos": new Error("No menus saved for De Neve yet") });
  render(<App />);
  const picker = await screen.findByLabelText("Dining hall");
  fireEvent.change(picker, { target: { value: "de-neve" } });
  expect(await screen.findByRole("alert")).toHaveTextContent("No menus saved for De Neve yet");
});
