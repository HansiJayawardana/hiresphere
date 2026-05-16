import { useEffect, useState, useRef } from "react";
import { api } from "../api";
import { getUser } from "../auth";

const FILE_TYPES = [".py", ".js", ".ts", ".java", ".sql", ".zip", ".pdf", ".txt", ".md"];

function statusClass(status) {
  const s = (status || "submitted").toLowerCase();
  if (s.includes("review")) return "reviewed";
  return "submitted";
}

export default function Submissions() {
  const user = getUser();
  const isInterviewer = user?.role === "interviewer";
  const [items, setItems] = useState([]);
  const [title, setTitle] = useState("");
  const [github, setGithub] = useState("");
  const [file, setFile] = useState(null);
  const [mode, setMode] = useState("file");
  const [dragOver, setDragOver] = useState(false);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [annotateId, setAnnotateId] = useState(null);
  const [comment, setComment] = useState("");
  const [lineRef, setLineRef] = useState("");
  const fileInputRef = useRef(null);

  async function load() {
    setLoading(true);
    setError("");
    try {
      const list = await api.submissions();
      setItems(Array.isArray(list) ? list : []);
    } catch (e) {
      setError(e.message || "Could not load submissions");
      setItems([]);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  function pickFile(f) {
    if (!f) return;
    setFile(f);
    setError("");
  }

  function onFileInput(e) {
    pickFile(e.target.files?.[0] || null);
  }

  function onDrop(e) {
    e.preventDefault();
    setDragOver(false);
    pickFile(e.dataTransfer.files?.[0] || null);
  }

  async function submit(e) {
    e.preventDefault();
    setError("");
    setSuccess("");
    if (!github.trim() && !file) {
      setError("Add a GitHub link or choose a file to upload.");
      return;
    }
    setSubmitting(true);
    try {
      const fd = new FormData();
      fd.append("challenge_title", title.trim());
      if (github.trim()) fd.append("github_url", github.trim());
      if (file) fd.append("file", file);
      await api.submitChallenge(fd);
      setTitle("");
      setGithub("");
      setFile(null);
      if (fileInputRef.current) fileInputRef.current.value = "";
      setSuccess("Submission uploaded successfully.");
      await load();
    } catch (err) {
      setError(err.message || "Submit failed");
    } finally {
      setSubmitting(false);
    }
  }

  async function saveAnnotation(id) {
    if (!comment.trim()) return;
    setError("");
    try {
      await api.annotate(id, { comment: comment.trim(), line_ref: lineRef.trim() });
      setAnnotateId(null);
      setComment("");
      setLineRef("");
      await load();
    } catch (err) {
      setError(err.message || "Could not save annotation");
    }
  }

  const canSubmit = title.trim() && (github.trim() || file) && !submitting;

  return (
    <div className="layout">
      <header className="page-header">
        <h2>{isInterviewer ? "Review submissions" : "Coding challenge submissions"}</h2>
        <p>
          {isInterviewer
            ? "Review candidate code, add line comments, and track submission status."
            : "Submit your solution via GitHub or file upload (max 10 MB)."}
        </p>
      </header>

      {error && <div className="alert alert-error">{error}</div>}
      {success && <div className="alert alert-success">{success}</div>}

      {!isInterviewer && (
        <div className="card submit-card">
          <div className="submit-tabs" role="tablist">
            <button
              type="button"
              className={`submit-tab ${mode === "file" ? "active" : ""}`}
              onClick={() => setMode("file")}
            >
              Upload file
            </button>
            <button
              type="button"
              className={`submit-tab ${mode === "github" ? "active" : ""}`}
              onClick={() => setMode("github")}
            >
              GitHub link
            </button>
          </div>

          <form className="submit-card-inner" onSubmit={submit}>
            <div className="form-row">
              <label htmlFor="challenge-title">Challenge title</label>
              <input
                id="challenge-title"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g. Binary search implementation"
                required
              />
            </div>

            {mode === "github" ? (
              <>
                <div className="form-row" style={{ marginTop: "1rem" }}>
                  <label htmlFor="github-url">Repository URL</label>
                  <input
                    id="github-url"
                    type="url"
                    value={github}
                    onChange={(e) => setGithub(e.target.value)}
                    placeholder="https://github.com/username/repo"
                  />
                </div>
                <p className="form-hint">Public repo link to your solution.</p>
              </>
            ) : (
              <>
                <p className="form-hint" style={{ marginTop: "1rem" }}>
                  Supported: code, archives, documents — up to 10 MB.
                </p>
                <div className="file-chips">
                  {FILE_TYPES.map((ext) => (
                    <span key={ext} className="file-chip">
                      {ext}
                    </span>
                  ))}
                  <span className="file-chip">+ more</span>
                </div>

                <div
                  className={`file-drop ${file ? "has-file" : ""} ${dragOver ? "drag-over" : ""}`}
                  onDragOver={(e) => {
                    e.preventDefault();
                    setDragOver(true);
                  }}
                  onDragLeave={() => setDragOver(false)}
                  onDrop={onDrop}
                  onClick={() => fileInputRef.current?.click()}
                  onKeyDown={(e) => e.key === "Enter" && fileInputRef.current?.click()}
                  role="button"
                  tabIndex={0}
                >
                  <input
                    ref={fileInputRef}
                    type="file"
                    accept=".py,.js,.ts,.jsx,.tsx,.java,.cpp,.c,.h,.cs,.go,.rs,.rb,.php,.sql,.txt,.md,.json,.zip,.pdf"
                    onChange={onFileInput}
                    tabIndex={-1}
                  />
                  <div className="file-drop-icon" aria-hidden>
                    {file ? "✓" : "↑"}
                  </div>
                  <p className="file-drop-title">{file ? "File ready" : "Drop file here"}</p>
                  <p className="file-drop-sub">{file ? "Click to replace" : "or click to browse"}</p>
                  {file && <span className="file-name-badge">{file.name}</span>}
                </div>

                <div className="form-row">
                  <label htmlFor="github-optional">GitHub URL (optional)</label>
                  <input
                    id="github-optional"
                    type="url"
                    value={github}
                    onChange={(e) => setGithub(e.target.value)}
                    placeholder="https://github.com/..."
                  />
                </div>
              </>
            )}

            <div className="form-actions">
              <button className="btn" type="submit" disabled={!canSubmit}>
                {submitting && <span className="spinner-inline" />}
                {submitting ? "Submitting…" : "Submit solution"}
              </button>
              {file && (
                <button
                  className="btn secondary"
                  type="button"
                  onClick={() => {
                    setFile(null);
                    if (fileInputRef.current) fileInputRef.current.value = "";
                  }}
                >
                  Clear file
                </button>
              )}
            </div>
          </form>
        </div>
      )}

      <h3 style={{ fontSize: "1.1rem", margin: "1.5rem 0 0.75rem", fontWeight: 600 }}>
        {isInterviewer ? "All submissions" : "Your submissions"}
        {!loading && items.length > 0 && (
          <span className="muted" style={{ fontWeight: 400, fontSize: "0.9rem" }}>
            {" "}
            ({items.length})
          </span>
        )}
      </h3>

      {loading && <p className="muted">Loading…</p>}

      {!loading && items.length === 0 && (
        <div className="card empty-state">
          <p style={{ fontSize: "1.5rem", marginBottom: "0.5rem" }}>No submissions yet</p>
          <p>
            {isInterviewer
              ? "Candidates will appear here after they submit challenges."
              : "Use the form above to submit your first challenge."}
          </p>
        </div>
      )}

      <div className="submission-list">
        {items.map((s) => (
          <article key={s.id} className="card submission-card">
            <div className="submission-card-header">
              <strong>{s.challenge_title}</strong>
              <span className={`status-pill ${statusClass(s.status)}`}>{s.status || "submitted"}</span>
            </div>

            <div className="submission-meta">
              {s.github_url ? (
                <a href={s.github_url} target="_blank" rel="noreferrer">
                  GitHub →
                </a>
              ) : null}
              {s.file_name ? <span>📎 {s.file_name}</span> : null}
              {!s.github_url && !s.file_name && <span>No attachment</span>}
              {s.created_at && <span>{new Date(s.created_at).toLocaleString()}</span>}
            </div>

            {(s.annotations || []).map((a) => (
              <div key={a.id} className="annotation-block">
                <strong>Interviewer note{a.line_ref ? ` · ${a.line_ref}` : ""}</strong>
                <p style={{ margin: "0.35rem 0 0", color: "var(--text)" }}>{a.comment}</p>
              </div>
            ))}

            {isInterviewer && (
              <div className="flex" style={{ marginTop: "0.25rem" }}>
                {annotateId === s.id ? (
                  <div style={{ width: "100%" }}>
                    <label>Feedback</label>
                    <textarea
                      value={comment}
                      onChange={(e) => setComment(e.target.value)}
                      placeholder="Explain what to improve…"
                      rows={3}
                    />
                    <label>Line reference (optional)</label>
                    <input
                      value={lineRef}
                      onChange={(e) => setLineRef(e.target.value)}
                      placeholder="e.g. line 42"
                    />
                    <div className="form-actions" style={{ marginTop: "0.5rem" }}>
                      <button className="btn" type="button" onClick={() => saveAnnotation(s.id)}>
                        Save feedback
                      </button>
                      <button className="btn secondary" type="button" onClick={() => setAnnotateId(null)}>
                        Cancel
                      </button>
                    </div>
                  </div>
                ) : (
                  <button className="btn secondary" type="button" onClick={() => setAnnotateId(s.id)}>
                    Add feedback
                  </button>
                )}
              </div>
            )}
          </article>
        ))}
      </div>
    </div>
  );
}
