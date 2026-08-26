// Client for the FastAPI backend. The client demo builder calls these
// directly from the browser (CORS on the backend allows this origin); the
// admin console also calls the /admin/* ones directly, using a JWT it
// stashes in sessionStorage after login (see app/login/page.js).

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

class ApiError extends Error {
  constructor(message, status, detail) {
    super(message);
    this.status = status;
    this.detail = detail;
  }
}

async function request(path, options = {}) {
  const res = await fetch(`${API_URL}${path}`, options);
  if (!res.ok) {
    let detail = null;
    try { detail = await res.json(); } catch (e) { /* no JSON body */ }
    const message = detail?.detail?.message || detail?.detail || res.statusText;
    throw new ApiError(message, res.status, detail);
  }
  if (res.status === 204) return null;
  return res.json();
}

function authHeaders(token) {
  return token ? { Authorization: `Bearer ${token}` } : {};
}

// ---------------------------------------------------------------------------
// Client flow (public, no auth)
// ---------------------------------------------------------------------------

export function createLead(email) {
  return request("/leads", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email }),
  });
}

export function createAttempt({ email, requirementText, file }) {
  const form = new FormData();
  form.append("email", email);
  form.append("requirementText", requirementText || "");
  if (file) form.append("file", file);
  return request("/attempts", { method: "POST", body: form });
}

export function replaceModuleRequirements(moduleId, requirements) {
  return request(`/modules/${moduleId}/requirements`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ requirements }),
  });
}

export function approveAttempt(attemptId) {
  return request(`/attempts/${attemptId}/approve`, { method: "POST" });
}

export function rejectAttempt(attemptId) {
  return request(`/attempts/${attemptId}/reject`, { method: "POST" });
}

export function editModuleScreen(moduleId, instruction) {
  return request(`/modules/${moduleId}/screen/edit`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ instruction }),
  });
}

export function getApprovedDemos(email) {
  return request(`/leads/approved-demos?email=${encodeURIComponent(email)}`);
}

// ---------------------------------------------------------------------------
// Admin (JWT-authenticated)
// ---------------------------------------------------------------------------

export function adminLogin(email, password) {
  return request("/admin/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
}

export function getAdminStats(token) {
  return request("/admin/stats", { headers: authHeaders(token) });
}

export function getAdminClients(token, query) {
  const qs = query ? `?q=${encodeURIComponent(query)}` : "";
  return request(`/admin/clients${qs}`, { headers: authHeaders(token) });
}

export function getAdminClientDetail(token, leadId) {
  return request(`/admin/clients/${leadId}`, { headers: authHeaders(token) });
}

export { ApiError };
