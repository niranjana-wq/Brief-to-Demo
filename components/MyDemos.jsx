"use client";

import React, { useState, useEffect } from "react";
import Link from "next/link";
import { Sun, Moon, Sparkles, ArrowLeft, ArrowRight, Loader2, Inbox } from "lucide-react";
import { getItem, setItem } from "@/lib/storage";
import { getApprovedDemos } from "@/lib/api";

/* Email-only lookup (no password) — matches the client flow, which never
   asked the client to set one. Anyone who knows the email can see that
   email's approved demos; acceptable for a sales-demo tool, not a pattern
   to reuse for anything sensitive. See routers/leads.py:get_approved_demos.
*/
export default function MyDemos() {
  const [theme, setTheme] = useState("light");
  const [email, setEmail] = useState("");
  const [loading, setLoading] = useState(false);
  const [searched, setSearched] = useState(false);
  const [demos, setDemos] = useState([]);
  const [error, setError] = useState("");

  const [activeDemoIdx, setActiveDemoIdx] = useState(null);
  const [activeModuleIdx, setActiveModuleIdx] = useState(0);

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

  async function search() {
    const trimmed = email.trim();
    if (!trimmed || loading) return;
    setLoading(true);
    setError("");
    setActiveDemoIdx(null);
    try {
      const result = await getApprovedDemos(trimmed);
      setDemos(result);
      setSearched(true);
    } catch (e) {
      setError("Couldn't look that up right now. Try again in a moment.");
    }
    setLoading(false);
  }

  const activeDemo = activeDemoIdx !== null ? demos[activeDemoIdx] : null;
  const activeModule = activeDemo ? activeDemo.modules[activeModuleIdx] : null;

  return (
    <div className={`ent-root ent-theme-${theme}`}>
      <div className="ent-shell">
        <header className="ent-header">
          <div style={{ display: "flex", alignItems: "center" }}>
            <Link href="/" className="ent-back-arrow" aria-label="Back to home">
              <ArrowLeft size={16} />
            </Link>
            <Link href="/" className="ent-logo">
              <span className="ent-logo-mark"><Sparkles size={16} /></span>
              <div>
                <span className="ent-logo-text">Winfomi Instant</span>
                <span className="ent-logo-sub">AI CLIENT PROTOTYPE GENERATOR</span>
              </div>
            </Link>
          </div>
          <div className="ent-header-actions">
            <button className="ent-theme-toggle" onClick={toggleTheme} aria-label="Toggle theme">
              {theme === "light" ? <Moon size={16} /> : <Sun size={16} />}
            </button>
          </div>
        </header>

        <div className="ent-flow-wrap">
          {!activeDemo ? (
            <div className="ent-flow-card" style={{ maxWidth: 560 }}>
              <h2 className="ent-result-title" style={{ marginBottom: 6 }}>My demos</h2>
              <p className="ent-result-sub" style={{ marginBottom: 16 }}>
                Enter the email you used when building your demo to see anything you've approved.
              </p>
              <div style={{ display: "flex", gap: 8 }}>
                <input
                  className="ent-input"
                  style={{ flex: 1 }}
                  type="email"
                  placeholder="you@company.com"
                  value={email}
                  disabled={loading}
                  onChange={(e) => setEmail(e.target.value)}
                  onKeyDown={(e) => { if (e.key === "Enter") search(); }}
                />
                <button className="ent-btn ent-btn-primary" onClick={search} disabled={loading || !email.trim()}>
                  {loading ? <Loader2 size={15} className="ent-spin" /> : <>View <ArrowRight size={14} /></>}
                </button>
              </div>
              {error && <p className="ent-field-error" style={{ marginTop: 10 }}>{error}</p>}

              {searched && !error && (
                demos.length === 0 ? (
                  <div className="ent-empty-note" style={{ marginTop: 20, display: "flex", flexDirection: "column", alignItems: "center", gap: 8, padding: 24 }}>
                    <Inbox size={22} />
                    No approved demos found for that email yet.
                  </div>
                ) : (
                  <div className="adm-attempt-list" style={{ marginTop: 20 }}>
                    {demos.map((d, i) => (
                      <div
                        className="adm-attempt-card"
                        key={d.attemptId}
                        role="button"
                        tabIndex={0}
                        onClick={() => { setActiveDemoIdx(i); setActiveModuleIdx(0); }}
                        style={{ cursor: "pointer" }}
                      >
                        <div className="adm-attempt-head">
                          <span className="adm-attempt-agent">{d.agentName}</span>
                          <span className="adm-activity-badge approved">Approved</span>
                        </div>
                        <p className="adm-attempt-req">{d.agentTagline}</p>
                      </div>
                    ))}
                  </div>
                )
              )}
            </div>
          ) : (
            <div className="ent-flow-card" style={{ maxWidth: 900, width: "100%" }}>
              <button className="ent-btn ent-btn-outline ent-btn-sm" style={{ marginBottom: 14 }} onClick={() => setActiveDemoIdx(null)}>
                ← Back to my demos
              </button>
              <h2 className="ent-result-title" style={{ marginBottom: 2 }}>{activeDemo.agentName}</h2>
              <p className="ent-result-sub" style={{ marginBottom: 16 }}>{activeDemo.agentTagline}</p>

              <div className="ent-item-pills">
                {activeDemo.modules.map((m, mi) => (
                  <button
                    key={m.id}
                    className={`ent-item-pill${activeModuleIdx === mi ? " active" : ""}`}
                    onClick={() => setActiveModuleIdx(mi)}
                  >
                    {m.title.length > 20 ? m.title.slice(0, 20) + "…" : m.title}
                  </button>
                ))}
              </div>

              {activeModule?.previewHtml ? (
                <div className="ent-preview-scroll" style={{ marginTop: 10 }}>
                  <iframe
                    srcDoc={activeModule.previewHtml}
                    sandbox="allow-scripts allow-forms"
                    style={{ width: "100%", minWidth: 720, height: 480, border: "none", borderRadius: 8, background: "#fff" }}
                    title={`${activeModule.title} preview`}
                  />
                </div>
              ) : (
                <div className="ent-empty-note" style={{ minHeight: 420, display: "flex", alignItems: "center", justifyContent: "center" }}>
                  Preview not available for this module.
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
