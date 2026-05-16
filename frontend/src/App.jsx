import { useEffect, useState } from "react";
import { Routes, Route, Navigate, Link, useLocation } from "react-router-dom";
import { getToken, getUser, logout, isCognitoEnabled } from "./auth";
import Login from "./pages/Login";
import Register from "./pages/Register";
import Dashboard from "./pages/Dashboard";
import Search from "./pages/Search";
import Bookings from "./pages/Bookings";
import Submissions from "./pages/Submissions";
import History from "./pages/History";
import Messages from "./pages/Messages";
import LiveSession from "./pages/LiveSession";
import InterviewerPanel from "./pages/InterviewerPanel";
import CognitoAuth from "./pages/CognitoAuth";
import { Authenticator } from "@aws-amplify/ui-react";

function Nav() {
  const [, tick] = useState(0);
  const user = getUser();
  const loc = useLocation();

  useEffect(() => {
    const h = () => tick((n) => n + 1);
    window.addEventListener("hs-auth", h);
    return () => window.removeEventListener("hs-auth", h);
  }, []);

  if (!user && !getToken()) return null;
  const links =
    user?.role === "interviewer"
      ? [
          ["/dashboard", "Dashboard"],
          ["/interviewer", "My Panel"],
          ["/submissions", "Review submissions"],
          ["/bookings", "Bookings"],
          ["/history", "Sessions"],
          ["/messages", "Messages"],
        ]
      : [
          ["/dashboard", "Dashboard"],
          ["/search", "Find Interviewers"],
          ["/bookings", "Bookings"],
          ["/submissions", "Submissions"],
          ["/history", "Interview History"],
          ["/messages", "Messages"],
        ];
  return (
    <nav className="nav">
      <span className="brand">HireSphere</span>
      {links.map(([to, label]) => (
        <Link key={to} to={to} className={loc.pathname === to ? "active" : ""}>
          {label}
        </Link>
      ))}
      <span className="muted" style={{ marginLeft: "auto" }}>
        {user?.full_name} ({user?.role})
        {user?.is_verified ? " ✓ Verified" : ""}
      </span>
      <button
        className="link"
        type="button"
        onClick={async () => {
          await logout();
          window.location.replace(isCognitoEnabled() ? "/" : "/login");
        }}
      >
        Logout
      </button>
    </nav>
  );
}

function HomeLanding() {
  const [role, setRole] = useState(() => localStorage.getItem("hs_pending_role") || "candidate");
  function pick(r) {
    localStorage.setItem("hs_pending_role", r);
    setRole(r);
  }
  return (
    <div className="layout" style={{ maxWidth: 520, margin: "0 auto 1rem" }}>
      <div className="card">
        <h3 style={{ marginTop: 0 }}>Choose your role</h3>
        <p className="muted">Pick before sign-up or sign-in so interviewer tools (time slots) work.</p>
        <div style={{ display: "flex", gap: "0.75rem", flexWrap: "wrap" }}>
          {["candidate", "interviewer"].map((r) => (
            <button
              key={r}
              type="button"
              className={role === r ? "btn" : "btn secondary"}
              onClick={() => pick(r)}
            >
              {r === "candidate" ? "Candidate" : "Interviewer"}
            </button>
          ))}
        </div>
        <p className="muted" style={{ marginTop: "1rem" }}>
          Interviewer? <Link to="/register">Complete profile</Link> then use Cognito below.
        </p>
      </div>
    </div>
  );
}

function PrivateRoute({ children }) {
  if (getToken()) return children;
  return <Navigate to={isCognitoEnabled() ? "/" : "/login"} replace />;
}

function AppRoutes() {
  return (
    <>
      <Nav />
      <Routes>
        <Route
          path="/"
          element={
            getToken() ? (
              <Navigate to="/dashboard" replace />
            ) : isCognitoEnabled() ? (
              <HomeLanding />
            ) : (
              <Navigate to="/login" replace />
            )
          }
        />
        <Route path="/login" element={isCognitoEnabled() ? <Navigate to="/" replace /> : <Login />} />
        <Route path="/register" element={<Register />} />
        <Route path="/dashboard" element={<PrivateRoute><Dashboard /></PrivateRoute>} />
        <Route path="/search" element={<PrivateRoute><Search /></PrivateRoute>} />
        <Route path="/bookings" element={<PrivateRoute><Bookings /></PrivateRoute>} />
        <Route path="/submissions" element={<PrivateRoute><Submissions /></PrivateRoute>} />
        <Route path="/history" element={<PrivateRoute><History /></PrivateRoute>} />
        <Route path="/messages" element={<PrivateRoute><Messages /></PrivateRoute>} />
        <Route path="/session/:id" element={<PrivateRoute><LiveSession /></PrivateRoute>} />
        <Route path="/interviewer" element={<PrivateRoute><InterviewerPanel /></PrivateRoute>} />
      </Routes>
    </>
  );
}

export default function App() {
  if (isCognitoEnabled()) {
    return (
      <Authenticator.Provider>
        <CognitoAuth publicHome={<HomeLanding />}>
          <AppRoutes />
        </CognitoAuth>
      </Authenticator.Provider>
    );
  }
  return <AppRoutes />;
}
