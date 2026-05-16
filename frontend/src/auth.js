import { Amplify } from "aws-amplify";
import { fetchAuthSession, signOut as amplifySignOut } from "aws-amplify/auth";
import amplifyConfig, { cognitoConfigured } from "./amplifyconfiguration";

const API_BASE = import.meta.env.VITE_API_URL || "/api";

export function initAuth() {
  if (cognitoConfigured) {
    Amplify.configure(amplifyConfig);
  }
}

/** Clear stale tokens that block the Cognito UI (run once on load). */
export function clearStaleAuth() {
  const token = localStorage.getItem("hs_token");
  if (!token) return;
  try {
    const part = token.split(".")[1];
    if (!part) return;
    const payload = JSON.parse(atob(part.replace(/-/g, "+").replace(/_/g, "/")));
    if (payload.iss?.includes("cognito-idp") && !cognitoConfigured) {
      localStorage.removeItem("hs_token");
      localStorage.removeItem("hs_user");
    }
  } catch {
    /* keep token */
  }
}

export function isCognitoEnabled() {
  return cognitoConfigured;
}

export function getToken() {
  return localStorage.getItem("hs_token");
}

export function setSession(token, user) {
  localStorage.setItem("hs_token", token);
  localStorage.setItem("hs_user", JSON.stringify(user));
  window.dispatchEvent(new Event("hs-auth"));
}

export function getUser() {
  const raw = localStorage.getItem("hs_user");
  return raw ? JSON.parse(raw) : null;
}

export async function logout() {
  localStorage.removeItem("hs_token");
  localStorage.removeItem("hs_user");
  if (cognitoConfigured) {
    try {
      await amplifySignOut({ global: true });
    } catch {
      /* session may already be cleared */
    }
  }
  window.dispatchEvent(new Event("hs-auth"));
}

async function parseRes(res) {
  const text = await res.text();
  let data = {};
  try {
    data = text ? JSON.parse(text) : {};
  } catch {
    const snippet = text?.trim()?.slice(0, 240);
    throw new Error(snippet || `Server error (${res.status})`);
  }
  if (!res.ok) {
    throw new Error([data.error, data.hint, data.detail].filter(Boolean).join(" — ") || "Request failed");
  }
  return data;
}

export async function loginLocal(email, password) {
  const res = await fetch(`${API_BASE}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  const data = await parseRes(res);
  setSession(data.token, data.user);
  return data;
}

export async function registerLocal(payload) {
  const res = await fetch(`${API_BASE}/auth/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await parseRes(res);
  setSession(data.token, data.user);
  return data;
}

/** After Cognito sign-in, sync profile and store API-compatible JWT */
export async function syncCognitoSession(_cognitoUser, role = "candidate") {
  const session = await fetchAuthSession();
  const idToken = session.tokens?.idToken?.toString();
  if (!idToken) throw new Error("No Cognito session");
  const payload = session.tokens?.idToken?.payload || {};
  const email = payload.email;
  const sub = payload.sub;

  const res = await fetch(`${API_BASE}/auth/cognito-sync`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${idToken}`,
    },
    body: JSON.stringify({
      sub,
      email,
      role,
      full_name: email?.split("@")[0] || "User",
    }),
  });
  const profile = await parseRes(res);
  const { token: apiToken, ...rest } = profile;
  const user = {
    ...rest,
    id: rest.id || sub,
    role: rest.role || role,
    email: rest.email || email,
  };
  setSession(apiToken || idToken, user);
  return user;
}

export async function getCognitoToken() {
  if (!cognitoConfigured) return getToken();
  const session = await fetchAuthSession();
  return session.tokens?.idToken?.toString() || getToken();
}

export { API_BASE };
