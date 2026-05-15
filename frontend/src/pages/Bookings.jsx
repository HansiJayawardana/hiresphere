import { useEffect, useState } from "react";
import { api } from "../api";
import { getUser } from "../auth";

export default function Bookings() {
  const user = getUser();
  const [items, setItems] = useState([]);

  async function load() {
    setItems(await api.bookings());
  }

  useEffect(() => {
    load().catch(console.error);
  }, []);

  async function accept(id) {
    await api.acceptBooking(id);
    load();
  }

  async function reject(id) {
    await api.rejectBooking(id);
    load();
  }

  return (
    <div className="layout">
      <h2>Bookings</h2>
      {items.map((b) => (
        <div key={b.id} className="card">
          <div className="flex">
            <strong>{b.status}</strong>
            <span className="muted">${b.amount_usd} · {b.payment_status}</span>
          </div>
          <p className="muted">{b.notes || "—"}</p>
          {user.role === "interviewer" && b.status === "pending" && (
            <div className="flex">
              <button className="btn" onClick={() => accept(b.id)}>
                Accept
              </button>
              <button className="btn danger" onClick={() => reject(b.id)}>
                Reject
              </button>
            </div>
          )}
        </div>
      ))}
    </div>
  );
}
