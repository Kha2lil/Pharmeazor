const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";

async function parseJson(res) {
  const text = await res.text();
  let payload = null;
  try {
    payload = text ? JSON.parse(text) : null;
  } catch {
    payload = { detail: text };
  }
  if (!res.ok) {
    throw new Error(payload?.detail || `HTTP ${res.status}`);
  }
  return payload;
}

export function checkHealth() {
  return fetch(`${API_BASE}/health`).then(parseJson);
}

export function runSearch({ question, mode = "hybrid", profil = "sel", k = 5 }) {
  return fetch(`${API_BASE}/api/search`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, mode, profil, k }),
  }).then(parseJson);
}

export function getGraphChains() {
  return fetch(`${API_BASE}/api/graph/chains`).then(parseJson);
}

export function getEvaluationSummary(limitQuestions = 30) {
  return fetch(`${API_BASE}/api/evaluation/summary?limit_questions=${limitQuestions}`).then(parseJson);
}
