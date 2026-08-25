// Temporary persistence layer, backed by localStorage. Swap these three
// function bodies for real API calls once the backend/DB is ready — keep
// the signatures the same so nothing else in the app has to change.

const PREFIX = "conjure:";

export async function getItem(key) {
  if (typeof window === "undefined") return null;
  const raw = window.localStorage.getItem(PREFIX + key);
  return raw ? JSON.parse(raw) : null;
}

export async function setItem(key, value) {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(PREFIX + key, JSON.stringify(value));
}

export async function listKeys(prefixFilter) {
  if (typeof window === "undefined") return [];
  const keys = [];
  for (let i = 0; i < window.localStorage.length; i++) {
    const k = window.localStorage.key(i);
    if (k && k.startsWith(PREFIX + prefixFilter)) keys.push(k.slice(PREFIX.length));
  }
  return keys;
}
