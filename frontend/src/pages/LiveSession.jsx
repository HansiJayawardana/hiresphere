import { useEffect, useRef, useState } from "react";
import { useParams } from "react-router-dom";
import { getToken, API_BASE, getUser } from "../auth";
import { api } from "../api";

export default function LiveSession() {
  const { id } = useParams();
  const [session, setSession] = useState(null);
  const [chat, setChat] = useState([]);
  const [input, setInput] = useState("");
  const [code, setCode] = useState("");
  const videoRef = useRef(null);
  const pcRef = useRef(null);

  useEffect(() => {
    api.session(id).then(setSession).catch(console.error);
    if (getUser()?.role === "interviewer") {
      api.startSession(id).catch(() => {});
    }
  }, [id]);

  useEffect(() => {
    const token = getToken();
    const es = new EventSource(`${API_BASE}/sessions/${id}/stream?token=${token}`);
    es.onmessage = (ev) => {
      const data = JSON.parse(ev.data);
      if (data.type === "chat") setChat((c) => [...c, data]);
      if (data.type === "code_update") setCode(data.code || "");
      if (data.type === "signal" && pcRef.current) handleSignal(data);
      if (data.type === "init") setCode(data.code || "");
    };
    return () => es.close();
  }, [id]);

  async function sendChat(e) {
    e.preventDefault();
    await fetch(`${API_BASE}/sessions/${id}/send`, {
      method: "POST",
      headers: { Authorization: `Bearer ${getToken()}`, "Content-Type": "application/json" },
      body: JSON.stringify({ type: "chat", content: input }),
    });
    setInput("");
  }

  async function saveCode() {
    await fetch(`${API_BASE}/sessions/${id}/send`, {
      method: "POST",
      headers: { Authorization: `Bearer ${getToken()}`, "Content-Type": "application/json" },
      body: JSON.stringify({ type: "code", code }),
    });
  }

  async function startVideo() {
    const stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: true });
    if (videoRef.current) videoRef.current.srcObject = stream;
    const pc = new RTCPeerConnection({ iceServers: [{ urls: "stun:stun.l.google.com:19302" }] });
    stream.getTracks().forEach((t) => pc.addTrack(t, stream));
    pc.onicecandidate = (e) => {
      if (e.candidate)
        relaySignal("ice", { candidate: e.candidate });
    };
    const offer = await pc.createOffer();
    await pc.setLocalDescription(offer);
    relaySignal("offer", { sdp: offer.sdp, type: offer.type });
    pcRef.current = pc;
  }

  async function relaySignal(signal_type, data) {
    await fetch(`${API_BASE}/sessions/${id}/send`, {
      method: "POST",
      headers: { Authorization: `Bearer ${getToken()}`, "Content-Type": "application/json" },
      body: JSON.stringify({ type: "signal", signal_type, data }),
    });
  }

  async function handleSignal(msg) {
    const pc = pcRef.current;
    if (!pc) return;
    if (msg.signal_type === "offer") {
      await pc.setRemoteDescription({ type: "offer", sdp: msg.data.sdp });
      const answer = await pc.createAnswer();
      await pc.setLocalDescription(answer);
      relaySignal("answer", { sdp: answer.sdp, type: answer.type });
    } else if (msg.signal_type === "answer") {
      await pc.setRemoteDescription({ type: "answer", sdp: msg.data.sdp });
    } else if (msg.signal_type === "ice" && msg.data?.candidate) {
      await pc.addIceCandidate(msg.data.candidate);
    }
  }

  return (
    <div className="layout">
      <h2>Live session {session?.status}</h2>
      <div className="grid" style={{ gridTemplateColumns: "1fr 1fr" }}>
        <div className="card">
          <h3>WebRTC video</h3>
          <video ref={videoRef} autoPlay playsInline muted style={{ width: "100%", background: "#000" }} />
          <button className="btn" onClick={startVideo}>
            Start camera
          </button>
        </div>
        <div className="card">
          <h3>Chat</h3>
          <div className="chat">
            {chat.map((m, i) => (
              <p key={i}>
                <strong>{m.sender_id?.slice(0, 6)}</strong>: {m.content}
              </p>
            ))}
          </div>
          <form onSubmit={sendChat} className="flex">
            <input style={{ flex: 1, marginBottom: 0 }} value={input} onChange={(e) => setInput(e.target.value)} />
            <button className="btn" type="submit">
              Send
            </button>
          </form>
        </div>
      </div>
      <div className="card">
        <h3>Collaborative code</h3>
        <textarea rows={12} value={code} onChange={(e) => setCode(e.target.value)} style={{ fontFamily: "monospace" }} />
        <button className="btn secondary" onClick={saveCode}>
          Sync code
        </button>
        <pre className="code">{code}</pre>
      </div>
    </div>
  );
}
