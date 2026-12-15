import { useEffect, useState } from "react";
import { api } from "./api";
import { PreferencesPanel } from "./components/PreferencesPanel";
import { loadPreferences, type Preferences, savePreferences } from "./preferences";
import type { HallSummary } from "./types";
import { CombosView } from "./views/CombosView";
import { PlanView } from "./views/PlanView";

type View = "combos" | "plan";

const VIEWS: { id: View; label: string }[] = [
  { id: "combos", label: "Top combos" },
  { id: "plan", label: "Daily plan" },
];

// The view lives in the URL hash (#plan) so it survives reloads and can be linked.
const viewFromHash = (): View => (window.location.hash === "#plan" ? "plan" : "combos");

export default function App() {
  const [view, setView] = useState<View>(viewFromHash);
  const [halls, setHalls] = useState<HallSummary[]>([]);
  const [prefs, setPrefs] = useState<Preferences>(() => loadPreferences());

  useEffect(() => {
    api.halls().then(setHalls).catch(() => setHalls([]));
    const onHashChange = () => setView(viewFromHash());
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, []);

  const selectView = (next: View) => {
    window.location.hash = next === "plan" ? "plan" : "";
    setView(next);
  };

  const updatePrefs = (next: Preferences) => {
    savePreferences(next);
    setPrefs(next);
  };

  return (
    <div className="page">
      <header className="site-header">
        <h1>
          Bruin<span>Bites</span>
        </h1>
        <p>The highest-protein plates at UCLA dining halls, with full macros.</p>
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
        <PreferencesPanel prefs={prefs} onChange={updatePrefs} />
        {view === "combos" ? (
          <CombosView halls={halls} prefs={prefs} />
        ) : (
          <PlanView halls={halls} prefs={prefs} />
        )}
      </main>

      <footer className="site-footer">
        Menu and nutrition data from{" "}
        <a href="https://dining.ucla.edu/" target="_blank" rel="noreferrer">
          UCLA Dining
        </a>
        . Not affiliated with UCLA.
      </footer>
    </div>
  );
}
