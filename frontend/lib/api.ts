// Minimal API client + token helpers (token stored in localStorage).
export const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("token");
}

export function setToken(token: string) {
  localStorage.setItem("token", token);
}

export function clearToken() {
  localStorage.removeItem("token");
}

function authHeaders(): Record<string, string> {
  const t = getToken();
  return t ? { Authorization: `Bearer ${t}` } : {};
}

export async function register(email: string, password: string) {
  const r = await fetch(`${API_BASE}/auth/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  if (!r.ok) throw new Error((await r.json()).detail || "register failed");
  return r.json();
}

export async function login(email: string, password: string) {
  const body = new URLSearchParams({ username: email, password });
  const r = await fetch(`${API_BASE}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body,
  });
  if (!r.ok) throw new Error("התחברות נכשלה");
  const data = await r.json();
  setToken(data.access_token);
  return data;
}

export async function listDocuments() {
  const r = await fetch(`${API_BASE}/documents`, { headers: authHeaders() });
  if (!r.ok) throw new Error("failed to load documents");
  return r.json();
}

export async function uploadDocument(file: File) {
  const fd = new FormData();
  fd.append("file", file);
  const r = await fetch(`${API_BASE}/documents`, {
    method: "POST",
    headers: authHeaders(),
    body: fd,
  });
  if (!r.ok) throw new Error("העלאה נכשלה");
  return r.json();
}

export async function createConversation(title?: string) {
  const r = await fetch(`${API_BASE}/conversations`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...authHeaders() },
    body: JSON.stringify({ title }),
  });
  if (!r.ok) throw new Error("failed to create conversation");
  return r.json();
}

export async function getMessages(conversationId: string) {
  const r = await fetch(
    `${API_BASE}/conversations/${conversationId}/messages`,
    { headers: authHeaders() }
  );
  if (!r.ok) throw new Error("failed to load messages");
  return r.json();
}

export async function sendMessage(conversationId: string, content: string) {
  const r = await fetch(
    `${API_BASE}/conversations/${conversationId}/messages`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json", ...authHeaders() },
      body: JSON.stringify({ content }),
    }
  );
  if (!r.ok) throw new Error("שליחת ההודעה נכשלה");
  return r.json();
}
