import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Authenticator, useAuthenticator } from "@aws-amplify/ui-react";
import "@aws-amplify/ui-react/styles.css";
import { syncCognitoSession, logout, getToken } from "../auth";

export function CognitoPublicShell({ children }) {
  const { authStatus } = useAuthenticator((ctx) => [ctx.authStatus]);
  if (authStatus === "authenticated") return null;
  return <section className="signed-out-shell">{children}</section>;
}

export function CognitoSignedIn({ user, children }) {
  const [ready, setReady] = useState(false);
  const [syncError, setSyncError] = useState("");
  const nav = useNavigate();

  useEffect(() => {
    if (!user) return;
    let cancelled = false;
    const role = localStorage.getItem("hs_pending_role") || "candidate";
    syncCognitoSession(user, role)
      .then(() => {
        if (cancelled) return;
        setSyncError("");
        setReady(true);
        if (window.location.pathname === "/login") {
          nav("/dashboard", { replace: true });
        }
      })
      .catch((e) => {
        if (cancelled) return;
        console.error(e);
        setSyncError(e.message || "Profile sync failed");
        setReady(false);
      });
    return () => {
      cancelled = true;
    };
  }, [user, nav]);

  if (syncError) {
    return (
      <section className="layout">
        <p className="error">{syncError}</p>
        <p className="muted">Check VITE_API_URL and user-service, then sign out and try again.</p>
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
      </section>
    );
  }

  if (!ready || !getToken()) {
    return <p className="layout muted">Syncing profile…</p>;
  }

  return children;
}

export default function CognitoAuth({ publicHome, children }) {
  return (
    <section className="cognito-shell">
      <CognitoPublicShell>{publicHome}</CognitoPublicShell>
      <Authenticator loginMechanisms={["email"]} signUpAttributes={["email"]}>
        {({ user }) =>
          user ? <CognitoSignedIn user={user}>{children}</CognitoSignedIn> : null
        }
      </Authenticator>
    </section>
  );
}
