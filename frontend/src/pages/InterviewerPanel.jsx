import { useState } from "react";
import { api } from "../api";

export default function InterviewerPanel() {
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [pkg, setPkg] = useState({ name: "3-Session Bundle", sessions_count: 3, price_usd: 250 });
  const [msg, setMsg] = useState("");

  async function addSlot(e) {
    e.preventDefault();
    await api.addSlot({ start_time: start, end_time: end });
    setMsg("Slot published.");
  }

  async function addPackage(e) {
    e.preventDefault();
    await api.createPackage(pkg);
    setMsg("Package created.");
  }

  return (
    <div className="layout">
      <h2>Interviewer panel</h2>
      {msg && <p className="badge">{msg}</p>}
      <div className="card">
        <h3>Publish availability</h3>
        <form onSubmit={addSlot}>
          <label>Start (ISO)</label>
          <input value={start} onChange={(e) => setStart(e.target.value)} placeholder="2026-05-20T10:00:00" />
          <label>End (ISO)</label>
          <input value={end} onChange={(e) => setEnd(e.target.value)} placeholder="2026-05-20T11:00:00" />
          <button className="btn" type="submit">
            Add slot
          </button>
        </form>
      </div>
      <div className="card">
        <h3>Bundled packages</h3>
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
          <button className="btn" type="submit">
            Create package
          </button>
        </form>
      </div>
    </div>
  );
}
