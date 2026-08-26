"use client";

import React, { useState, useRef, useEffect } from "react";
import Link from "next/link";
import {
  ArrowRight,
  ArrowLeft,
  Sun,
  Moon,
  Sparkles,
  Clock,
  MessageSquare,
  Bot,
  Eye,
  CheckCircle2,
  RotateCcw,
  Play,
  Mail,
  ThumbsUp,
  ClipboardList,
  Compass,
  ShieldCheck,
  Cpu,
  Zap,
  Layers,
  Plus,
  FileText,
  X,
  Workflow,
  Gauge,
  Info,
  Loader2,
} from "lucide-react";
import { getItem, setItem } from "@/lib/storage";
import {
  ApiError,
  approveAttempt,
  createAttempt,
  createLead,
  editModuleScreen,
  rejectAttempt,
  replaceModuleRequirements,
} from "@/lib/api";

/* ================================================================== */
/*  Small reusable score gauge (SVG ring)                               */
/* ================================================================== */

function ScoreGauge({ value }) {
  const r = 38;
  const c = 2 * Math.PI * r;
  const pct = Math.max(0, Math.min(1, value / 10));
  const offset = c * (1 - pct);
  return (
    <svg width="96" height="96" viewBox="0 0 96 96" style={{ flexShrink: 0 }}>
      <circle cx="48" cy="48" r={r} stroke="var(--border)" strokeWidth="8" fill="none" />
      <circle
        cx="48" cy="48" r={r} stroke="var(--primary)" strokeWidth="8" fill="none"
        strokeDasharray={c} strokeDashoffset={offset} strokeLinecap="round"
        transform="rotate(-90 48 48)" style={{ transition: "stroke-dashoffset .6s ease" }}
      />
      <text x="48" y="46" textAnchor="middle" fontSize="21" fontWeight="800" fill="var(--text)" fontFamily="var(--font-inter), sans-serif">
        {value.toFixed(1)}
      </text>
      <text x="48" y="62" textAnchor="middle" fontSize="9" fill="var(--text-muted)" fontFamily="var(--font-inter), sans-serif">/ 10</text>
    </svg>
  );
}

/* ================================================================== */
/*  Client-side constants                                              */
/* ================================================================== */

const EXAMPLES = [
  "Auto-route support tickets by urgency and topic",
  "Qualify inbound sales leads before they hit a rep",
  "Flag risky expense reports for manager review",
  "Sort incoming invoices by vendor and approval tier",
];

const wait = (ms) => new Promise((r) => setTimeout(r, ms));

const AGENTS = [
  { id: "requirement", name: "Requirement Agent", icon: ClipboardList, color: "#0d9488", description: "Understanding your requirement…", lines: ["Parsing your description", "Identifying the core workflow"] },
  { id: "planner", name: "Planner Agent", icon: Compass, color: "#0f766e", description: "Designing optimal workflow…", lines: ["Mapping decision categories", "Sketching the routing logic"] },
  { id: "critic", name: "Critic Agent", icon: ShieldCheck, color: "#16a34a", description: "Validating workflow quality…", lines: ["Checking coverage and completeness", "Scoring confidence thresholds"] },
  { id: "executor", name: "Executor Agent", icon: Cpu, color: "#059669", description: "Building and executing your solution…", lines: ["Wiring reasoning to routing rules", "Finalizing the preview"] },
];

/* ================================================================== */
/*  Main component                                                      */
/* ================================================================== */

