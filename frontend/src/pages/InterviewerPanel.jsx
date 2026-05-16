import { useState } from "react";
import { api } from "../api";

function defaultSlotTimes() {
  const start = new Date();
  start.setDate(start.getDate() + 1);
  start.setHours(10, 0, 0, 0);
  const end = new Date(start);
  end.setHours(11, 0, 0, 0);
  return { startLocal: toDatetimeLocal(start), endLocal: toDatetimeLocal(end) };
}

function toDatetimeLocal(d) {
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function fromDatetimeLocal(value) {
  if (!value) return null;
  const d = new Date(value);
  return Number.isNaN(d.getTime()) ? null : d;
}

/** Send local wall-clock time as ISO without UTC shift (matches backend fromisoformat). */
function toIsoLocal(datetimeLocal) {
  if (!datetimeLocal) return "";
  return datetimeLocal.length === 16 ? `${datetimeLocal}:00` : datetimeLocal;
}

function addHours(datetimeLocal, hours) {
  const d = fromDatetimeLocal(datetimeLocal);
  if (!d) return datetimeLocal;
  d.setHours(d.getHours() + hours);
  return toDatetimeLocal(d);
}

function formatPreview(datetimeLocal) {
  const d = fromDatetimeLocal(datetimeLocal);
  if (!d) return "—";
  return d.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}

export default function InterviewerPanel() {
  const defaults = defaultSlotTimes();
  const [startLocal, setStartLocal] = useState(defaults.startLocal);
  const [endLocal, setEndLocal] = useState(defaults.endLocal);
  const [pkg, setPkg] = useState({ name: "3-Session Bundle", sessions_count: 3, price_usd: 250 });
  const [msg, setMsg] = useState("");

  function onStartChange(value) {
    setStartLocal(value);
    const start = fromDatetimeLocal(value);
    const end = fromDatetimeLocal(endLocal);
    if (start && (!end || end <= start)) {
      setEndLocal(addHours(value, 1));
    }
  }

  function validateSlotTimes() {
    const start = fromDatetimeLocal(startLocal);
    const end = fromDatetimeLocal(endLocal);
    if (!start || !end) {
      return "Start and end times are required.";
    }
    if (end <= start) {
      return "End must be AFTER start. Example: start 11:00 AM, end 12:00 PM (noon) — not 12:00 AM (midnight).";
    }
    return null;
  }

  async function addSlot(e) {
    e.preventDefault();
    const err = validateSlotTimes();
    if (err) {
      setMsg(err);
      return;
    }
    try {
      await api.addSlot({
        start_time: toIsoLocal(startLocal),
        end_time: toIsoLocal(endLocal),
      });
      setMsg("Time slot published — candidates can book this on Search.");
      const nextStart = endLocal;
      setStartLocal(nextStart);
      setEndLocal(addHours(nextStart, 1));
    } catch (ex) {
      setMsg(ex.message);
    }
  }

  async function addPackage(e) {
    e.preventDefault();
    try {
      await api.createPackage(pkg);
      setMsg("Package created — candidates can book the bundle on Search.");
    } catch (ex) {
      setMsg(ex.message);
    }
  }

  const slotError = validateSlotTimes();

  return (
    <div className="layout">
      <h2>Interviewer panel</h2>
      <p className="muted">
        Add at least one <strong>time slot</strong> so candidates can use &quot;Book this time&quot;. Packages are optional.
      </p>
      {msg && <p className="badge">{msg}</p>}
      <div className="card">
        <h3>Publish availability</h3>
        <p className="muted" style={{ fontSize: "0.9rem" }}>
          Tip: 12:00 <strong>PM</strong> = noon. 12:00 <strong>AM</strong> = midnight (usually wrong for end time).
        </p>
        <form onSubmit={addSlot}>
          <label>Start</label>
          <input
            type="datetime-local"
            value={startLocal}
            onChange={(e) => onStartChange(e.target.value)}
          />
          <p className="muted" style={{ margin: "0.25rem 0 0.75rem", fontSize: "0.85rem" }}>
            {formatPreview(startLocal)}
          </p>
          <label>End (must be later than start)</label>
          <input
            type="datetime-local"
            value={endLocal}
            min={startLocal}
            onChange={(e) => setEndLocal(e.target.value)}
          />
          <p className="muted" style={{ margin: "0.25rem 0 0.75rem", fontSize: "0.85rem" }}>
            {formatPreview(endLocal)}
          </p>
          {slotError && startLocal && endLocal && (
            <p style={{ color: "#f87171", fontSize: "0.9rem" }}>{slotError}</p>
          )}
          <button className="btn" type="submit" disabled={!!slotError}>
            Add time slot
          </button>
        </form>
      </div>
      <div className="card">
        <h3>Bundled packages (optional)</h3>
        <form onSubmit={addPackage}>
          <label>Name</label>
          <input value={pkg.name} onChange={(e) => setPkg({ ...pkg, name: e.target.value })} />
          <label>Sessions</label>
          <input
            type="number"
            value={pkg.sessions_count}
            onChange={(e) => setPkg({ ...pkg, sessions_count: Number(e.target.value) })}
          />
          <label>Price USD</label>
          <input
            type="number"
            value={pkg.price_usd}
            onChange={(e) => setPkg({ ...pkg, price_usd: Number(e.target.value) })}
          />
          <button className="btn secondary" type="submit">
            Create package
          </button>
        </form>
      </div>
    </div>
  );
}
