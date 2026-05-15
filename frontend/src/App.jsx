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
      <button className="link" onClick={() => { logout(); window.location.href = "/login"; }}>
        Logout
      </button>
    </nav>
  );
}

function PrivateRoute({ children }) {
  return getToken() ? children : <Navigate to="/login" replace />;
}

function AppRoutes() {
  return (
    <>
      <Nav />
      <Routes>
        <Route path="/" element={<Navigate to={getToken() ? "/dashboard" : "/login"} />} />
        <Route path="/login" element={<Login />} />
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
      <CognitoAuth>
        <AppRoutes />
      </CognitoAuth>
    );
  }
  return <AppRoutes />;
}
