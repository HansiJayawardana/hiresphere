import { useEffect, useState } from "react";
import { api } from "../api";

function asList(data) {
  if (Array.isArray(data)) return data;
  if (data?.slots) return data.slots;
  if (data?.packages) return data.packages;
  return [];
}

function formatSlotTime(iso) {
  if (!iso) return "";
  try {
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return iso;
    return d.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
  } catch {
    return iso;
  }
}

export default function Search() {
  const [filters, setFilters] = useState({
    domain: "",
    interview_type: "",
    experience_level: "",
    min_rating: "",
    verified_only: "false",
  });
  const [list, setList] = useState([]);
  const [searchError, setSearchError] = useState("");
  const [slots, setSlots] = useState({});
  const [packages, setPackages] = useState({});
  const [expanded, setExpanded] = useState({});
  const [loadingId, setLoadingId] = useState(null);
  const [bookingSlotId, setBookingSlotId] = useState(null);
  const [msg, setMsg] = useState("");

  async function load() {
    setSearchError("");
    try {
      const q = Object.fromEntries(
        Object.entries(filters).filter(([, v]) => v !== "" && v !== "false")
      );
      if (filters.verified_only === "true") q.verified_only = "true";
      q.per_page = "50";
      const data = await api.searchInterviewers(q);
      setList(data.interviewers || []);
      if (!(data.interviewers || []).length) {
        setSearchError(
          "No interviewers found. Interviewer must sign in once (role: Interviewer), add time slots in My Panel, then search again with “Verified only” unchecked."
        );
      }
    } catch (e) {
      setSearchError(e.message || "Search failed — is the backend running?");
      setList([]);
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function showSlots(id) {
    setLoadingId(id);
    setMsg("");
    try {
      const [s, p] = await Promise.all([api.slots(id), api.packages(id)]);
      setSlots((prev) => ({ ...prev, [id]: asList(s) }));
      setPackages((prev) => ({ ...prev, [id]: asList(p) }));
      setExpanded((prev) => ({ ...prev, [id]: true }));
    } catch (e) {
      setMsg(e.message || "Could not load availability");
    } finally {
      setLoadingId(null);
    }
  }

  async function book(slot, interviewer) {
    setBookingSlotId(slot.id);
    setMsg("");
    try {
      await api.book({
        slot_id: slot.id,
        amount_usd: Number(interviewer.hourly_rate) || 75,
      });
      setMsg("✓ Booked! Go to Bookings — status: pending until interviewer accepts.");
      await showSlots(interviewer.id);
    } catch (e) {
      const text = e.message || "Booking failed";
      if (text.includes("pending booking") || text.includes("already requested")) {
        setMsg("You already booked this slot — open Bookings (top menu).");
      } else {
        setMsg(text);
      }
    } finally {
      setBookingSlotId(null);
    }
  }

  async function bookPackage(pkg) {
    try {
      await api.bookPackage(pkg.id);
      setMsg(`Package "${pkg.name}" booked — awaiting approval. Check Bookings.`);
    } catch (e) {
      setMsg(e.message);
    }
  }

  return (
    <div className="layout">
      <h2>Find interviewers</h2>
      <p className="muted">
        Click <strong>See times &amp; book</strong> for one session at a chosen time, or <strong>Book package</strong> for a bundle.
      </p>
      <div className="card flex">
        <select value={filters.domain} onChange={(e) => setFilters({ ...filters, domain: e.target.value })}>
          <option value="">All domains</option>
          {["Backend", "Frontend", "DevOps", "AI/ML", "Mobile"].map((d) => (
            <option key={d}>{d}</option>
          ))}
        </select>
        <select
          value={filters.interview_type}
          onChange={(e) => setFilters({ ...filters, interview_type: e.target.value })}
        >
          <option value="">All types</option>
          {["DSA", "System Design", "Behavioral"].map((d) => (
            <option key={d}>{d}</option>
          ))}
        </select>
        <select
          value={filters.experience_level}
          onChange={(e) => setFilters({ ...filters, experience_level: e.target.value })}
        >
          <option value="">All levels</option>
          {["Senior", "Staff", "Principal"].map((d) => (
            <option key={d}>{d}</option>
          ))}
        </select>
        <input
          type="number"
          min="0"
          max="5"
          step="0.5"
          placeholder="Min rating"
          value={filters.min_rating}
          onChange={(e) => setFilters({ ...filters, min_rating: e.target.value })}
          style={{ width: 120, marginBottom: 0 }}
        />
        <label className="flex" style={{ alignItems: "center", gap: 4 }}>
          <input
            type="checkbox"
            checked={filters.verified_only === "true"}
            onChange={(e) => setFilters({ ...filters, verified_only: e.target.checked ? "true" : "false" })}
          />
          Verified only
        </label>
        <button className="btn" type="button" onClick={load}>
          Search
        </button>
      </div>
      {msg && <p className="badge">{msg}</p>}
      {searchError && <p className="error">{searchError}</p>}
      <div className="grid">
        {list.map((iv) => {
          const ivSlots = slots[iv.id] || [];
          const ivPkgs = packages[iv.id] || [];
          const open = expanded[iv.id];

          return (
            <div key={iv.id} className="card">
              <h3>
                {iv.full_name}{" "}
                {iv.is_verified && <span className="badge">✓ Verified</span>}
              </h3>
              <p className="muted">
                {iv.domain} · {iv.experience_level} · ${iv.hourly_rate}/hr · ★ {iv.rating}
              </p>
              {(iv.specialization_badges || []).map((b) => (
                <span key={b} className="tag">
                  {b}
                </span>
              ))}
              <button
                className="btn"
                type="button"
                disabled={loadingId === iv.id}
                onClick={() => showSlots(iv.id)}
                style={{ marginTop: "0.75rem" }}
              >
                {loadingId === iv.id ? "Loading…" : open ? "Refresh times" : "See times & book"}
              </button>

              {open && (
                <div style={{ marginTop: "1rem" }}>
                  <h4 style={{ marginBottom: "0.5rem" }}>1. Book a time slot (single session)</h4>
                  {ivSlots.length === 0 ? (
                    <p className="muted">
                      No open time slots. Interviewer must add availability in Interviewer panel, or use a package below.
                    </p>
                  ) : (
                    ivSlots.map((slot) => (
                      <div key={slot.id} className="flex" style={{ marginTop: "0.5rem", gap: "0.75rem", flexWrap: "wrap" }}>
                        <span className="muted">
                          {formatSlotTime(slot.start_time)} — {formatSlotTime(slot.end_time)}
                        </span>
                        {slot.pending_by_you ? (
                          <span className="badge">✓ You requested — see Bookings (pending)</span>
                        ) : slot.pending_booking_id ? (
                          <span className="muted">Another candidate requested this time</span>
                        ) : (
                          <button
                            className="btn"
                            type="button"
                            disabled={bookingSlotId === slot.id}
                            onClick={() => book(slot, iv)}
                          >
                            {bookingSlotId === slot.id ? "Booking…" : "Book this time"}
                          </button>
                        )}
                      </div>
                    ))
                  )}

                  <h4 style={{ margin: "1rem 0 0.5rem" }}>2. Or book a package (bundle)</h4>
                  {ivPkgs.length === 0 ? (
                    <p className="muted">No packages offered.</p>
                  ) : (
                    ivPkgs.map((pkg) => (
                      <div key={pkg.id} className="flex" style={{ marginTop: "0.5rem", gap: "0.75rem", flexWrap: "wrap" }}>
                        <span className="muted">
                          {pkg.name} — {pkg.sessions_count} sessions — ${pkg.price_usd}
                        </span>
                        <button className="btn secondary" type="button" onClick={() => bookPackage(pkg)}>
                          Book package
                        </button>
                      </div>
                    ))
                  )}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
