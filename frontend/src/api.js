const BASE_URL = "http://localhost:8000";

export async function getProblems() {
  const res = await fetch(`${BASE_URL}/problems`);
  return res.json();
}

export async function createInterview(data) {
  const res = await fetch(`${BASE_URL}/interviews`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  return res.json();
}

export async function startInterview(interviewId) {
  const res = await fetch(`${BASE_URL}/interviews/${interviewId}/start`, {
    method: "POST",
  });
  return res.json();
}

export async function sendMessage(interviewId, message) {
  const res = await fetch(`${BASE_URL}/interviews/${interviewId}/message`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message }),
  });
  return res.json();
}
