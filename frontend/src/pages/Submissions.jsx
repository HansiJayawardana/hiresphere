import { useEffect, useState } from "react";
import { api } from "../api";
import { getUser } from "../auth";

export default function Submissions() {
  const user = getUser();
  const isInterviewer = user?.role === "interviewer";
  const [items, setItems] = useState([]);
  const [title, setTitle] = useState("");
  const [github, setGithub] = useState("");
  const [file, setFile] = useState(null);
  const [annotateId, setAnnotateId] = useState(null);
  const [comment, setComment] = useState("");
  const [lineRef, setLineRef] = useState("");

  async function load() {
    setItems(await api.submissions());
  }

  useEffect(() => {
    load().catch(console.error);
  }, []);

  async function submit(e) {
    e.preventDefault();
    const fd = new FormData();
    fd.append("challenge_title", title);
    if (github) fd.append("github_url", github);
    if (file) fd.append("file", file);
    await api.submitChallenge(fd);
    setTitle("");
    setGithub("");
    setFile(null);
    load();
  }

  async function saveAnnotation(id) {
    await api.annotate(id, { comment, line_ref: lineRef });
    setAnnotateId(null);
    setComment("");
    setLineRef("");
    load();
  }

  return (
    <div className="layout">
      <h2>{isInterviewer ? "Review submissions" : "Coding challenge submissions"}</h2>
      {!isInterviewer && (
        <div className="card">
          <form onSubmit={submit}>
            <label>Challenge title</label>
            <input value={title} onChange={(e) => setTitle(e.target.value)} required />
            <label>GitHub URL (optional)</label>
            <input value={github} onChange={(e) => setGithub(e.target.value)} placeholder="https://github.com/..." />
            <label>Or upload file</label>
            <input type="file" onChange={(e) => setFile(e.target.files?.[0] || null)} />
            <button className="btn" type="submit">
              Submit
            </button>
          </form>
        </div>
      )}
      {items.map((s) => (
        <div key={s.id} className="card">
          <strong>{s.challenge_title}</strong>
          <p className="muted">
            {s.github_url || s.file_name || "—"} · {s.status}
          </p>
          {(s.annotations || []).map((a) => (
            <p key={a.id} className="muted">
              Annotation{a.line_ref ? ` (${a.line_ref})` : ""}: {a.comment}
            </p>
          ))}
          {isInterviewer && (
            <>
              {annotateId === s.id ? (
                <div style={{ marginTop: "1rem" }}>
                  <label>Comment</label>
                  <textarea value={comment} onChange={(e) => setComment(e.target.value)} />
                  <label>Line ref (optional)</label>
                  <input value={lineRef} onChange={(e) => setLineRef(e.target.value)} placeholder="e.g. line 42" />
                  <button className="btn" type="button" onClick={() => saveAnnotation(s.id)}>
                    Save annotation
                  </button>
                  <button className="btn secondary" type="button" onClick={() => setAnnotateId(null)}>
                    Cancel
                  </button>
                </div>
              ) : (
                <button className="btn secondary" onClick={() => setAnnotateId(s.id)}>
                  Annotate
                </button>
              )}
            </>
          )}
        </div>
      ))}
    </div>
  );
}
