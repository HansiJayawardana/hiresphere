import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { loginLocal, isCognitoEnabled } from "../auth";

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

  return (
    <div className="auth-box layout">
      <div className="card">
        <h2>Sign in to HireSphere</h2>
        <p className="muted">
          {isCognitoEnabled()
            ? "Local API auth (set VITE_COGNITO_* for Cognito in production via Amplify)."
            : "Development login via API Gateway."}
        </p>
        {error && <p className="error">{error}</p>}
        <form onSubmit={submit}>
          <label>Email</label>
          <input value={email} onChange={(e) => setEmail(e.target.value)} type="email" required />
          <label>Password</label>
          <input value={password} onChange={(e) => setPassword(e.target.value)} type="password" required />
          <button className="btn" type="submit">Login</button>
        </form>
        <p className="muted" style={{ marginTop: "1rem" }}>
          No account? <Link to="/register">Register</Link>
        </p>
      </div>
    </div>
  );
}
