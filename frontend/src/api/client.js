// The one place that talks to the backend. Pages never call fetch() directly.
export const API_URL = (import.meta.env.VITE_API_URL || "http://127.0.0.1:8000/api").replace(/\/$/, "");

let token = null;
let onUnauthorized = () => {};
let onForbidden = () => {};
let onRefreshGuest = null;
let pendingGuestRefresh = null;

export function getToken() {
  return token;
}

export function setToken(value) {
  token = value;
}

// Called when the server says 401 (expired/invalid token or unauthenticated write).
export function setUnauthorizedHandler(fn) {
  onUnauthorized = fn || (() => {});
}

// Called when the server says 403 (authenticated or guest lacks permission).
export function setForbiddenHandler(fn) {
  onForbidden = fn || (() => {});
}

// Called once when a guest token expires (401) to fetch a fresh guest token and retry.
export function setGuestRefreshHandler(fn) {
  onRefreshGuest = fn || null;
}

export class ApiError extends Error {
  constructor(status, code, message, details) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

function buildUrl(path, params) {
  const url = new URL(API_URL + path);
  Object.entries(params || {}).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") url.searchParams.set(key, value);
  });
  return url.toString();
}

// Backend errors look like {"error": {"code", "message", "details": [{"field", "message"}]}}
function messageFrom(data, fallback) {
  const err = data && data.error;
  if (err) {
    const detail = Array.isArray(err.details) && err.details.length
      ? err.details.map((d) => d.message).filter(Boolean).join("; ")
      : "";
    return detail ? `${err.message}: ${detail}` : err.message;
  }
  if (data && typeof data.detail === "string") return data.detail;
  return fallback;
}

export async function api(path, { method = "GET", json, form, params, auth = true, handleAuthError = true, _retried = false } = {}) {
  const headers = {};
  let body;
  if (json !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(json);
  } else if (form) {
    headers["Content-Type"] = "application/x-www-form-urlencoded";
    body = new URLSearchParams(form).toString();
  }
  if (auth && token) headers.Authorization = `Bearer ${token}`;

  let response;
  try {
    response = await fetch(buildUrl(path, params), { method, headers, body });
  } catch {
    throw new ApiError(0, "NETWORK", `Cannot reach the server at ${API_URL}. Check that the backend is running.`);
  }

  const text = await response.text();
  let data = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = null;
  }

  const isWrite = method.toUpperCase() !== "GET" && method.toUpperCase() !== "HEAD";
  if (!response.ok) {
    if (response.status === 401 && auth && !_retried && onRefreshGuest) {
      if (!pendingGuestRefresh) {
        pendingGuestRefresh = Promise.resolve(onRefreshGuest()).finally(() => {
          pendingGuestRefresh = null;
        });
      }
      const refreshed = await pendingGuestRefresh;
      if (refreshed) {
        return api(path, { method, json, form, params, auth, handleAuthError, _retried: true });
      }
    }
    if (response.status === 401 && auth && handleAuthError && isWrite) onUnauthorized(Boolean(token));
    if (response.status === 403 && auth && handleAuthError && isWrite) onForbidden();
    throw new ApiError(
      response.status,
      (data && data.error && data.error.code) || "ERROR",
      messageFrom(data, `Request failed (${response.status})`),
      data && data.error && data.error.details,
    );
  }
  return data;
}
