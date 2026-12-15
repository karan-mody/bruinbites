import { useState } from "react";

interface Props {
  label: string;
  onLog: () => Promise<unknown>;
}

/** "Log this meal" with saving / logged / error feedback. */
export function LogButton({ label, onLog }: Props) {
  const [state, setState] = useState<"idle" | "saving" | "done" | "error">("idle");

  const log = async () => {
    setState("saving");
    try {
      await onLog();
      setState("done");
    } catch {
      setState("error");
    }
  };

  return (
    <button
      type="button"
      className="button-secondary log-button"
      disabled={state === "saving" || state === "done"}
      onClick={log}
    >
      {state === "saving"
        ? "Logging…"
        : state === "done"
          ? "Logged ✓"
          : state === "error"
            ? "Couldn't log. Try again"
            : label}
    </button>
  );
}
