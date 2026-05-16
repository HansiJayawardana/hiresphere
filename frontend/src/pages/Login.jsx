import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { loginLocal, logout, isCognitoEnabled } from "../auth";

export default function Login() {
  const nav = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");

  async function submit(e) {
    e.preventDefault();
    setError("");
    try {
      await loginLocal(email, password);
      nav("/dashboard");
    } catch (err) {
      setError(err.message);
    }
  }

  if (isCognitoEnabled()) {
    return (
      <div className="auth-box layout">
        <div className="card">
          <h2>Sign in to HireSphere</h2>
          <p className="muted">
            This build uses <strong>Amazon Cognito</strong> for passwords. Use the Amplify sign-in / sign-up UI when you are logged out (home page).
            Do not use API email/password here — it only applies to API-registered accounts when Cognito env vars are disabled.
          </p>
          <p className="muted">
            If you see broken navigation or stale errors, clear the browser session and reload.
          </p>
          {error && <p className="error">{error}</p>}
          <button
            type="button"
            className="btn"
            onClick={async () => {
              await logout();
              window.location.replace("/");
            }}
          >
            Clear session &amp; reload home
          </button>
          <p className="muted" style={{ marginTop: "1rem" }}>
            Choose role first: <Link to="/register">Register</Link>
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="auth-box layout">
      <div className="card">
        <h2>Sign in to HireSphere</h2>
        <p className="muted">Sign in with email and password (API Gateway).</p>
        {error && <p className="error">{error}</p>}
        <form onSubmit={submit}>
          <label>Email</label>
          <input value={email} onChange={(e) => setEmail(e.target.value)} type="email" required />
          <label>Password</label>
          <input value={password} onChange={(e) => setPassword(e.target.value)} type="password" required />
          <button className="btn" type="submit">
            Login
          </button>
        </form>
        <p className="muted" style={{ marginTop: "1rem" }}>
          No account? <Link to="/register">Register</Link>
        </p>
      </div>
    </div>
  );
}
