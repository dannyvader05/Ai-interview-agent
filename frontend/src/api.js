const BASE_URL = "http://localhost:8000";

// One place for fetch + error handling: non-2xx responses throw an Error carrying
// FastAPI's `detail` message, so components can just try/catch and show it.
async function request(path, { method = "GET", body } = {}) {
  const res = await fetch(`${BASE_URL}${path}`, {
    method,
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const detail = typeof data?.detail === "string" ? data.detail : `Request failed (${res.status})`;
    throw new Error(detail);
  }
  return data;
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
