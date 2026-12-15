import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import App from "./App";
import { combos, deNeve, hall, menu, plan, school, scripps, scrippsHall } from "./test/fixtures";

function mockApi(overrides: Record<string, unknown> = {}) {
  const routes: Record<string, unknown> = {
    "/api/schools": [school, scripps],
    "/api/halls": [hall, deNeve],
    "/api/halls/bruin-plate/dates": ["2027-01-06"],
    "/api/halls/bruin-plate/combos": combos,
    "/api/halls/bruin-plate/menu": menu,
    "/api/plan": plan,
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

beforeEach(() => {
  localStorage.clear();
  window.location.hash = "";
});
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

test("daily plan view shows each meal, its hall and progress toward targets", async () => {
  mockApi();
  render(<App />);
  fireEvent.click(screen.getByRole("button", { name: "Daily plan" }));

  const lunch = await screen.findByRole("article", { name: "Lunch" });
  expect(within(lunch).getByText("De Neve")).toBeInTheDocument();
  expect(within(lunch).getByText("Seitan Power Bowl")).toBeInTheDocument();
  const breakfast = screen.getByRole("article", { name: "Breakfast" });
  expect(within(breakfast).getByText("2×")).toBeInTheDocument();
  expect(screen.getByRole("progressbar", { name: "Protein" })).toHaveAttribute("aria-valuenow", "99");
  expect(window.location.hash).toBe("#plan");
});

test("submitting new targets requests a new plan and saves them", async () => {
  mockApi();
  window.location.hash = "#plan";
  render(<App />);
  await screen.findByRole("article", { name: "Lunch" });

  fireEvent.change(screen.getByLabelText("Protein (g)"), { target: { value: "180" } });
  fireEvent.click(screen.getByRole("button", { name: "Dinner" }));
  fireEvent.click(screen.getByRole("button", { name: "Plan my day" }));

  await waitFor(() => {
    const url = lastUrl("/api/plan");
    expect(url).toContain("protein=180");
    expect(url).toContain("meals=breakfast%2Clunch");
  });
  expect(JSON.parse(localStorage.getItem("bruinbites.targets")!)).toMatchObject({ protein: 180 });
});

test("switching school loads that school's halls", async () => {
  mockApi();
  render(<App />);
  await screen.findByRole("article", { name: "Combo 1" });
  expect(screen.getByText(/at UCLA dining halls/)).toBeInTheDocument();

  mockApi({ "/api/halls": [scrippsHall], "/api/halls/scripps-malott/combos": combos });
  fireEvent.change(screen.getByRole("combobox", { name: "School" }), {
    target: { value: "scripps" },
  });
  await waitFor(() => expect(lastUrl("/api/halls/scripps-malott/combos")).not.toBe(""));
  expect(lastUrl("/api/halls?")).toContain("school=scripps");
  expect(screen.getByText(/at Scripps dining halls/)).toBeInTheDocument();
  expect(localStorage.getItem("bruinbites.school")).toBe("scripps");
});

test("verifies a school email with a code", async () => {
  mockApi({
    "/api/auth/start": { email: "joe@ucla.edu", school: "ucla", expires_in_seconds: 600 },
    "/api/auth/verify": { token: "tok123", student: { email: "joe@ucla.edu", school } },
  });
  render(<App />);
  await screen.findByRole("article", { name: "Combo 1" });

  fireEvent.click(screen.getByRole("button", { name: "Verify student email" }));
  fireEvent.change(screen.getByRole("textbox", { name: "School email" }), {
    target: { value: "joe@ucla.edu" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Email me a code" }));

  const codeBox = await screen.findByRole("textbox", { name: "6-digit code" });
  const [, startInit] = vi.mocked(fetch).mock.calls.find(([url]) =>
    String(url).startsWith("/api/auth/start"),
  )!;
  expect(startInit?.method).toBe("POST");
  expect(JSON.parse(String(startInit?.body))).toEqual({ email: "joe@ucla.edu", school: "ucla" });

  fireEvent.change(codeBox, { target: { value: "12a3456" } });
  expect(codeBox).toHaveValue("123456");
  fireEvent.click(screen.getByRole("button", { name: "Verify" }));

  expect(await screen.findByText(/Verified UCLA student/)).toBeInTheDocument();
  expect(localStorage.getItem("bruinbites.token")).toBe("tok123");
  expect(screen.queryByRole("combobox", { name: "School" })).not.toBeInTheDocument();
});

test("shows why a sign-in was refused", async () => {
  mockApi({ "/api/auth/start": new Error("Use your UCLA email (@ucla.edu or @g.ucla.edu).") });
  render(<App />);
  await screen.findByRole("article", { name: "Combo 1" });
  fireEvent.click(screen.getByRole("button", { name: "Verify student email" }));
  fireEvent.change(screen.getByRole("textbox", { name: "School email" }), {
    target: { value: "joe@gmail.com" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Email me a code" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Use your UCLA email");
});
