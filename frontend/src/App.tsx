import { type CSSProperties, useEffect, useState } from "react";
import { loadSchool, loadToken, saveSchool, saveToken } from "./account";
import { api } from "./api";
import { AccountBar } from "./components/AccountBar";
import { PreferencesPanel } from "./components/PreferencesPanel";
import { loadPreferences, type Preferences, savePreferences } from "./preferences";
import type { HallSummary, School, SignedIn, Student } from "./types";
import { CombosView } from "./views/CombosView";
import { loadTargets } from "./targets";
import { goalsFromTargets } from "./tracker";
import { PlanView } from "./views/PlanView";
import { TrackerView } from "./views/TrackerView";

type View = "combos" | "plan" | "tracker";

const VIEWS: { id: View; label: string }[] = [
  { id: "combos", label: "Top combos" },
  { id: "plan", label: "Daily plan" },
  { id: "tracker", label: "Tracker" },
];

// The view lives in the URL hash (#plan, #tracker) so it survives reloads and can be linked.
const viewFromHash = (): View => {
  const hash = window.location.hash.slice(1);
  return VIEWS.some((v) => v.id === hash) ? (hash as View) : "combos";
};

export default function App() {
  const [view, setView] = useState<View>(viewFromHash);
  const [schools, setSchools] = useState<School[]>([]);
  const [schoolSlug, setSchoolSlug] = useState(loadSchool);
  const [student, setStudent] = useState<Student | null>(null);
  const [halls, setHalls] = useState<HallSummary[]>([]);
  const [prefs, setPrefs] = useState<Preferences>(() => loadPreferences());

  // A verified student always sees their own school.
  const activeSlug = student?.school.slug ?? schoolSlug;
  const school = schools.find((s) => s.slug === activeSlug) ?? student?.school;

  // New accounts start with the goals already entered on the Daily plan tab.
  const welcome = (who: Student) => {
    setStudent(who);
    if (who.goals.protein_g === null) {
      api.setGoals(goalsFromTargets(loadTargets())).catch(() => undefined);
    }
  };

  useEffect(() => {
    api.schools().then(setSchools).catch(() => setSchools([]));
    if (loadToken()) {
      api
        .me()
        .then(welcome)
        .catch(() => saveToken(null));
    }
    const onHashChange = () => setView(viewFromHash());
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, []);

  useEffect(() => {
    let cancelled = false;
    setHalls([]);
    api
      .halls(activeSlug)
      .then((list) => !cancelled && setHalls(list))
      .catch(() => !cancelled && setHalls([]));
    return () => {
      cancelled = true;
    };
  }, [activeSlug]);

  const changeSchool = (slug: string) => {
    saveSchool(slug);
    setSchoolSlug(slug);
  };

  const signedIn = ({ token, student: who }: SignedIn) => {
    saveToken(token);
    changeSchool(who.school.slug);
    welcome(who);
  };

  const signOut = () => {
    api.logout().catch(() => undefined);
    saveToken(null);
    setStudent(null);
  };

  const selectView = (next: View) => {
    window.location.hash = next === "combos" ? "" : next;
    setView(next);
  };

  const updatePrefs = (next: Preferences) => {
    savePreferences(next);
    setPrefs(next);
  };

  return (
    <div className="page" style={{ "--blue": school?.color } as CSSProperties}>
      <header className="site-header">
        <h1>
          Bruin<span>Bites</span>
        </h1>
        <p>
          The highest-protein plates at {school?.short_name ?? "your"} dining halls, with full
          macros.
        </p>
        <AccountBar
          schools={schools}
          school={school}
          student={student}
          onSchoolChange={changeSchool}
          onSignedIn={signedIn}
          onSignOut={signOut}
        />
        <nav className="view-tabs" aria-label="Views">
          {VIEWS.map(({ id, label }) => (
            <button
              key={id}
              type="button"
              aria-current={view === id ? "page" : undefined}
              className={view === id ? "view-tab is-active" : "view-tab"}
              onClick={() => selectView(id)}
            >
              {label}
            </button>
          ))}
        </nav>
      </header>

      <main>
        {view !== "tracker" && <PreferencesPanel prefs={prefs} onChange={updatePrefs} />}
        {view === "combos" && <CombosView halls={halls} prefs={prefs} canLog={!!student} />}
        {view === "plan" && (
          <PlanView halls={halls} prefs={prefs} school={activeSlug} signedIn={!!student} />
        )}
        {view === "tracker" && <TrackerView signedIn={!!student} />}
      </main>

      <footer className="site-footer">
        Menu and nutrition data from each school's dining services. Not affiliated with any
        school.
      </footer>
    </div>
  );
}
