"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  getToken,
  clearToken,
  listDocuments,
  uploadDocument,
  createConversation,
  getMessages,
  sendMessage,
} from "@/lib/api";

type Doc = { id: string; filename: string; status: string; doc_type: string };
type Msg = { id: string; role: string; content: string };

export default function HomePage() {
  const router = useRouter();
  const [ready, setReady] = useState(false);
  const [docs, setDocs] = useState<Doc[]>([]);
  const [convId, setConvId] = useState<string | null>(null);
  const [messages, setMessages] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!getToken()) {
      router.push("/login");
      return;
    }
    setReady(true);
    refreshDocs();
    createConversation().then((c) => setConvId(c.id));
  }, []);

  async function refreshDocs() {
    try {
      setDocs(await listDocuments());
    } catch {
      /* ignore */
    }
  }

  async function onUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    await uploadDocument(file);
    await refreshDocs();
    e.target.value = "";
  }

  async function onSend(e: React.FormEvent) {
    e.preventDefault();
    if (!input.trim() || !convId) return;
    const text = input;
    setInput("");
    setMessages((m) => [...m, { id: "tmp", role: "user", content: text }]);
    setBusy(true);
    try {
      await sendMessage(convId, text);
      setMessages(await getMessages(convId));
    } finally {
      setBusy(false);
    }
  }

  function logout() {
    clearToken();
    router.push("/login");
  }

  if (!ready) return null;

  return (
    <main className="max-w-4xl mx-auto p-4 space-y-6">
      <header className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">עוזר משפטי</h1>
        <button onClick={logout} className="text-sm underline">
          התנתק
        </button>
      </header>

      <section className="bg-white rounded-xl shadow p-4">
        <h2 className="font-semibold mb-2">המסמכים שלי</h2>
        <input type="file" onChange={onUpload} className="mb-3" />
        <ul className="text-sm space-y-1">
          {docs.map((d) => (
            <li key={d.id} className="flex justify-between border-b py-1">
              <span>{d.filename}</span>
              <span className="text-gray-500">
                {d.doc_type} · {d.status}
              </span>
            </li>
          ))}
          {docs.length === 0 && (
            <li className="text-gray-400">עדיין אין מסמכים</li>
          )}
        </ul>
      </section>

      <section className="bg-white rounded-xl shadow p-4 flex flex-col h-[28rem]">
        <h2 className="font-semibold mb-2">שיחה</h2>
        <div className="flex-1 overflow-y-auto space-y-2">
          {messages.map((m, i) => (
            <div
              key={i}
              className={
                m.role === "user"
                  ? "text-right bg-blue-50 rounded p-2"
                  : "text-right bg-gray-100 rounded p-2 whitespace-pre-wrap"
              }
            >
              <span className="block text-xs text-gray-400 mb-1">
                {m.role === "user" ? "אתה" : "העוזר"}
              </span>
              {m.content}
            </div>
          ))}
          {busy && <div className="text-gray-400 text-sm">מקליד…</div>}
        </div>
        <form onSubmit={onSend} className="flex gap-2 mt-3">
          <input
            className="flex-1 border rounded p-2"
            placeholder="כתוב שאלה משפטית…"
            value={input}
            onChange={(e) => setInput(e.target.value)}
          />
          <button className="bg-black text-white rounded px-4" disabled={busy}>
            שלח
          </button>
        </form>
      </section>
    </main>
  );
}
