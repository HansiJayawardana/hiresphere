import { useEffect, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { Authenticator } from "@aws-amplify/ui-react";
import "@aws-amplify/ui-react/styles.css";
import { syncCognitoSession, logout } from "../auth";
import Register from "./Register";

export default function CognitoAuth({ children }) {
  const [ready, setReady] = useState(false);
  const [syncError, setSyncError] = useState("");
  const location = useLocation();

  return (
    <Authenticator loginMechanisms={["email"]} signUpAttributes={["email"]}>
      {({ user }) => (
        <CognitoGate
          user={user}
          location={location}
          ready={ready}
          setReady={setReady}
          syncError={syncError}
          setSyncError={setSyncError}
        >
          {children}
        </CognitoGate>
      )}
    </Authenticator>
  );
}

function CognitoGate({ user, location, ready, setReady, syncError, setSyncError, children }) {
  useEffect(() => {
    if (!user) {
      setReady(false);
      setSyncError("");
    }
  }, [user, setReady, setSyncError]);

  if (!user) {
    if (location.pathname === "/register") {
      return <Register />;
    }
    // Must not return null — Amplify Authenticator leaves a blank page when children are empty.
    return children;
  }

  return (
    <CognitoBridge user={user} onReady={() => setReady(true)} onError={setSyncError}>
      {syncError ? (
        <div className="layout">
          <p className="error">{syncError}</p>
          <p className="muted">Check Amplify VITE_API_URL and EKS user-service, then sign out and try again.</p>
          <button
            type="button"
            className="btn secondary"
            onClick={async () => {
              await logout();
              window.location.replace("/");
            }}
          >
            Sign out &amp; retry
          </button>
        </div>
      ) : ready ? (
        children
      ) : (
        <div className="layout muted">Syncing profile…</div>
      )}
    </CognitoBridge>
  );
}

function CognitoBridge({ user, children, onReady, onError }) {
  const nav = useNavigate();

  useEffect(() => {
    if (!user) return;
    const role = localStorage.getItem("hs_pending_role") || "candidate";
    syncCognitoSession(user, role)
      .then(() => {
        onError("");
        onReady();
        if (window.location.pathname === "/login") {
          nav("/dashboard", { replace: true });
        }
      })
      .catch((e) => {
        console.error(e);
        onError(e.message || "Profile sync failed");
      });
  }, [user, onReady, onError, nav]);

  return null;
}

