import { type FormEvent, useState } from "react";
import { schoolForEmail } from "../account";
import { api } from "../api";
import type { School, SignedIn, Student } from "../types";

interface Props {
  schools: School[];
  school: School | undefined;
  student: Student | null;
  onSchoolChange: (slug: string) => void;
  onSignedIn: (signedIn: SignedIn) => void;
  onSignOut: () => void;
}

type Step = "closed" | "email" | "code";

/** Pick a school, and optionally verify a school email to sign in. */
export function AccountBar({
  schools,
  school,
  student,
  onSchoolChange,
  onSignedIn,
  onSignOut,
}: Props) {
  const [step, setStep] = useState<Step>("closed");
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();

  if (student) {
    return (
      <div className="account">
        <span className="account__verified">
          <span aria-hidden="true">✓</span> Verified {student.school.short_name} student ·{" "}
          {student.email}
        </span>
        <button type="button" className="link-button" onClick={onSignOut}>
          Sign out
        </button>
      </div>
    );
  }

  const run = async (action: () => Promise<void>) => {
    setBusy(true);
    setError(undefined);
    try {
      await action();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const sendCode = (event?: FormEvent) => {
    event?.preventDefault();
    // An address from another supported school switches to that school.
    const target = schoolForEmail(email, schools) ?? school;
    if (!target) return;
    return run(async () => {
      await api.startSignIn(email, target.slug);
      if (target.slug !== school?.slug) onSchoolChange(target.slug);
      setCode("");
      setStep("code");
    });
  };

  const verify = (event: FormEvent) => {
    event.preventDefault();
    return run(async () => {
      onSignedIn(await api.verify(email, code));
      setStep("closed");
    });
  };

  const domain = school?.email_domains[0] ?? "school.edu";

  return (
    <div className="account">
      <label className="field field--inline">
        <span>School</span>
        <select value={school?.slug ?? ""} onChange={(e) => onSchoolChange(e.target.value)}>
          {schools.map((s) => (
            <option key={s.slug} value={s.slug}>
              {s.name}
            </option>
          ))}
        </select>
      </label>

      {step === "closed" && (
        <button type="button" className="button-secondary" onClick={() => setStep("email")}>
          Verify student email
        </button>
      )}

      {step === "email" && (
        <form className="account__form" onSubmit={sendCode} aria-label="Verify student email">
          <input
            type="email"
            required
            autoComplete="email"
            aria-label="School email"
            placeholder={`you@${domain}`}
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
          <button type="submit" className="primary-button" disabled={busy}>
            {busy ? "Sending…" : "Email me a code"}
          </button>
          <button type="button" className="link-button" onClick={() => setStep("closed")}>
            Cancel
          </button>
        </form>
      )}

      {step === "code" && (
        <form className="account__form" onSubmit={verify} aria-label="Enter code">
          <span className="account__hint">We sent a 6-digit code to {email}.</span>
          <input
            inputMode="numeric"
            autoComplete="one-time-code"
            pattern="\d{6}"
            maxLength={6}
            required
            aria-label="6-digit code"
            placeholder="123456"
            value={code}
            onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))}
          />
          <button type="submit" className="primary-button" disabled={busy || code.length !== 6}>
            {busy ? "Checking…" : "Verify"}
          </button>
          <button type="button" className="link-button" onClick={() => sendCode()}>
            Resend
          </button>
          <button type="button" className="link-button" onClick={() => setStep("email")}>
            Change email
          </button>
        </form>
      )}

      {error && (
        <p className="account__error" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}
