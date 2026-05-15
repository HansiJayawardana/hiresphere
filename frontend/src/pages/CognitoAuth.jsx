import { useEffect, useState } from "react";
import { Authenticator } from "@aws-amplify/ui-react";
import "@aws-amplify/ui-react/styles.css";
import { syncCognitoSession } from "../auth";

export default function CognitoAuth({ children }) {
  const [ready, setReady] = useState(false);

  return (
    <Authenticator loginMechanisms={["email"]} signUpAttributes={["email"]}>
      {({ user }) => (
        <CognitoBridge user={user} onReady={() => setReady(true)}>
          {ready ? children : <div className="layout muted">Syncing profile…</div>}
        </CognitoBridge>
      )}
    </Authenticator>
  );
}

function CognitoBridge({ user, children, onReady }) {
  useEffect(() => {
    if (!user) return;
    const role = localStorage.getItem("hs_pending_role") || "candidate";
    syncCognitoSession(user, role)
      .then(() => onReady())
      .catch((e) => {
        console.error(e);
        onReady();
      });
  }, [user, onReady]);

  if (!user) return null;
  return children;
}
