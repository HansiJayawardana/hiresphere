import { useEffect, useState } from "react";
import { api } from "../api";

export default function Messages() {
  const [convs, setConvs] = useState([]);
  const [peer, setPeer] = useState("");
  const [thread, setThread] = useState([]);
  const [text, setText] = useState("");

  useEffect(() => {
    api.conversations().then(setConvs).catch(console.error);
  }, []);

  async function openChat(peerId) {
    setPeer(peerId);
    setThread(await api.messages(peerId));
  }

  async function send(e) {
    e.preventDefault();
    if (!peer || !text.trim()) return;
    await api.sendMessage({ recipient_id: peer, content: text });
    setText("");
    openChat(peer);
  }

  return (
    <div className="layout">
      <h2>Messages</h2>
      <div className="grid" style={{ gridTemplateColumns: "240px 1fr" }}>
        <div className="card">
          <h4>Conversations</h4>
          {convs.map((c) => (
            <button
              key={c.peer_id}
              className="btn secondary"
              style={{ width: "100%", marginBottom: ".35rem" }}
              onClick={() => openChat(c.peer_id)}
            >
              {c.peer_id.slice(0, 8)}…
            </button>
          ))}
          <label style={{ marginTop: "1rem" }}>Message user ID</label>
          <input value={peer} onChange={(e) => setPeer(e.target.value)} placeholder="interviewer/candidate uuid" />
          <button className="btn secondary" onClick={() => peer && openChat(peer)}>
            Open
          </button>
        </div>
        <div className="card">
          <div className="chat">
            {thread.map((m) => (
              <p key={m.id}>
                <strong>{m.sender_id.slice(0, 6)}</strong>: {m.content}
              </p>
            ))}
          </div>
          <form onSubmit={send} className="flex">
            <input style={{ flex: 1, marginBottom: 0 }} value={text} onChange={(e) => setText(e.target.value)} />
            <button className="btn" type="submit">
              Send
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
