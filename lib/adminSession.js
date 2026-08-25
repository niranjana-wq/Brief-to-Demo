// The FastAPI backend JWT for admin data access is a *second*, independent
// auth layer from the Next.js page-gate session cookie (see proxy.js /
// lib/auth.js) — that cookie controls who can load /admin at all; this
// token controls who the backend will actually answer with real data.
// Stored in sessionStorage (not httpOnly) since AdminConsole needs to read
// it client-side to attach it as an Authorization header on direct
// browser-to-backend fetches.

export const BACKEND_TOKEN_KEY = "conjure_backend_token";

export function getBackendToken() {
  if (typeof window === "undefined") return null;
  try { return window.sessionStorage.getItem(BACKEND_TOKEN_KEY); }
  catch (e) { return null; }
}

export function setBackendToken(token) {
  if (typeof window === "undefined") return;
  try { window.sessionStorage.setItem(BACKEND_TOKEN_KEY, token); }
  catch (e) { /* sessionStorage unavailable */ }
}

export function clearBackendToken() {
  if (typeof window === "undefined") return;
  try { window.sessionStorage.removeItem(BACKEND_TOKEN_KEY); }
  catch (e) { /* sessionStorage unavailable */ }
}
