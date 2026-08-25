"use client";

import { Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { Lock, ArrowRight, Sparkles, Sun, Moon } from "lucide-react";
import { getItem, setItem } from "@/lib/storage";
import { adminLogin } from "@/lib/api";
import { setBackendToken } from "@/lib/adminSession";

function LoginForm() {
  const [theme, setTheme] = useState("light");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const router = useRouter();
  const searchParams = useSearchParams();

  useEffect(() => {
    (async () => {
      try {
        const value = await getItem("theme");
        if (value === "dark" || value === "light") setTheme(value);
      } catch (e) { /* no saved preference yet */ }
    })();
  }, []);

  function toggleTheme() {
    const next = theme === "light" ? "dark" : "light";
    setTheme(next);
    setItem("theme", next).catch(() => {});
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const res = await fetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
      });
      const data = await res.json();
      if (!res.ok || !data.ok) {
        setError(data.error || "Invalid email or password.");
        setSubmitting(false);
        return;
      }
      // Second, independent login — the page-gate cookie above only
      // controls whether this browser can load /admin at all. This one
      // gets the JWT the admin console needs to actually fetch real data
      // from the backend. Non-fatal if it fails: AdminConsole will show
      // its own re-auth prompt rather than blocking navigation here.
      try {
        const backendAuth = await adminLogin(email, password);
        setBackendToken(backendAuth.accessToken);
      } catch (backendErr) {
        console.error("Backend admin login failed", backendErr);
      }
      router.push(searchParams.get("redirect") || "/admin");
    } catch (err) {
      setError("Something went wrong. Try again.");
      setSubmitting(false);
    }
  }

  return (
    <div className={`ent-root ent-theme-${theme}`}>
      <div className="ent-shell">
        <header className="ent-header">
          <div className="ent-logo">
            <span className="ent-logo-mark"><Sparkles size={16} /></span>
            <div>
              <span className="ent-logo-text">Winfomi Instant</span>
              <span className="ent-logo-sub">ADMIN CONSOLE</span>
            </div>
          </div>
          <div />
          <div className="ent-header-actions">
            <button className="ent-theme-toggle" onClick={toggleTheme} aria-label="Toggle theme" type="button">
              {theme === "light" ? <Moon size={16} /> : <Sun size={16} />}
            </button>
          </div>
        </header>

        <div className="ent-flow-wrap">
          <div className="ent-flow-card">
            <div className="ent-flow-icon"><Lock size={19} /></div>
            <h2 className="ent-flow-title">Admin sign in</h2>
            <p className="ent-flow-sub">Restricted to team members with admin access.</p>
            <form onSubmit={handleSubmit}>
              <div className="ent-field">
                <input
                  className="ent-input" type="email" placeholder="you@conjure.dev" value={email}
                  onChange={(e) => setEmail(e.target.value)} autoFocus required autoComplete="username"
                />
              </div>
              <div className="ent-field">
                <input
                  className="ent-input" type="password" placeholder="Password" value={password}
                  onChange={(e) => setPassword(e.target.value)} required autoComplete="current-password"
                />
              </div>
              {error && <p className="ent-field-error">{error}</p>}
              <div className="ent-flow-actions">
                <span />
                <button type="submit" className="ent-btn ent-btn-primary" disabled={submitting}>
                  {submitting ? "Signing in…" : <>Sign in <ArrowRight size={15} /></>}
                </button>
              </div>
            </form>
          </div>
        </div>
      </div>
    </div>
  );
}

export default function LoginPage() {
  return (
    <Suspense fallback={null}>
      <LoginForm />
    </Suspense>
  );
}