export default function ClientDemoFlow() {
  const [theme, setTheme] = useState("light");
  const [view, setView] = useState("home"); // home | email | requirement | building | demo | approved | exhausted
  const [email, setEmail] = useState("");
  const [emailErr, setEmailErr] = useState("");
  const [reqText, setReqText] = useState("");
  const [attemptId, setAttemptId] = useState(null);
  const [trialsUsed, setTrialsUsed] = useState(0);
  const [buildError, setBuildError] = useState("");
  const [spec, setSpec] = useState(null);
  const [genTime, setGenTime] = useState(null);
  const [evaluation, setEvaluation] = useState(null);
  const [createdAt, setCreatedAt] = useState(null);
  const [stageIdx, setStageIdx] = useState(0);
  const [buildLines, setBuildLines] = useState([]);

  const [itemStatus, setItemStatus] = useState({});
  const [running, setRunning] = useState(false);

  const [activeModuleIdx, setActiveModuleIdx] = useState(0);
  const [reviewedModules, setReviewedModules] = useState(new Set());
  const [modulesConfirmed, setModulesConfirmed] = useState(false);
  const [newReq, setNewReq] = useState("");
  const [confirming, setConfirming] = useState(false);
  const [attachedFile, setAttachedFile] = useState(null); // {name, size, textContent, file}

  const [screenEditInstruction, setScreenEditInstruction] = useState("");
  const [editingScreen, setEditingScreen] = useState(false);
  const [screenEditError, setScreenEditError] = useState("");

  const statusRef = useRef({});
  const stopRef = useRef(false);
  const buildLogRef = useRef(null);
  const fileInputRef = useRef(null);

  useEffect(() => {
    (async () => {
      try {
        const value = await getItem("theme");
        if (value === "dark" || value === "light") setTheme(value);
      } catch (e) { /* no saved preference yet */ }
    })();
  }, []);

  useEffect(() => {
    if (buildLogRef.current) buildLogRef.current.scrollTop = buildLogRef.current.scrollHeight;
  }, [buildLines]);

  function toggleTheme() {
    const next = theme === "light" ? "dark" : "light";
    setTheme(next);
    setItem("theme", next).catch(() => {});
  }

  function scrollTo(id) {
    document.getElementById(id)?.scrollIntoView({ behavior: "smooth" });
  }

  function goHome() {
    stopRef.current = true; setRunning(false);
    setView("home");
  }

  function startFlow() { setView("email"); }

  async function submitEmail(e) {
    e?.preventDefault();
    const ok = /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim());
    if (!ok) { setEmailErr("Enter a valid email so we can follow up."); return; }
    setEmailErr("");
    const cleanEmail = email.trim();
    try {
      const lead = await createLead(cleanEmail);
      if (!lead.canAttempt) { setView("exhausted"); return; }
    } catch (e) {
      // Best-effort registration — createAttempt will create the lead
      // server-side anyway, so a transient failure here shouldn't block
      // someone from trying the demo.
      console.error("createLead failed", e);
    }
    setView("requirement");
  }

  async function submitRequirement(text) {
    const clean = text.trim();
    if (!clean && !attachedFile) return;
    setReqText(clean);
    setBuildError("");
    setView("building");
    setStageIdx(0);
    setBuildLines([]);

    const fileToUpload = attachedFile?.file || null;
    setAttachedFile(null);

    const stageDelay = 900;
    AGENTS.forEach((stage, i) => {
      setTimeout(() => {
        setStageIdx(i);
        stage.lines.forEach((line, j) =>
          setTimeout(() => setBuildLines((prev) => [...prev, line]), j * 260)
        );
      }, i * stageDelay);
    });

    const start = Date.now();
    let response = null;
    let errorMessage = "";
    try {
      response = await createAttempt({ email, requirementText: clean, file: fileToUpload });
    } catch (e) {
      if (e instanceof ApiError && e.status === 403) {
        setView("exhausted");
        return;
      }
      errorMessage = e instanceof ApiError && e.status === 429
        ? "Our AI agents are getting a lot of requests right now — try again in a moment."
        : "Something went wrong building your demo. Try again.";
    }
    const elapsed = Date.now() - start;
    const minDisplay = AGENTS.length * stageDelay + 300;
    if (elapsed < minDisplay) await wait(minDisplay - elapsed);

    if (!response) {
      setBuildError(errorMessage);
      setView("requirement");
      return;
    }

    const finalSpec = {
      agentName: response.agentName,
      agentTagline: response.agentTagline,
      inputLabel: response.inputLabel,
      modules: response.modules,
      categories: response.categories,
      items: response.items,
    };

    const status = {};
    finalSpec.items.forEach((it) => (status[it.id] = "pending"));
    statusRef.current = status;

    setAttemptId(response.attemptId);
    setTrialsUsed(response.trialsUsed);
    setSpec(finalSpec);
    setEvaluation(response.evaluation);
    setCreatedAt(new Date());
    setItemStatus(status);
    setGenTime((response.generationMs / 1000).toFixed(1));
    setStageIdx(AGENTS.length);
    setActiveModuleIdx(0);
    setReviewedModules(new Set([finalSpec.modules[0]?.id]));
    setModulesConfirmed(false);
    setNewReq("");
    setView("demo");
  }

  async function handleFileSelect(e) {
    const file = e.target.files?.[0];
    if (!file) return;
    let textContent = null;
    const looksLikeText = /^text\//.test(file.type) || /\.(txt|md|csv|json)$/i.test(file.name);
    if (looksLikeText) {
      try { textContent = await file.text(); } catch (err) { textContent = null; }
    }
    setAttachedFile({ name: file.name, size: file.size, textContent, file });
    e.target.value = "";
  }

  function removeAttachedFile() { setAttachedFile(null); }

  async function processItem(item) {
    setItemStatus((prev) => { const n = { ...prev, [item.id]: "active" }; statusRef.current = n; return n; });
    await wait(650);
    if (stopRef.current) return;
    await wait(Math.min(1300, item.reasoning.length * 26) + 300);
    if (stopRef.current) return;
    setItemStatus((prev) => { const n = { ...prev, [item.id]: "done" }; statusRef.current = n; return n; });
    await wait(260);
  }

  async function runAll(itemsList) {
    if (running || !spec) return;
    const list = itemsList || spec.items;
    setRunning(true); stopRef.current = false;
    const pending = list.filter((it) => statusRef.current[it.id] !== "done");
    for (const item of pending) { if (stopRef.current) break; await processItem(item); }
    setRunning(false);
  }

  function selectModule(idx) {
    if (!spec || idx < 0 || idx >= spec.modules.length) return;
    setActiveModuleIdx(idx);
    setReviewedModules((prev) => new Set([...prev, spec.modules[idx].id]));
    setScreenEditInstruction("");
    setScreenEditError("");
  }

  function addRequirement() {
    const text = newReq.trim();
    if (!text || !spec) return;
    setSpec((prev) => ({
      ...prev,
      modules: prev.modules.map((m, i) => (i === activeModuleIdx ? { ...m, requirements: [...m.requirements, text] } : m)),
    }));
    setNewReq("");
  }

  function updateRequirement(reqIdx, text) {
    if (!spec) return;
    setSpec((prev) => ({
      ...prev,
      modules: prev.modules.map((m, i) => (
        i === activeModuleIdx ? { ...m, requirements: m.requirements.map((r, ri) => (ri === reqIdx ? text : r)) } : m
      )),
    }));
  }

  function removeRequirement(reqIdx) {
    if (!spec) return;
    setSpec((prev) => ({
      ...prev,
      modules: prev.modules.map((m, i) => (
        i === activeModuleIdx ? { ...m, requirements: m.requirements.filter((_, ri) => ri !== reqIdx) } : m
      )),
    }));
  }

  async function confirmModules() {
    setConfirming(true);
    try {
      await Promise.all(spec.modules.map((m) => replaceModuleRequirements(m.id, m.requirements)));
    } catch (e) {
      // Non-fatal: the edited requirements already live in local state and
      // still drive the rest of the demo — this only affects whether the
      // backend's copy reflects the client's edits.
      console.error("Failed to sync edited requirements", e);
    }
    setModulesConfirmed(true);
    setConfirming(false);
    // activeModuleIdx drives the review Previous/Next nav pre-confirm, and
    // is reused as the tab-row selection post-confirm — without resetting
    // it here, the live preview would default to whichever module the
    // reviewer last navigated to instead of the first module.
    setActiveModuleIdx(0);
    runAll();
  }

  async function submitScreenEdit() {
    const instruction = screenEditInstruction.trim();
    if (!instruction || !activeModule || editingScreen) return;
    setEditingScreen(true);
    setScreenEditError("");
    try {
      const updated = await editModuleScreen(activeModule.id, instruction);
      // Only this module's previewHtml changes — every other module,
      // category, item, and the evaluation score stay exactly as they were.
      setSpec((prev) => ({
        ...prev,
        modules: prev.modules.map((m) => (m.id === updated.id ? { ...m, previewHtml: updated.previewHtml } : m)),
      }));
      setScreenEditInstruction("");
      // A screen edit spends one of the 3 free trials, same as a full
      // requirement submission — keep the counter shown everywhere in sync.
      setTrialsUsed(updated.trialsUsed);
      if (updated.trialsExhausted) { setView("exhausted"); return; }
    } catch (e) {
      if (e instanceof ApiError && e.status === 403) {
        setView("exhausted");
        setEditingScreen(false);
        return;
      }
      if (e instanceof ApiError && e.status === 429) {
        setScreenEditError("Gemini's free-tier quota is currently exhausted — try again in a bit.");
      } else {
        setScreenEditError("Couldn't apply that change. Try rephrasing it, or try again.");
      }
    }
    setEditingScreen(false);
  }

  async function approveDemo() {
    stopRef.current = true; setRunning(false);
    try { await approveAttempt(attemptId); } catch (e) { console.error("approveAttempt failed", e); }
    setView("approved");
  }

  async function rejectDemo() {
    stopRef.current = true; setRunning(false);
    try {
      const result = await rejectAttempt(attemptId);
      setTrialsUsed(result.trialsUsed);
      if (result.trialsExhausted) { setView("exhausted"); return; }
    } catch (e) {
      console.error("rejectAttempt failed", e);
      if (trialsUsed >= 3) { setView("exhausted"); return; }
    }
    setReqText("");
    setView("requirement");
  }

  const isLastTrial = trialsUsed >= 3;
  const activeModule = spec ? spec.modules[activeModuleIdx] : null;
  const allModulesReviewed = spec ? reviewedModules.size >= spec.modules.length : false;
  const createdLabel = createdAt ? createdAt.toLocaleString(undefined, { month: "short", day: "numeric", year: "numeric", hour: "2-digit", minute: "2-digit" }) : "—";

  return (
    <div className={`ent-root ent-theme-${theme}`}>
      <div className="ent-shell">
        <header className="ent-header">
          <div style={{ display: "flex", alignItems: "center" }}>
            {view !== "home" && (
              <button className="ent-back-arrow" onClick={goHome} aria-label="Back to home">
                <ArrowLeft size={16} />
              </button>
            )}
            <div className="ent-logo" onClick={goHome} role="button" tabIndex={0}>
              <span className="ent-logo-mark"><Sparkles size={16} /></span>
              <div>
                <span className="ent-logo-text">Winfomi Instant</span>
                <span className="ent-logo-sub">AI CLIENT PROTOTYPE GENERATOR</span>
              </div>
            </div>
          </div>
          {view === "home" && (
            <nav className="ent-nav">
              <a onClick={() => scrollTo("ent-platform")}>Why it works</a>
              <a onClick={() => scrollTo("ent-how")}>How it works</a>
            </nav>
          )}
          <div className="ent-header-actions">
            <Link href="/my-demos" className="ent-btn ent-btn-outline ent-btn-sm">
              My demos
            </Link>
            {view === "home" && (
              <button className="ent-btn ent-btn-primary ent-btn-sm" onClick={startFlow}>
                Build it live <ArrowRight size={14} />
              </button>
            )}
            <button className="ent-theme-toggle" onClick={toggleTheme} aria-label="Toggle theme">
              {theme === "light" ? <Moon size={16} /> : <Sun size={16} />}
            </button>
          </div>
        </header>

        {/* ============================= HOME ============================= */}
        {view === "home" && (
          <>
            <section className="ent-hero">
              <div className="ent-eyebrow"><Sparkles size={13} /> No presales queue</div>
              <h1 className="ent-headline">Describe the problem. Watch it get built.</h1>
              <p className="ent-sub">
                Type any business process in plain English. In seconds you'll get a{" "}
                <span className="hl">working, interactive preview</span> of the agent that would run it —
                built live, before anyone gets on a call with you. No slide decks, no scoping calls,
                no waiting on a dev team's backlog — just a real, clickable prototype of the exact
                workflow you described, ready before you'd have finished explaining it to a person.
              </p>
              <div className="ent-hero-actions">
                <button className="ent-btn ent-btn-primary" onClick={startFlow}>
                  Build it live <ArrowRight size={16} />
                </button>
                <button className="ent-btn ent-btn-outline" onClick={() => scrollTo("ent-how")}>
                  See how it works
                </button>
              </div>
              <div className="ent-tag-row">
                <span className="ent-tag-pill">Ticket routing</span>
                <span className="ent-tag-pill">Lead qualification</span>
                <span className="ent-tag-pill">Expense review</span>
                <span className="ent-tag-pill">…or describe your own</span>
              </div>
            </section>

            <section className="ent-section" id="ent-platform">
              <div className="ent-section-head">
                <div className="ent-section-eyebrow">Why it works</div>
                <h2 className="ent-section-title">No deck. No queue. Just built.</h2>
                <p className="ent-section-sub">
                  Everything here is designed to close the gap between a client's first question and
                  something real to look at.
                </p>
              </div>
              <div className="ent-cards">
                <div className="ent-feature-card">
                  <div className="ent-feature-icon"><Clock size={18} /></div>
                  <h3>Nothing to wait for</h3>
                  <p>Skip the presales queue entirely. The build starts the moment you finish typing.</p>
                </div>
                <div className="ent-feature-card">
                  <div className="ent-feature-icon"><Eye size={18} /></div>
                  <h3>A real working preview</h3>
                  <p>Not a slide deck — an interactive console you can click through and run yourself.</p>
                </div>
                <div className="ent-feature-card">
                  <div className="ent-feature-icon"><Sparkles size={18} /></div>
                  <h3>Shaped by your words</h3>
                  <p>Every category, item, and decision is generated from exactly what you described.</p>
                </div>
              </div>
            </section>

            <section className="ent-section" id="ent-how">
              <div className="ent-section-head">
                <div className="ent-section-eyebrow">How it works</div>
                <h2 className="ent-section-title">No sales call. Just type, and see it work.</h2>
                <p className="ent-section-sub">Four steps, and none of them involve waiting for a human.</p>
              </div>
              <div className="ent-steps">
                <div className="ent-step">
                  <div className="ent-step-num">01</div>
                  <div className="ent-step-icon"><MessageSquare size={15} /></div>
                  <h4>Tell us the problem</h4>
                  <p>Describe your process in plain English — no forms, no jargon.</p>
                </div>
                <div className="ent-step">
                  <div className="ent-step-num">02</div>
                  <div className="ent-step-icon"><Bot size={15} /></div>
                  <h4>Agents plan and build</h4>
                  <p>Watch the build happen live — planning, designing, wiring the logic.</p>
                </div>
                <div className="ent-step">
                  <div className="ent-step-num">03</div>
                  <div className="ent-step-icon"><Eye size={15} /></div>
                  <h4>Preview the demo</h4>
                  <p>An interactive, working preview — not a slide deck.</p>
                </div>
                <div className="ent-step">
                  <div className="ent-step-num">04</div>
                  <div className="ent-step-icon"><CheckCircle2 size={15} /></div>
                  <h4>Approve, or refine</h4>
                  <p>Like it? Approve it. Not quite? You get up to three tries.</p>
                </div>
              </div>
            </section>

            <section className="ent-section">
              <div className="ent-cta-band">
                <h3>See your process running before you ever talk to a rep.</h3>
                <p>Free to try. No account needed.</p>
                <button className="ent-btn ent-btn-primary" onClick={startFlow}>
                  Build it live <ArrowRight size={16} />
                </button>
              </div>
            </section>

            <footer className="ent-footer">
              No decks. No queues. Just built.
              <span aria-hidden="true"> · </span>
              <Link href="/admin" className="ent-footer-admin-link">Admin</Link>
            </footer>
          </>
        )}

        {/* ============================= EMAIL ============================= */}
        {view === "email" && (
          <div className="ent-flow-wrap">
            <div className="ent-flow-card">
              <div className="ent-dots"><span className="ent-dot active" /><span className="ent-dot" /></div>
              <div className="ent-flow-icon"><Mail size={19} /></div>
              <h2 className="ent-flow-title">Let's see what we can build.</h2>
              <p className="ent-flow-sub">
                Leave your email so we can follow up if you'd like this built for real. We won't use it for
                anything else.
              </p>
              <div>
                <div className="ent-field">
                  <input
                    className="ent-input" type="email" placeholder="you@company.com" value={email}
                    onChange={(e) => { setEmail(e.target.value); if (emailErr) setEmailErr(""); }} autoFocus
                    onKeyDown={(e) => { if (e.key === "Enter") submitEmail(e); }}
                  />
                </div>
                {emailErr && <p className="ent-field-error">{emailErr}</p>}
                <div className="ent-flow-actions">
                  <button type="button" className="ent-btn ent-btn-ghost" onClick={goHome}>
                    <ArrowLeft size={14} /> Back
                  </button>
                  <button type="button" className="ent-btn ent-btn-primary" onClick={submitEmail}>
                    Continue <ArrowRight size={15} />
                  </button>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* ============================= REQUIREMENT ============================= */}
        {view === "requirement" && (
          <div className="ent-flow-wrap">
            <div className="ent-flow-card">
              {trialsUsed === 0 ? (
                <div className="ent-dots"><span className="ent-dot active" /><span className="ent-dot active" /></div>
              ) : (
                <div className="ent-trial-banner">
                  <Zap size={12} /> Trial {trialsUsed + 1} of 3
                </div>
              )}
              <div className="ent-flow-icon"><Bot size={19} /></div>
              <h2 className="ent-flow-title">{trialsUsed === 0 ? "What should the agent handle?" : "Let's try again."}</h2>
              <p className="ent-flow-sub">
                {trialsUsed === 0
                  ? "Describe the process in plain English. Be as specific as you like."
                  : "Tell us what's missing, or describe a different problem — you have " + (3 - trialsUsed) + " tr" + (3 - trialsUsed === 1 ? "y" : "ies") + " left."}
              </p>
              {buildError && <p className="ent-field-error">{buildError}</p>}
              <div>
                <div className="ent-field">
                  <textarea
                    className="ent-input ent-textarea"
                    placeholder="e.g. I want to auto-route support tickets by urgency and topic"
                    value={reqText} onChange={(e) => setReqText(e.target.value)} autoFocus
                    onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); submitRequirement(reqText); } }}
                  />
                </div>
                <input ref={fileInputRef} type="file" style={{ display: "none" }} onChange={handleFileSelect} />
                {!attachedFile ? (
                  <button type="button" className="ent-attach-link" onClick={() => fileInputRef.current?.click()}>
                    Have a requirements doc? Attach it — text above is still optional either way
                  </button>
                ) : (
                  <div className="ent-attach-chip">
                    <FileText size={13} />
                    <span>{attachedFile.name}</span>
                    <button type="button" onClick={removeAttachedFile} aria-label="Remove attached file"><X size={12} /></button>
                  </div>
                )}
                <div className="ent-chips">
                  {EXAMPLES.map((ex) => (
                    <button key={ex} type="button" className="ent-chip" onClick={() => setReqText(ex)}>{ex}</button>
                  ))}
                </div>
                <div className="ent-flow-actions">
                  {trialsUsed === 0 ? (
                    <button type="button" className="ent-btn ent-btn-ghost" onClick={() => setView("email")}>
                      <ArrowLeft size={14} /> Back
                    </button>
                  ) : <span />}
                  <button type="button" className="ent-btn ent-btn-primary" disabled={!reqText.trim() && !attachedFile} onClick={() => submitRequirement(reqText)}>
                    Build it <ArrowRight size={15} />
                  </button>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* ============================= BUILDING ============================= */}
        {view === "building" && (
          <div className="ent-build-wrap">
            <div className="ent-build-head">
              <h2>Building your demo, live.</h2>
              <p>Four agents are working together — this usually takes a few seconds.</p>
            </div>

            <div className="ent-agent-list">
              {AGENTS.map((agent, i) => {
                const Icon = agent.icon;
                const state = i < stageIdx ? "done" : i === stageIdx ? "active" : "pending";
                return (
                  <div className={`ent-agent-row ${state}`} key={agent.id}>
                    <div className="ent-agent-avatar" style={{ background: agent.color }}>
                      <Icon size={18} />
                    </div>
                    <div className="ent-agent-info">
                      <h4>{agent.name}</h4>
                      <p>{agent.description}</p>
                    </div>
                    <div className={`ent-agent-status ${state}`}>
                      {state === "done" && <><CheckCircle2 size={14} /> Completed</>}
                      {state === "active" && <><Loader2 size={14} className="ent-spin" /> Running</>}
                      {state === "pending" && <>Waiting</>}
                    </div>
                  </div>
                );
              })}
            </div>

            <div className="ent-progress-wrap" style={{ marginBottom: 16 }}>
              <span className="ent-progress-label">Overall Progress</span>
              <div className="ent-progress-track">
                <div className="ent-progress-fill" style={{ width: `${Math.min(100, (stageIdx / AGENTS.length) * 100)}%` }} />
              </div>
              <span className="ent-progress-pct">{Math.min(100, Math.round((stageIdx / AGENTS.length) * 100))}%</span>
            </div>

            <div className="ent-plate">
              <div className="ent-console" ref={buildLogRef}>
                {buildLines.map((line, i) => (
                  <div className="ent-console-line" key={i}><span className="pfx">&gt;</span>{line}</div>
                ))}
                <div className="ent-console-cursor">still working<span className="car" /></div>
              </div>
            </div>
          </div>
        )}

        {/* ============================= DEMO ============================= */}
        {view === "demo" && spec && (
          <div style={{ padding: "30px 0 60px" }}>
            <div className="ent-demo-head">
              <div className="ent-demo-title">
                <div className="ent-agent-icon"><Sparkles size={18} /></div>
                <div>
                  <h2>{spec.agentName}</h2>
                  <p>{spec.agentTagline}</p>
                </div>
              </div>
              <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
                {genTime && <span className="ent-badge"><Zap size={11} /> Generated in {genTime}s</span>}
                <span className="ent-badge">Trial {trialsUsed} of 3</span>
              </div>
            </div>

            {/* ---- Row: workflow diagram + demo details ---- */}
            <div className="ent-dash-row">
              <div className="ent-card">
                <div className="ent-card-header">
                  <h3 className="ent-card-title"><Workflow size={15} /> Generated Workflow</h3>
                  <p className="ent-card-sub">The functional modules identified for this solution</p>
                </div>
                <div className="ent-flow-diagram-row">
                  {spec.modules.map((m, i) => (
                    <React.Fragment key={m.id}>
                      <div className="ent-flow-box">
                        <span className="ent-flow-num">STEP {i + 1}</span>
                        <span className="ent-flow-title-txt">{m.title}</span>
                      </div>
                      {i < spec.modules.length - 1 && <ArrowRight className="ent-flow-arrow" size={16} />}
                    </React.Fragment>
                  ))}
                </div>
              </div>
              <div className="ent-card">
                <div className="ent-card-header">
                  <h3 className="ent-card-title"><Info size={15} /> Demo Details</h3>
                </div>
                <div className="ent-meta-list">
                  <div className="ent-meta-row"><span>Demo Name</span><strong>{spec.agentName}</strong></div>
                  <div className="ent-meta-row"><span>Created On</span><strong>{createdLabel}</strong></div>
                  <div className="ent-meta-row"><span>Workflow Steps</span><strong>{spec.modules.length}</strong></div>
                  <div className="ent-meta-row"><span>Quality Score</span><strong>{evaluation ? evaluation.overall.toFixed(1) : "—"}/10</strong></div>
                  <div className="ent-meta-row">
                    <span>Status</span>
                    <span className={`ent-status-badge ${modulesConfirmed ? "ready" : "review"}`}>{modulesConfirmed ? "Ready" : "In Review"}</span>
                  </div>
                </div>
              </div>
            </div>

            <div className="ent-grid">
              {/* ---- LEFT: modules ---- */}
              <div className="ent-panel">
                <div className="ent-panel-head">
                  <span className="ent-panel-title"><Layers size={13} /> Modules</span>
                  <span className="ent-panel-count">
                    {modulesConfirmed ? `${spec.modules.length} ready` : `${reviewedModules.size}/${spec.modules.length} reviewed`}
                  </span>
                </div>
                <div className="ent-module-list">
                  {spec.modules.map((m, i) => (
                    <div
                      key={m.id}
                      className={`ent-module-card${i === activeModuleIdx ? " active" : ""}`}
                      onClick={() => selectModule(i)}
                      style={{ cursor: "pointer" }}
                    >
                      <div className="ent-module-head">
                        <span className="ent-module-num">{i + 1}</span>
                        <h4>{m.title}</h4>
                        {reviewedModules.has(m.id) && !modulesConfirmed && <CheckCircle2 size={13} color="var(--success)" />}
                      </div>
                      <ul className="ent-module-reqs">
                        {m.requirements.map((r, ri) => <li key={ri}>{r}</li>)}
                      </ul>
                      {modulesConfirmed && (
                        <button
                          className="ent-btn ent-btn-primary ent-btn-sm ent-module-play"
                          onClick={(e) => { e.stopPropagation(); selectModule(i); }}
                        >
                          <Play size={12} /> Play module
                        </button>
                      )}
                    </div>
                  ))}
                </div>
              </div>

              {/* ---- CENTER: module review editor, or agent reasoning once confirmed ---- */}
              {!modulesConfirmed ? (
                <div className="ent-panel ent-agent-panel">
                  <div className="ent-panel-head">
                    <span className="ent-panel-title"><Bot size={13} /> Reviewing: {activeModule?.title}</span>
                  </div>
                  <p className="ent-module-editor-note">
                    Edit or remove anything below, or add a new line — the module card on the left updates as you go.
                  </p>
                  <div className="ent-req-edit-list">
                    {activeModule?.requirements.map((r, ri) => (
                      <div className="ent-req-edit-row" key={ri}>
                        <input
                          className="ent-input" value={r}
                          onChange={(e) => updateRequirement(ri, e.target.value)}
                        />
                        <button className="ent-req-remove" onClick={() => removeRequirement(ri)} aria-label="Remove requirement">
                          <X size={14} />
                        </button>
                      </div>
                    ))}
                  </div>
                  <div className="ent-add-req-row">
                    <input
                      className="ent-input" placeholder="Add another requirement…" value={newReq}
                      onChange={(e) => setNewReq(e.target.value)}
                      onKeyDown={(e) => { if (e.key === "Enter") addRequirement(); }}
                    />
                    <button className="ent-btn ent-btn-outline ent-btn-sm" onClick={addRequirement}>
                      <Plus size={13} /> Add
                    </button>
                  </div>

                  {allModulesReviewed ? (
                    <div className="ent-confirm-block">
                      <p>All modules reviewed. Are these requirements good to go?</p>
                      <button className="ent-btn ent-btn-primary" onClick={confirmModules} disabled={confirming}>
                        {confirming ? "Generating modules…" : <>Yes, generate modules <ArrowRight size={14} /></>}
                      </button>
                    </div>
                  ) : (
                    <div className="ent-nav-row">
                      <button className="ent-btn ent-btn-outline ent-btn-sm" disabled={activeModuleIdx === 0} onClick={() => selectModule(activeModuleIdx - 1)}>
                        <ArrowLeft size={13} /> Previous
                      </button>
                      <button className="ent-btn ent-btn-outline ent-btn-sm" disabled={activeModuleIdx === spec.modules.length - 1} onClick={() => selectModule(activeModuleIdx + 1)}>
                        Next <ArrowRight size={13} />
                      </button>
                    </div>
                  )}
                </div>
              ) : (
                <div className="ent-panel ent-agent-panel">
                  <div className="ent-panel-head">
                    <span className="ent-panel-title"><Sparkles size={13} /> Live Preview</span>
                  </div>
                  <div className="ent-item-pills">
                    {spec.modules.map((m, i) => (
                      <button
                        key={m.id}
                        className={`ent-item-pill${activeModuleIdx === i ? " active" : ""}`}
                        onClick={() => selectModule(i)}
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
                        style={{ width: "100%", minWidth: 720, height: "100%", minHeight: 420, border: "none", borderRadius: 8, background: "#fff" }}
                        title={`${activeModule.title} preview`}
                      />
                    </div>
                  ) : (
                    <div className="ent-empty-note" style={{ minHeight: 420, display: "flex", alignItems: "center", justifyContent: "center" }}>
                      Preview not available for this module.
                    </div>
                  )}

                  {/* Scoped edit: only this module's screen changes — everything else in the demo stays exactly as generated */}
                  <div className="ent-screen-edit-row" style={{ marginTop: 12, display: "flex", gap: 8 }}>
                    <input
                      className="ent-input"
                      placeholder={`Describe a change to this screen (e.g. "add a date filter")…`}
                      value={screenEditInstruction}
                      disabled={editingScreen}
                      onChange={(e) => setScreenEditInstruction(e.target.value)}
                      onKeyDown={(e) => { if (e.key === "Enter") submitScreenEdit(); }}
                    />
                    <button
                      className="ent-btn ent-btn-outline ent-btn-sm"
                      onClick={submitScreenEdit}
                      disabled={editingScreen || !screenEditInstruction.trim()}
                    >
                      {editingScreen ? <><Loader2 size={13} className="ent-spin" /> Applying…</> : "Apply change"}
                    </button>
                  </div>
                  {screenEditError && (
                    <p className="ent-field-error" style={{ marginTop: 6 }}>{screenEditError}</p>
                  )}
                </div>
              )}

              {/* ---- RIGHT: outcomes ---- */}
              <div className="ent-panel">
                <div className="ent-panel-head"><span className="ent-panel-title">Outcomes</span></div>
                {!modulesConfirmed && (
                  <p className="ent-outcomes-hint">Outcomes will fill in once your modules are confirmed and the agent runs.</p>
                )}
                <div className="ent-bins">
                  {spec.categories.map((cat) => {
                    const items = spec.items.filter((it) => it.categoryId === cat.id && itemStatus[it.id] === "done");
                    return (
                      <div className="ent-bin" key={cat.id}>
                        <div className="ent-bin-head">
                          <span className="ent-bin-name"><span className="ent-bin-dot" style={{ background: cat.color }} />{cat.name}</span>
                          <span className="ent-bin-count">{items.length}</span>
                        </div>
                        {items.length === 0 && <div className="ent-bin-empty">{cat.description}</div>}
                        {items.map((it) => (
                          <div className="ent-outcome-item" key={it.id}>
                            <p className="t">{it.title}</p>
                            <div className="ent-confidence-row">
                              <div className="ent-confidence-track">
                                <div className="ent-confidence-fill" style={{ width: `${it.confidence}%`, background: cat.color }} />
                              </div>
                              <span className="ent-confidence-num">{it.confidence}%</span>
                            </div>
                          </div>
                        ))}
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>

            {/* ---- Row: solution quality + decision (only once modules are generated) ---- */}
            {modulesConfirmed && (
              <div className="ent-dash-row-rev">
                <div className="ent-card">
                  <div className="ent-card-header">
                    <h3 className="ent-card-title"><Gauge size={15} /> Solution Quality</h3>
                    <p className="ent-card-sub">Computed from the generated workflow</p>
                  </div>
                  {evaluation && (
                    <div className="ent-score-row">
                      <ScoreGauge value={evaluation.overall} />
                      <div className="ent-score-bars">
                        <div>
                          <div className="ent-score-bar-label"><span>Coverage</span><span>{evaluation.coverage}%</span></div>
                          <div className="ent-score-track"><div className="ent-score-fill" style={{ width: `${evaluation.coverage}%` }} /></div>
                        </div>
                        <div>
                          <div className="ent-score-bar-label"><span>Confidence</span><span>{evaluation.confidence}%</span></div>
                          <div className="ent-score-track"><div className="ent-score-fill" style={{ width: `${evaluation.confidence}%` }} /></div>
                        </div>
                        <div>
                          <div className="ent-score-bar-label"><span>Completeness</span><span>{evaluation.completeness}%</span></div>
                          <div className="ent-score-track"><div className="ent-score-fill" style={{ width: `${evaluation.completeness}%` }} /></div>
                        </div>
                      </div>
                    </div>
                  )}
                </div>
                <div className="ent-card">
                  <div className="ent-decision-bar">
                    <div className="q">
                      Does this match what you had in mind?
                      <span>You can approve it, or refine your requirement and try again.</span>
                    </div>
                    <div className="ent-decision-actions">
                      <button className="ent-btn ent-btn-outline" onClick={rejectDemo}>
                        <RotateCcw size={15} /> {isLastTrial ? "This isn't it" : "Not quite — try again"}
                      </button>
                      <button className="ent-btn ent-btn-success" onClick={approveDemo}>
                        <ThumbsUp size={15} /> Approve this demo
                      </button>
                    </div>
                  </div>
                </div>
              </div>
            )}
          </div>
        )}

        {/* ============================= APPROVED ============================= */}
        {view === "approved" && (
          <div className="ent-flow-wrap">
            <div className="ent-flow-card" style={{ maxWidth: 480, textAlign: "center" }}>
              <div className="ent-result-icon"><CheckCircle2 size={24} /></div>
              <h2 className="ent-result-title">Approved — nice work.</h2>
              <p className="ent-result-sub">
                We've saved this demo along with your requirement. Someone from our team will follow up at{" "}
                <strong>{email}</strong> to talk about building this for real.
              </p>
              <div className="ent-result-actions">
                <button className="ent-btn ent-btn-primary" onClick={goHome}>Return home</button>
              </div>
            </div>
          </div>
        )}

        {/* ============================= EXHAUSTED ============================= */}
        {view === "exhausted" && (
          <div className="ent-flow-wrap">
            <div className="ent-flow-card" style={{ maxWidth: 480, textAlign: "center" }}>
              <div className="ent-result-icon"><Mail size={21} /></div>
              <h2 className="ent-result-title">That's all three previews.</h2>
              <p className="ent-result-sub">
                Some problems need more than a quick preview to get right. We've saved everything you tried,
                and our team will follow up at <strong>{email}</strong> with something built specifically for
                this.
              </p>
              <div className="ent-result-actions">
                <button className="ent-btn ent-btn-primary" onClick={goHome}>Return home</button>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
