const BASE_URL = "http://localhost:8000";

export async function getProblems() {
  const res = await fetch(`${BASE_URL}/problems`);
  return res.json();
}

export async function createInterview(data) {
  const params = new URLSearchParams(data);
  const res = await fetch(`${BASE_URL}/interviews?${params}`, { method: "POST" });
  return res.json();
}

export async function sendChatMessage(message) {
  const params = new URLSearchParams({ message });
  const res = await fetch(`${BASE_URL}/chat?${params}`, { method: "POST" });
  return res.json();
}