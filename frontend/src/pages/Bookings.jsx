import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { getUser, setSession, getToken } from "../auth";

export default function Bookings() {
  const user = getUser();
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function load() {
    setLoading(true);
    setError("");
    try {
      if (getToken()) {
        const me = await api.me();
        setSession(getToken(), me);
      }
      const list = await api.bookings();
      setItems(Array.isArray(list) ? list : []);
    } catch (e) {
      setError(e.message || "Could not load bookings");
      setItems([]);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function accept(id) {
    await api.acceptBooking(id);
    load();
  }

  async function reject(id) {
    await api.rejectBooking(id);
    load();
  }

  const isInterviewer = (user?.role || "").toLowerCase() === "interviewer";

  return (
    <div className="layout">
      <h2>{isInterviewer ? "Booking requests" : "My bookings"}</h2>
      <p className="muted">
        {isInterviewer
          ? "Accept or reject candidate requests."
          : "Your interview requests — pending until the interviewer accepts."}
      </p>
      {loading && <p className="muted">Loading…</p>}
      {error && <p className="error">{error}</p>}
      {!loading && !error && items.length === 0 && (
        <div className="card">
          <p className="muted">No bookings yet.</p>
          {!isInterviewer && (
            <Link className="btn" to="/search">
              Find interviewers
            </Link>
          )}
        </div>
      )}
      {items.map((b) => (
        <div key={b.id} className="card">
          <div className="flex">
            <strong>{b.status}</strong>
            <span className="muted">${b.amount_usd} · {b.payment_status}</span>
          </div>
          {b.slot_start_time && (
            <p className="muted">
              Slot:{" "}
              {new Date(b.slot_start_time).toLocaleString(undefined, {
                dateStyle: "medium",
                timeStyle: "short",
              })}
            </p>
          )}
          <p className="muted">{b.notes || "Interview session"}</p>
          <p className="muted" style={{ fontSize: "0.85rem" }}>
            Booking ID: {b.id?.slice(0, 8)}…
          </p>
          {isInterviewer && b.status === "pending" && (
            <div className="flex">
              <button className="btn" type="button" onClick={() => accept(b.id)}>
                Accept
              </button>
              <button className="btn danger" type="button" onClick={() => reject(b.id)}>
                Reject
              </button>
            </div>
          )}
          {!isInterviewer && b.status === "pending" && (
            <p className="badge">Waiting for interviewer to accept</p>
          )}
          {!isInterviewer && b.status === "confirmed" && (
            <p className="badge">Confirmed — check Interview History</p>
          )}
        </div>
      ))}
    </div>
  );
}
