"use client";

import React, { useState, useEffect, useRef } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import {
  LayoutDashboard,
  Users,
  Sun,
  Moon,
  Sparkles,
  TrendingUp,
  CheckCircle2,
  Clock,
  Repeat,
  Crown,
  ChevronRight,
  ChevronDown,
  X,
  Search,
  Mail,
  Calendar,
  ThumbsDown,
  FileText,
  Loader2,
  LogOut,
  ArrowLeftCircle,
} from "lucide-react";
import { getItem, setItem } from "@/lib/storage";
import { ApiError, getAdminClientDetail, getAdminClients, getAdminStats } from "@/lib/api";
import { clearBackendToken, getBackendToken } from "@/lib/adminSession";

/* ================================================================== */
/*  Helpers                                                             */
/* ================================================================== */

const AVATAR_COLORS = ["#0d9488", "#4f46e5", "#d97706", "#dc2626", "#0891b2", "#7c3aed", "#be185d"];

function hashStr(str) {
  let h = 0;
  for (let i = 0; i < str.length; i++) h = (h * 31 + str.charCodeAt(i)) >>> 0;
  return h;
}
function avatarColor(key) { return AVATAR_COLORS[hashStr(key) % AVATAR_COLORS.length]; }
function initialsFromEmail(email) {
  const local = (email || "?").split("@")[0];
  const parts = local.split(/[._-]/).filter(Boolean);
  if (parts.length >= 2) return (parts[0][0] + parts[1][0]).toUpperCase();
  return local.slice(0, 2).toUpperCase();
}
function daysAgo(dateStr) { return (Date.now() - new Date(dateStr).getTime()) / 86400000; }
function relativeTime(dateStr) {
  const d = daysAgo(dateStr);
  if (d < 1) return "today";
  if (d < 2) return "yesterday";
  if (d < 30) return `${Math.floor(d)}d ago`;
  if (d < 60) return "1mo ago";
  return `${Math.floor(d / 30)}mo ago`;
}
// ClientDetail (the modal's data) doesn't carry a precomputed status the
// way RecentActivityItem does — derive it client-side from its attempts,
// same rule the backend uses (repository.compute_overall_status).
function overallStatusFromAttempts(attempts) {
  if (attempts.some((a) => a.approved === true)) return "approved";
  if (attempts.length >= 3 && attempts.every((a) => a.approved === false)) return "rejected";
  return "pending";
}

/* ================================================================== */
/*  Main component                                                      */
/* ================================================================== */

