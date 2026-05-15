import { useEffect, useState } from "react";
import { api } from "../api";

export default function Search() {
  const [filters, setFilters] = useState({
    domain: "",
    interview_type: "",
    experience_level: "",
    min_rating: "",
    verified_only: "true",
  });
  const [list, setList] = useState([]);
  const [slots, setSlots] = useState({});
  const [packages, setPackages] = useState({});
  const [msg, setMsg] = useState("");

  async function load() {
    const q = Object.fromEntries(Object.entries(filters).filter(([, v]) => v !== ""));
    const data = await api.searchInterviewers(q);
    setList(data.interviewers || []);
  }

  useEffect(() => {
    load().catch(console.error);
  }, []);

  async function showSlots(id) {
    const [s, p] = await Promise.all([api.slots(id), api.packages(id)]);
    setSlots((prev) => ({ ...prev, [id]: s }));
    setPackages((prev) => ({ ...prev, [id]: p }));
  }

  async function book(slot, interviewer) {
    try {
      await api.book({ slot_id: slot.id, amount_usd: interviewer.hourly_rate || 75 });
      setMsg("Booking requested — awaiting interviewer approval.");
    } catch (e) {
      setMsg(e.message);
    }
  }

  async function bookPackage(pkg, interviewerId) {
    try {
      await api.bookPackage(pkg.id);
      setMsg(`Package "${pkg.name}" requested — awaiting approval.`);
    } catch (e) {
      setMsg(e.message);
    }
  }

  return (
    <div className="layout">
      <h2>Find interviewers</h2>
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
        <button className="btn" onClick={load}>
          Search
        </button>
      </div>
      {msg && <p className="badge">{msg}</p>}
      <div className="grid">
        {list.map((iv) => (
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
            <button className="btn secondary" onClick={() => showSlots(iv.id)}>
              View availability & packages
            </button>
            {(packages[iv.id] || []).map((pkg) => (
              <div key={pkg.id} className="flex" style={{ marginTop: ".5rem" }}>
                <span className="muted">
                  Package: {pkg.name} — {pkg.sessions_count} sessions — ${pkg.price_usd}
                </span>
                <button className="btn" onClick={() => bookPackage(pkg, iv.id)}>
                  Book package
                </button>
              </div>
            ))}
            {(slots[iv.id] || []).map((slot) => (
              <div key={slot.id} className="flex" style={{ marginTop: ".5rem" }}>
                <span className="muted">
                  {slot.start_time} — {slot.end_time}
                </span>
                <button className="btn" onClick={() => book(slot, iv)}>
                  Book slot
                </button>
              </div>
            ))}
          </div>
        ))}
      </div>
    </div>
  );
}

