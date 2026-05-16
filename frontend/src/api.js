import { API_BASE, getToken } from "./auth";

async function request(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  if (!(options.body instanceof FormData)) {
    headers["Content-Type"] = headers["Content-Type"] || "application/json";
  }
  const res = await fetch(`${API_BASE}/${path}`, { ...options, headers });
  const text = await res.text();
  let data = {};
  try {
    data = text ? JSON.parse(text) : {};
  } catch {
    data = { raw: text };
  }
  if (!res.ok) {
    let hint = "";
    if (res.status === 500) {
      hint = " Backend error — run STOP_WINDOWS.bat then START_WINDOWS.bat.";
    } else if (res.status === 403) {
      hint =
        " You may be signed in as candidate — log out, choose Interviewer on the home page, then sign in again.";
    }
    throw new Error((data.error || data.message || res.statusText) + hint);
  }
  return data;
}

export const api = {
  me: () => request("users/me"),
  searchInterviewers: (q) =>
    request(`users/search/interviewers?${new URLSearchParams(q)}`).then((data) => ({
      ...data,
      interviewers: data.interviewers || data.results || [],
    })),
  slots: (id) => request(`availability/${id}`),
  packages: (id) => request(`packages/${id}`),
  book: (body) => request("bookings", { method: "POST", body: JSON.stringify(body) }),
  bookings: () =>
    request("bookings").then((data) => (Array.isArray(data) ? data : data.bookings || [])),
  acceptBooking: (id) => request(`bookings/${id}/accept`, { method: "POST" }),
  rejectBooking: (id) => request(`bookings/${id}/reject`, { method: "POST" }),
  addSlot: (body) => request("availability", { method: "POST", body: JSON.stringify(body) }),
  createPackage: (body) => request("packages", { method: "POST", body: JSON.stringify(body) }),
  sessions: () => request("sessions"),
  session: (id) => request(`sessions/${id}`),
  evaluation: (id) => request(`sessions/${id}/evaluation`),
  evaluate: (id, body) =>
    request(`sessions/${id}/evaluate`, { method: "POST", body: JSON.stringify(body) }),
  startSession: (id) => request(`sessions/${id}/start`, { method: "POST" }),
  endSession: (id) => request(`sessions/${id}/end`, { method: "POST" }),
  messages: (peer) => request(`messages/${peer}`),
  conversations: () => request("messages/conversations"),
  sendMessage: (body) => request("messages", { method: "POST", body: JSON.stringify(body) }),
  submissions: () => request("submissions"),
  submitChallenge: (formData) =>
    request("submissions", { method: "POST", body: formData, headers: {} }),
  submission: (id) => request(`submissions/${id}`),
  annotate: (id, body) =>
    request(`submissions/${id}/annotate`, { method: "POST", body: JSON.stringify(body) }),
  bookPackage: (packageId) =>
    request(`packages/${packageId}/book`, { method: "POST", body: JSON.stringify({}) }),
  recordings: (id) => request(`sessions/${id}/recordings`),
};
