import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { getUser } from "../auth";

export default function History() {
  const user = getUser();
  const [sessions, setSessions] = useState([]);

  useEffect(() => {
    api.sessions().then(setSessions).catch(console.error);
  }, []);

  return (
    <div className="layout">
      <h2>Interview history</h2>
      {sessions.map((s) => (
        <SessionCard key={s.id} session={s} role={user.role} />
      ))}
    </div>
  );
}

function SessionCard({ session, role }) {
  const [ev, setEv] = useState(null);
  const [recs, setRecs] = useState([]);

  useEffect(() => {
    api.evaluation(session.id).then(setEv).catch(() => setEv(null));
    api.recordings(session.id).then(setRecs).catch(() => setRecs([]));
  }, [session.id]);

  return (
    <div className="card">
      <div className="flex">
        <strong>{session.status}</strong>
        <span className="muted">{session.scheduled_at || session.created_at}</span>
        {(session.status === "scheduled" || session.status === "live") && (
          <Link className="btn" to={`/session/${session.id}`}>
            {session.status === "live" ? "Join live" : "Open room"}
          </Link>
        )}
      </div>
      {ev && (
        <div>
          <p>
            Score: {ev.score}/5 — {ev.feedback}
          </p>
          {ev.strengths && <p className="muted">Strengths: {ev.strengths}</p>}
          {ev.improvements && <p className="muted">Improve: {ev.improvements}</p>}
        </div>
      )}
      {recs.length > 0 && (
        <p className="muted">Recordings: {recs.map((r) => r.storage_url).join(", ")}</p>
      )}
      {role === "interviewer" && session.status === "completed" && !ev && (
        <EvaluateForm sessionId={session.id} onDone={() => api.evaluation(session.id).then(setEv)} />
      )}
    </div>
  );
}

function EvaluateForm({ sessionId, onDone }) {
  const [score, setScore] = useState(4);
  const [feedback, setFeedback] = useState("");
  const [strengths, setStrengths] = useState("");
  const [improvements, setImprovements] = useState("");

  async function submit(e) {
    e.preventDefault();
    await api.evaluate(sessionId, { score: Number(score), feedback, strengths, improvements });
    onDone();
  }

  return (
    <form onSubmit={submit} style={{ marginTop: "1rem" }}>
      <label>Score (1-5)</label>
      <input type="number" min={1} max={5} value={score} onChange={(e) => setScore(e.target.value)} />
      <label>Feedback</label>
      <textarea value={feedback} onChange={(e) => setFeedback(e.target.value)} />
      <label>Strengths</label>
      <input value={strengths} onChange={(e) => setStrengths(e.target.value)} />
      <label>Areas to improve</label>
      <input value={improvements} onChange={(e) => setImprovements(e.target.value)} />
      <button className="btn" type="submit">
        Submit evaluation
      </button>
    </form>
  );
}