export default function AdminConsole() {
  const [theme, setTheme] = useState("light");
  const [page, setPage] = useState("dashboard"); // dashboard | clients
  const [stats, setStats] = useState(null);
  const [statsLoading, setStatsLoading] = useState(true);
  const [clients, setClients] = useState([]);
  const [clientsLoading, setClientsLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [selectedClient, setSelectedClient] = useState(null);
  const [clientDetailLoading, setClientDetailLoading] = useState(false);
  const [previewAttemptIdx, setPreviewAttemptIdx] = useState(null);
  const [previewModuleIdx, setPreviewModuleIdx] = useState(0);
  const [session, setSession] = useState(null);
  const [menuOpen, setMenuOpen] = useState(false);
  const router = useRouter();
  const menuRef = useRef(null);
  const tokenRef = useRef(null);

  // Two independent auth layers: the page-gate session (proxy.js/lib/auth.js
  // — controls whether this browser can even load /admin) is checked here
  // just to show who's signed in; the backend JWT (obtained at /login,
  // stashed in sessionStorage — see lib/adminSession.js) is what actually
  // authorizes the data fetches below. Missing/expired backend token sends
  // the user back through /login to get a fresh one.
  useEffect(() => {
    (async () => {
      try {
        const res = await fetch("/api/auth/me");
        const data = await res.json();
        if (data.authenticated) setSession(data);
      } catch (e) { /* not authenticated */ }
    })();

    const token = getBackendToken();
    if (!token) { router.push("/login?redirect=/admin"); return; }
    tokenRef.current = token;
  }, [router]);

  function handleAuthFailure(err) {
    if (err instanceof ApiError && err.status === 401) {
      clearBackendToken();
      router.push("/login?redirect=/admin");
      return true;
    }
    return false;
  }

  useEffect(() => {
    if (!menuOpen) return;
    function handleOutsideClick(e) {
      if (menuRef.current && !menuRef.current.contains(e.target)) setMenuOpen(false);
    }
    document.addEventListener("mousedown", handleOutsideClick);
    return () => document.removeEventListener("mousedown", handleOutsideClick);
  }, [menuOpen]);

  async function handleLogout() {
    setMenuOpen(false);
    try { await fetch("/api/auth/logout", { method: "POST" }); } catch (e) { /* ignore */ }
    clearBackendToken();
    router.push("/");
  }

  useEffect(() => {
    (async () => {
      try {
        const value = await getItem("theme");
        if (value === "dark" || value === "light") setTheme(value);
      } catch (e) { /* no saved preference yet */ }
    })();
  }, []);

  useEffect(() => {
    if (!tokenRef.current) return;
    (async () => {
      setStatsLoading(true);
      try {
        const data = await getAdminStats(tokenRef.current);
        setStats(data);
      } catch (e) {
        if (!handleAuthFailure(e)) console.error("Failed to load admin stats", e);
      }
      setStatsLoading(false);
    })();
  }, [session]); // eslint-disable-line react-hooks/exhaustive-deps -- fires once tokenRef is set, gated on session mount

  useEffect(() => {
    if (!tokenRef.current) return;
    const handle = setTimeout(async () => {
      setClientsLoading(true);
      try {
        const data = await getAdminClients(tokenRef.current, search);
        setClients(data);
      } catch (e) {
        if (!handleAuthFailure(e)) console.error("Failed to load clients", e);
      }
      setClientsLoading(false);
    }, 250);
    return () => clearTimeout(handle);
  }, [search, session]); // eslint-disable-line react-hooks/exhaustive-deps

  async function openClient(leadId) {
    setClientDetailLoading(true);
    setSelectedClient({ leadId, loading: true });
    setPreviewAttemptIdx(null);
    setPreviewModuleIdx(0);
    try {
      const detail = await getAdminClientDetail(tokenRef.current, leadId);
      setSelectedClient(detail);
    } catch (e) {
      setSelectedClient(null);
      if (!handleAuthFailure(e)) console.error("Failed to load client detail", e);
    }
    setClientDetailLoading(false);
  }

  function toggleTheme() {
    const next = theme === "light" ? "dark" : "light";
    setTheme(next);
    setItem("theme", next).catch(() => {});
  }

  const chartDays = stats?.chartDays || [];
  const maxChartCount = Math.max(1, ...chartDays.map((d) => d.count));
  const recentActivity = stats?.recentActivity || [];

  return (
    <div className={`adm-root adm-theme-${theme}`}>
      <header className="adm-header">
        <div className="adm-header-inner">
          <div className="adm-logo">
            <span className="adm-logo-mark"><Sparkles size={15} /></span>
            <div>
              <span className="adm-logo-text">Winfomi Instant</span>
              <span className="adm-logo-sub">ADMIN CONSOLE</span>
            </div>
          </div>
          <nav className="adm-nav-center">
            <button className={`adm-nav-link${page === "dashboard" ? " active" : ""}`} onClick={() => setPage("dashboard")}>
              <LayoutDashboard size={15} /> Dashboard
            </button>
            <button className={`adm-nav-link${page === "clients" ? " active" : ""}`} onClick={() => setPage("clients")}>
              <Users size={15} /> Clients
            </button>
          </nav>
          <div className="adm-header-actions">
            <div className="adm-admin-chip" ref={menuRef}>
              <button className="adm-admin-chip-btn" onClick={() => setMenuOpen((v) => !v)}>
                <span className="adm-admin-avatar">A</span>
                <span className="adm-admin-label">{session?.email ? session.email.split("@")[0] : "Admin"}</span>
                <ChevronDown size={13} />
              </button>
              {menuOpen && (
                <div className="adm-admin-menu">
                  <Link href="/" className="adm-admin-menu-item" onClick={() => setMenuOpen(false)}>
                    <ArrowLeftCircle size={14} /> Back to client site
                  </Link>
                  <button className="adm-admin-menu-item" onClick={handleLogout}>
                    <LogOut size={14} /> Logout
                  </button>
                </div>
              )}
            </div>
            <button className="adm-theme-toggle" onClick={toggleTheme} aria-label="Toggle theme">
              {theme === "light" ? <Moon size={15} /> : <Sun size={15} />}
            </button>
          </div>
        </div>
      </header>

      <div className="adm-shell">
        <main className="adm-main">
          {statsLoading ? (
            <div className="adm-empty"><Loader2 size={22} className="adm-spin" /></div>
          ) : (
            <>
              {stats && stats.total === 0 && (
                <div className="adm-data-banner sample">
                  <Clock size={13} />
                  No client activity yet — try the demo builder to see it show up here.
                </div>
              )}

              {page === "dashboard" && stats && (
                <>
                  <div className="adm-page-header">
                    <h1 className="adm-page-title">Dashboard</h1>
                    <p className="adm-page-sub">How prospects are engaging with the instant demo tool.</p>
                  </div>

                  <div className="adm-stat-grid">
                    <div className="adm-stat-card">
                      <div className="adm-stat-top">
                        <div className="adm-stat-icon" style={{ background: "var(--primary-soft)", color: "var(--primary-dark)" }}><Clock size={16} /></div>
                      </div>
                      <p className="adm-stat-value">{stats.tried7}</p>
                      <p className="adm-stat-label">Tried the demo — last 7 days</p>
                    </div>
                    <div className="adm-stat-card">
                      <div className="adm-stat-top">
                        <div className="adm-stat-icon" style={{ background: "var(--indigo-soft)", color: "var(--indigo)" }}><Clock size={16} /></div>
                      </div>
                      <p className="adm-stat-value">{stats.tried30}</p>
                      <p className="adm-stat-label">Tried the demo — last 30 days</p>
                    </div>
                    <div className="adm-stat-card">
                      <div className="adm-stat-top">
                        <div className="adm-stat-icon" style={{ background: "var(--warning-soft)", color: "var(--warning)" }}><Clock size={16} /></div>
                      </div>
                      <p className="adm-stat-value">{stats.tried90}</p>
                      <p className="adm-stat-label">Tried the demo — last 90 days</p>
                    </div>
                  </div>

                  <div className="adm-stat-grid">
                    <div className="adm-stat-card">
                      <div className="adm-stat-top">
                        <div className="adm-stat-icon" style={{ background: "var(--success-soft)", color: "var(--success)" }}><CheckCircle2 size={16} /></div>
                      </div>
                      <p className="adm-stat-value">{stats.approved} <span style={{ fontSize: 14, color: "var(--text-faint)", fontWeight: 600 }}>({stats.approvedPct}%)</span></p>
                      <p className="adm-stat-label">Approved / satisfied with their demo</p>
                    </div>
                    <div className="adm-stat-card">
                      <div className="adm-stat-top">
                        <div className="adm-stat-icon" style={{ background: "var(--indigo-soft)", color: "var(--indigo)" }}><Repeat size={16} /></div>
                      </div>
                      <p className="adm-stat-value">{stats.avgTrials}</p>
                      <p className="adm-stat-label">Average trials used per client</p>
                    </div>
                    <div className="adm-stat-card">
                      <div className="adm-stat-top">
                        <div className="adm-stat-icon" style={{ background: "var(--warning-soft)", color: "var(--warning)" }}><Crown size={16} /></div>
                      </div>
                      <p className="adm-stat-value">{stats.premium} <span style={{ fontSize: 14, color: "var(--text-faint)", fontWeight: 600 }}>({stats.premiumPct}%)</span></p>
                      <p className="adm-stat-label">Subscribed to the premium version</p>
                    </div>
                  </div>

                  <div className="adm-row-2">
                    <div className="adm-card">
                      <div className="adm-card-header">
                        <h3 className="adm-card-title"><TrendingUp size={15} /> Demo activity — last 14 days</h3>
                        <p className="adm-card-sub">New client submissions per day</p>
                      </div>
                      <div className="adm-chart-rows">
                        {chartDays.map((d, i) => (
                          <div className="adm-chart-row-item" key={i}>
                            <span className="adm-chart-day-label">{d.label}</span>
                            <div className="adm-chart-track">
                              <div className="adm-chart-fill" style={{ width: `${Math.max(2, (d.count / maxChartCount) * 100)}%` }} />
                            </div>
                            <span className="adm-chart-count">{d.count}</span>
                          </div>
                        ))}
                      </div>
                    </div>

                    <div className="adm-card">
                      <div className="adm-card-header">
                        <h3 className="adm-card-title"><Clock size={15} /> Recent activity</h3>
                        <p className="adm-card-sub">Latest client touchpoints</p>
                      </div>
                      <div className="adm-activity-list">
                        {recentActivity.map((l) => (
                          <div className="adm-activity-row" key={l.leadId}>
                            <span className="adm-activity-avatar" style={{ background: avatarColor(l.email) }}>{initialsFromEmail(l.email)}</span>
                            <div className="adm-activity-main">
                              <p className="adm-activity-email">{l.email}</p>
                              <p className="adm-activity-meta">{relativeTime(l.updatedAt)} · {l.attempts.length} trial{l.attempts.length === 1 ? "" : "s"}</p>
                            </div>
                            <span className={`adm-activity-badge ${l.status}`}>{l.status === "approved" ? "Approved" : l.status === "rejected" ? "Rejected" : "Pending"}</span>
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>
                </>
              )}

              {page === "clients" && (
                <>
                  <div className="adm-page-header">
                    <h1 className="adm-page-title">Clients</h1>
                    <p className="adm-page-sub">Everyone who approved a generated demo, with the solution they signed off on.</p>
                  </div>

                  <div className="adm-toolbar">
                    <div className="adm-search">
                      <Search size={14} />
                      <input placeholder="Search by email…" value={search} onChange={(e) => setSearch(e.target.value)} />
                    </div>
                    <span className="adm-count-pill">{clients.length} approved client{clients.length === 1 ? "" : "s"}</span>
                  </div>

                  {clientsLoading ? (
                    <div className="adm-empty"><Loader2 size={20} className="adm-spin" /></div>
                  ) : clients.length === 0 ? (
                    <div className="adm-empty">No approved clients match this search yet.</div>
                  ) : (
                    <div className="adm-client-grid">
                      {clients.map((l) => (
                        <div className="adm-client-card" key={l.leadId} onClick={() => openClient(l.leadId)}>
                          <span className="adm-client-avatar" style={{ background: avatarColor(l.email) }}>{initialsFromEmail(l.email)}</span>
                          <div className="adm-client-main">
                            <p className="adm-client-name">
                              {l.email}
                              {l.isPremium && <span className="adm-client-premium"><Crown size={10} /> Premium</span>}
                            </p>
                            <p className="adm-client-sub">Approved: {l.approvedAgentName || "—"}</p>
                          </div>
                          <ChevronRight size={17} className="adm-client-chevron" />
                        </div>
                      ))}
                    </div>
                  )}
                </>
              )}
            </>
          )}
        </main>
      </div>

      {selectedClient && (
        <div className="adm-modal-overlay" onClick={() => setSelectedClient(null)}>
          <div className="adm-modal" onClick={(e) => e.stopPropagation()}>
            {clientDetailLoading || !selectedClient.attempts ? (
              <div className="adm-modal-body">
                <div className="adm-empty"><Loader2 size={20} className="adm-spin" /></div>
              </div>
            ) : (
              <>
                <div className="adm-modal-head">
                  <span className="adm-modal-avatar" style={{ background: avatarColor(selectedClient.email) }}>{initialsFromEmail(selectedClient.email)}</span>
                  <div>
                    <p className="adm-modal-title">{selectedClient.email}</p>
                    {(() => {
                      const st = overallStatusFromAttempts(selectedClient.attempts);
                      return (
                        <span className={`adm-activity-badge ${st}`}>
                          {st === "approved" ? "Approved" : st === "rejected" ? "Rejected" : "Pending"}
                        </span>
                      );
                    })()}
                    {selectedClient.isPremium && <span className="adm-client-premium" style={{ marginLeft: 8 }}><Crown size={10} /> Premium</span>}
                  </div>
                  <button className="adm-modal-close" onClick={() => setSelectedClient(null)}><X size={15} /></button>
                </div>
                <div className="adm-modal-body">
                  <div className="adm-modal-meta-row"><Mail size={13} /> {selectedClient.email}</div>
                  <div className="adm-modal-meta-row"><Calendar size={13} /> First seen {relativeTime(selectedClient.createdAt)} · last active {relativeTime(selectedClient.updatedAt)}</div>
                  <div className="adm-modal-meta-row"><Repeat size={13} /> {selectedClient.attempts.length} trial{selectedClient.attempts.length === 1 ? "" : "s"} used</div>

                  <div className="adm-attempt-list">
                    {selectedClient.attempts.map((a, i) => {
                      const hasPreview = a.approved === true && a.modules && a.modules.length > 0;
                      const previewOpen = previewAttemptIdx === i;
                      return (
                        <div className="adm-attempt-card" key={i}>
                          <div className="adm-attempt-head">
                            <span className="adm-attempt-agent">{a.agentName || "Generated Agent"}</span>
                            {a.approved === true && <span className="adm-activity-badge approved"><CheckCircle2 size={10} style={{ marginRight: 3 }} />Approved</span>}
                            {a.approved === false && <span className="adm-activity-badge rejected"><ThumbsDown size={10} style={{ marginRight: 3 }} />Not approved</span>}
                            {a.approved === null && <span className="adm-activity-badge pending">Pending</span>}
                          </div>
                          <p className="adm-attempt-req">"{a.requirement}"</p>
                          {a.attachedFileName && (
                            <div className="adm-attempt-file"><FileText size={12} /> {a.attachedFileName}</div>
                          )}
                          {hasPreview && (
                            <button
                              className="ent-btn ent-btn-outline ent-btn-sm"
                              style={{ marginTop: 8 }}
                              onClick={() => {
                                setPreviewModuleIdx(0);
                                setPreviewAttemptIdx(previewOpen ? null : i);
                              }}
                            >
                              {previewOpen ? <ChevronDown size={13} /> : <ChevronRight size={13} />} {previewOpen ? "Hide live preview" : "View live preview"}
                            </button>
                          )}
                          {hasPreview && previewOpen && (
                            <div style={{ marginTop: 10 }}>
                              <div className="ent-item-pills">
                                {a.modules.map((m, mi) => (
                                  <button
                                    key={m.id}
                                    className={`ent-item-pill${previewModuleIdx === mi ? " active" : ""}`}
                                    onClick={() => setPreviewModuleIdx(mi)}
                                  >
                                    {m.title.length > 20 ? m.title.slice(0, 20) + "…" : m.title}
                                  </button>
                                ))}
                              </div>
                              {a.modules[previewModuleIdx]?.previewHtml ? (
                                <div className="ent-preview-scroll" style={{ marginTop: 8 }}>
                                  <iframe
                                    srcDoc={a.modules[previewModuleIdx].previewHtml}
                                    sandbox="allow-scripts allow-forms"
                                    style={{ width: "100%", minWidth: 720, height: 380, border: "none", borderRadius: 8, background: "#fff" }}
                                    title={`${a.modules[previewModuleIdx].title} preview`}
                                  />
                                </div>
                              ) : (
                                <div className="ent-empty-note" style={{ minHeight: 120, display: "flex", alignItems: "center", justifyContent: "center" }}>
                                  Preview not available for this module.
                                </div>
                              )}
                            </div>
                          )}
                        </div>
                      );
                    })}
                  </div>
                </div>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
