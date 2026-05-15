import { Link } from "react-router-dom";
import { getUser } from "../auth";

export default function Dashboard() {
  const user = getUser();
  return (
    <div className="layout">
      <div className="hero">
        <h1>Welcome, {user?.full_name}</h1>
        <p className="muted">Cloud-native mock interview platform — SE6020 HireSphere</p>
      </div>
      <div className="grid">
        {user?.role === "candidate" ? (
          <>
            <div className="card">
              <h3>Find interviewers</h3>
              <p className="muted">Filter by domain, type, level, ratings.</p>
              <Link className="btn" to="/search">Search</Link>
            </div>
            <div className="card">
              <h3>My bookings</h3>
              <Link className="btn secondary" to="/bookings">View</Link>
            </div>
            <div className="card">
              <h3>Submit challenge</h3>
              <Link className="btn secondary" to="/submissions">Upload</Link>
            </div>
          </>
        ) : (
          <>
            <div className="card">
              <h3>Interviewer panel</h3>
              <Link className="btn" to="/interviewer">Manage slots & packages</Link>
            </div>
            <div className="card">
              <h3>Pending bookings</h3>
              <Link className="btn secondary" to="/bookings">Review</Link>
            </div>
          </>
        )}
        <div className="card">
          <h3>Interview history</h3>
          <Link className="btn secondary" to="/history">Sessions & evaluations</Link>
        </div>
        <div className="card">
          <h3>Messages</h3>
          <Link className="btn secondary" to="/messages">Open inbox</Link>
        </div>
      </div>
    </div>
  );
}
