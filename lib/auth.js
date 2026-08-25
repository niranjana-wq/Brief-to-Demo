// Temporary mock auth layer. Swap validateCredentials for a real database
// lookup (hashed password, "role" column) once the backend exists — the
// session cookie shape, middleware, and login/logout routes all stay the same.

export const SESSION_COOKIE = "conjure_session";

const MOCK_USERS = [
  { email: "admin@conjure.dev", password: "conjure-admin", role: "admin" },
];

export function validateCredentials(email, password) {
  const user = MOCK_USERS.find(
    (u) =>
      u.email.toLowerCase() === String(email || "").trim().toLowerCase() &&
      u.password === password
  );
  return user ? { email: user.email, role: user.role } : null;
}

export function encodeSession(session) {
  return btoa(JSON.stringify(session));
}

export function decodeSession(raw) {
  if (!raw) return null;
  try {
    return JSON.parse(atob(raw));
  } catch (e) {
    return null;
  }
}
