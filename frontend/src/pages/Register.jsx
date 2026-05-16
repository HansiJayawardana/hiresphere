import { useState } from "react";
import { Link } from "react-router-dom";
import { registerLocal, logout, isCognitoEnabled } from "../auth";

export default function Register() {
  const [form, setForm] = useState({
    email: "",
    password: "",
    full_name: "",
    role: "candidate",
    domain: "Backend",
    hourly_rate: 100,
    experience_level: "Senior",
    interview_types: ["DSA"],
    specialization_badges: ["FAANG-Prep"],
  });
  const [error, setError] = useState("");

  function set(k, v) {
    setForm((f) => ({ ...f, [k]: v }));
    if (k === "role") localStorage.setItem("hs_pending_role", v);
  }

  async function submit(e) {
    e.preventDefault();
    setError("");
    try {
      logout();
      const body = {
        ...form,
        hourly_rate: Number(form.hourly_rate) || 0,
        specialization_badges: form.specialization_badges,
      };
      if (form.role === "candidate") {
        delete body.domain;
        delete body.hourly_rate;
        delete body.experience_level;
        delete body.interview_types;
        delete body.specialization_badges;
      }
      if (isCognitoEnabled()) {
        localStorage.setItem("hs_pending_role", form.role);
        window.location.href = "/";
        return;
      }
      await registerLocal(body);
      window.location.href = "/dashboard";
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="auth-box layout">
      <div className="card">
        <h2>Create account</h2>
        {isCognitoEnabled() && (
          <p className="muted">
            Submit your role here first, then use <strong>Cognito Sign up</strong> on the home page. Use the same email in Cognito as below if you entered one (optional for role-only step).
          </p>
        )}
        {form.role === "interviewer" && (
          <p className="muted">
            Interviewer accounts are auto-marked ✓ Verified. Use a <strong>new email</strong>.
          </p>
        )}
        {error && <p className="error">{error}</p>}
        <form onSubmit={submit}>
          <label>Full name</label>
          <input value={form.full_name} onChange={(e) => set("full_name", e.target.value)} required />
          <label>Email</label>
          <input value={form.email} onChange={(e) => set("email", e.target.value)} type="email" required />
          {!isCognitoEnabled() && (
            <>
              <label>Password</label>
              <input value={form.password} onChange={(e) => set("password", e.target.value)} type="password" required />
            </>
          )}
          <label>Role</label>
          <select value={form.role} onChange={(e) => set("role", e.target.value)}>
            <option value="candidate">Candidate</option>
            <option value="interviewer">Interviewer</option>
          </select>
          {form.role === "interviewer" && (
            <>
              <label>Domain</label>
              <select value={form.domain} onChange={(e) => set("domain", e.target.value)}>
                {["Backend", "Frontend", "DevOps", "AI/ML", "Mobile"].map((d) => (
                  <option key={d}>{d}</option>
                ))}
              </select>
              <label>Experience level</label>
              <select value={form.experience_level} onChange={(e) => set("experience_level", e.target.value)}>
                {["Senior", "Staff", "Principal"].map((d) => (
                  <option key={d}>{d}</option>
                ))}
              </select>
              <label>Hourly rate (USD)</label>
              <input type="number" value={form.hourly_rate} onChange={(e) => set("hourly_rate", e.target.value)} />
              <label>Badges (comma-separated)</label>
              <input
                value={form.specialization_badges.join(", ")}
                onChange={(e) =>
                  set(
                    "specialization_badges",
                    e.target.value.split(",").map((s) => s.trim()).filter(Boolean)
                  )
                }
              />
            </>
          )}
          <button className="btn" type="submit">
            Register
          </button>
        </form>
        <p className="muted" style={{ marginTop: "1rem" }}>
          Already have an account? <Link to="/login">Login</Link>
        </p>
      </div>
    </div>
  );
}
