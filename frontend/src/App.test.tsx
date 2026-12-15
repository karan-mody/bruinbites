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

const tagline = () => document.querySelector(".hero__title")?.textContent ?? "";

beforeEach(() => {
  localStorage.clear();
  window.location.hash = "";
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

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
  expect(tagline()).toMatch(/at UCLA dining halls/);

  mockApi({ "/api/halls": [scrippsHall], "/api/halls/scripps-malott/combos": combos });
  fireEvent.change(screen.getByRole("combobox", { name: "School" }), {
    target: { value: "scripps" },
  });
  await waitFor(() => expect(lastUrl("/api/halls/scripps-malott/combos")).not.toBe(""));
  expect(lastUrl("/api/halls?")).toContain("school=scripps");
  expect(tagline()).toMatch(/at Scripps dining halls/);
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

const signedInRoutes = {
  "/api/me": {
    email: "joe@ucla.edu",
    school,
    goals: { protein_g: 140, calories: 2200, carbs_g: null, fat_g: null },
  },
  "/api/log": [],
};

const requestsTo = (path: string) =>
  vi
    .mocked(fetch)
    .mock.calls.filter(([url]) => String(url).split("?")[0] === path)
    .map(([, init]) => init);

test("signed-in students can log a combo", async () => {
  localStorage.setItem("bruinbites.token", "tok");
  mockApi(signedInRoutes);
  render(<App />);
  const card = await screen.findByRole("article", { name: "Combo 1" });
  fireEvent.click(within(card).getByRole("button", { name: "Log this meal" }));
  expect(await within(card).findByRole("button", { name: "Logged ✓" })).toBeDisabled();

  const post = requestsTo("/api/log").find((init) => init?.method === "POST")!;
  const entries = JSON.parse(String(post.body));
  expect(entries[0]).toMatchObject({ hall: "bruin-plate", date: combos.date, servings: 1 });
  expect(entries).toHaveLength(combos.combos[0].dishes.length);
  expect(String(new Headers(post.headers).get("Authorization"))).toBe("Bearer tok");
});

test("visitors don't see log buttons and the tracker asks them to verify", async () => {
  mockApi();
  render(<App />);
  const card = await screen.findByRole("article", { name: "Combo 1" });
  expect(within(card).queryByRole("button", { name: "Log this meal" })).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Tracker" }));
  expect(await screen.findByText(/Verify your school email/)).toBeInTheDocument();
});

test("the tracker shows streaks, the calendar and the day's log", async () => {
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(new Date(2026, 11, 15, 12));
  localStorage.setItem("bruinbites.token", "tok");
  window.location.hash = "#tracker";
  const goals = signedInRoutes["/api/me"].goals;
  const totals = (protein_g: number, calories: number) => ({
    calories,
    protein_g,
    carbs_g: 100,
    fat_g: 50,
    fiber_g: 10,
  });
  mockApi({
    ...signedInRoutes,
    "/api/log/calendar": {
      start: "2026-11-30",
      end: "2027-01-03",
      goals,
      days: [
        { date: "2026-12-14", entries: 3, totals: totals(150, 2100), on_target: true },
        { date: "2026-12-15", entries: 1, totals: totals(40, 500), on_target: false },
      ],
      weeks: [],
      summary: {
        start: "2026-11-30",
        end: "2027-01-03",
        days_logged: 2,
        days_on_target: 1,
        average: totals(95, 1300),
      },
      streaks: { current: 1, longest: 4 },
    },
    "/api/log": {
      date: "2026-12-15",
      goals,
      entries: [
        {
          id: 7,
          date: "2026-12-15",
          meal: "lunch",
          name: "Tofu Bowl",
          hall: "bruin-plate",
          servings: 1,
          calories: 500,
          protein_g: 40,
          carbs_g: 60,
          fat_g: 12,
          fiber_g: 5,
        },
      ],
      totals: totals(40, 500),
      on_target: false,
    },
  });
  render(<App />);

  const summary = await screen.findByRole("region", { name: "Tracker summary" });
  expect(within(summary).getByText("4 days")).toBeInTheDocument(); // longest streak
  expect(within(summary).getByText("1 / 2")).toBeInTheDocument();
  expect(screen.getByRole("gridcell", { name: /Dec 14, 150g protein, on target/ })).toHaveClass(
    "calendar-day--on",
  );
  expect(await screen.findByText("Tofu Bowl")).toBeInTheDocument();

  fireEvent.click(screen.getByRole("button", { name: "More servings of Tofu Bowl" }));
  await waitFor(() =>
    expect(requestsTo("/api/log/7").some((init) => init?.method === "PATCH")).toBe(true),
  );

  const form = screen.getByRole("form", { name: "Add your own food" });
  fireEvent.change(within(form).getByLabelText("Food"), { target: { value: "Protein shake" } });
  fireEvent.change(within(form).getByLabelText("Calories"), { target: { value: "200" } });
  fireEvent.change(within(form).getByLabelText("Protein (g)"), { target: { value: "40" } });
  fireEvent.submit(form);
  await waitFor(() => {
    const post = requestsTo("/api/log").find((init) => init?.method === "POST");
    expect(JSON.parse(String(post?.body))[0]).toMatchObject({
      name: "Protein shake",
      hall: null,
      protein_g: 40,
      meal: "snack",
    });
  });
});

test("labels sample menus as demo data", async () => {
  mockApi({
    "/api/halls": [{ ...hall, latest_menu_is_demo: true }, deNeve],
    "/api/halls/bruin-plate/combos": { ...combos, is_demo: true },
  });
  render(<App />);
  expect(await screen.findByRole("status")).toHaveTextContent(
    "Demo data. This Bruin Plate menu is a sample menu",
  );
  expect(screen.getByRole("option", { name: "Bruin Plate (demo menu)" })).toBeInTheDocument();
});

test("real menus have no demo banner", async () => {
  mockApi();
  render(<App />);
  await screen.findByRole("article", { name: "Combo 1" });
  expect(screen.queryByText(/Demo data/)).not.toBeInTheDocument();
});
