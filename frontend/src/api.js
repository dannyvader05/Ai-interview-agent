// Set VITE_API_URL at build time for a deployed backend (e.g. on Vercel).
const BASE_URL = import.meta.env?.VITE_API_URL ?? "http://localhost:8000";

// fetch() rejects (instead of returning a status) when the server can't be reached at all.
async function send(path, { method = "GET", body } = {}) {
  try {
    return await fetch(`${BASE_URL}${path}`, {
      method,
      headers: body ? { "Content-Type": "application/json" } : undefined,
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new Error("Can't reach the server. Check your connection (or that the backend is running) and try again.");
  }
}

async function errorFrom(res) {
  const data = await res.json().catch(() => null);
  return new Error(typeof data?.detail === "string" ? data.detail : `Request failed (${res.status})`);
}

// One place for fetch + error handling: non-2xx responses throw an Error carrying
// FastAPI's `detail` message, so components can just try/catch and show it.
async function request(path, options) {
  const res = await send(path, options);
  if (!res.ok) throw await errorFrom(res);
  return res.json();
}

// Server-Sent Events over a POST (EventSource only does GET, so the stream is read by hand).
// Calls onToken(text) as the interviewer's reply arrives; resolves with the final turn,
// the same object /message returns.
export async function streamMessage(interviewId, message, voice, onToken) {
  const res = await send(`/interviews/${interviewId}/message/stream`, { method: "POST", body: { message, voice } });
  if (!res.ok) throw await errorFrom(res);

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let end;
    while ((end = buffer.indexOf("\n\n")) !== -1) {  // a blank line ends one event
      const raw = buffer.slice(0, end);
      buffer = buffer.slice(end + 2);
      const event = raw.match(/^event: (.*)$/m)?.[1];
      const data = JSON.parse(raw.match(/^data: (.*)$/m)?.[1] ?? "null");
      if (event === "token") onToken(data.text);
      else if (event === "done") return data;
      else if (event === "error") throw new Error(data.detail);
    }
  }
  throw new Error("The connection closed before the reply finished. Please try again.");
}

export function getProblems() {
  return request("/problems");
}

export function createInterview(data) {
  return request("/interviews", { method: "POST", body: data });
}

export function startInterview(interviewId) {
  return request(`/interviews/${interviewId}/start`, { method: "POST" });
}

// voice: the message is a speech-to-text transcript; the reply should be speakable.
export function sendMessage(interviewId, message, voice = false) {
  return request(`/interviews/${interviewId}/message`, { method: "POST", body: { message, voice } });
}

// Run: sample tests only, no AI reply. Returns { result }.
export function runCode(interviewId, language, code) {
  return request(`/interviews/${interviewId}/run`, { method: "POST", body: { language, code } });
}

// Submit: all tests incl. hidden + the interviewer's reaction. Returns { result, reply, stage }.
export function submitCode(interviewId, language, code, voice = false) {
  return request(`/interviews/${interviewId}/submit`, { method: "POST", body: { language, code, voice } });
}

// Hint agent: the next pre-written hint. Returns { level, total, text }.
export function getHint(interviewId) {
  return request(`/interviews/${interviewId}/hint`, { method: "POST" });
}

// Scores the current problem and moves on. Returns { reply, stage, difficulty, problem, finished }.
export function nextProblem(interviewId, voice = false) {
  return request(`/interviews/${interviewId}/next`, { method: "POST", body: { voice } });
}

// Ends the interview now. Returns the final report.
export function endInterview(interviewId) {
  return request(`/interviews/${interviewId}/end`, { method: "POST" });
}

export function getReport(interviewId) {
  return request(`/interviews/${interviewId}/report`);
}

// Long-term memory: per-topic averages, weak/strong topics, typical mistakes.
export function getProfile(userId) {
  return request(`/users/${userId}/profile`);
}
