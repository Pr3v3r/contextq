"use client";
import { useEffect, useRef, useState } from "react";
import { showToast } from "./ToastContainer";

type Source = { page: number; chunk_index: number; text: string };
type Message = {
  id?: string;
  role: "assistant" | "user";
  content: string;
  sources?: Source[];
  helpful?: boolean | null;
};

export default function ChatInterface({
  documentId,
  sample,
}: {
  documentId: string;
  sample: boolean;
}) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(true);
  const bottom = useRef<HTMLDivElement>(null);
  const pending = useRef<AbortController | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/messages?documentId=" + encodeURIComponent(documentId), {
      signal: controller.signal,
    })
      .then(async (r) => {
        if (!r.ok) throw Error();
        setMessages((await r.json()).messages);
      })
      .catch(() => {
        if (!controller.signal.aborted)
          showToast("History unavailable", "error");
      })
      .finally(() => {
        if (!controller.signal.aborted) setBusy(false);
      });
    return () => {
      controller.abort();
      pending.current?.abort();
    };
  }, [documentId]);
  useEffect(() => {
    bottom.current?.scrollIntoView({ block: "end" });
  }, [messages]);

  const vote = async (id: string, helpful: boolean) => {
    const r = await fetch("/api/feedback", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id, helpful }),
    }).catch(() => null);
    if (!r?.ok) return showToast("Could not save feedback", "error");
    setMessages((prev) =>
      prev.map((m) => (m.id === id ? { ...m, helpful } : m)),
    );
  };

  const send = async () => {
    if (busy || !input.trim() || pending.current) return;
    const question = input.trim();
    setInput("");
    setBusy(true);
    const controller = new AbortController();
    pending.current = controller;
    let reply: Message = { role: "assistant", content: "" };
    setMessages((prev) => [
      ...prev,
      { role: "user", content: question },
      reply,
    ]);
    const render = (m: Message) =>
      setMessages((prev) => [...prev.slice(0, -1), m]);
    try {
      const r = await fetch("/api/ask-stream", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question, document_id: documentId }),
        signal: controller.signal,
      });
      if (r.status === 409 || r.status === 429) {
        render({
          role: "assistant",
          content:
            r.status === 409
              ? "This PDF has no current index. Upload it again to ask questions."
              : "Question limit reached. Try again in a minute.",
        });
        setInput(question);
        return;
      }
      if (!r.ok || !r.body) throw Error();
      const reader = r.body.pipeThrough(new TextDecoderStream()).getReader();
      let buffer = "",
        complete = false;
      while (!complete) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += value;
        const frames = buffer.split(/\r?\n\r?\n/);
        buffer = frames.pop()!;
        for (const frame of frames) {
          if (!frame.startsWith("data: ")) continue;
          const data = frame.slice(6);
          if (data === "[DONE]") {
            complete = true;
            break;
          }
          const event = JSON.parse(data);
          if (event.error) throw Error();
          reply = event.id
            ? { ...reply, id: event.id, sources: event.sources }
            : { ...reply, content: reply.content + event.text };
          render(reply);
        }
      }
      if (!complete || !reply.id) throw Error();
    } catch {
      if (!controller.signal.aborted) {
        render({
          role: "assistant",
          content: "The answer was interrupted. Check history before retrying.",
        });
        setInput(question);
      }
    } finally {
      pending.current = null;
      setBusy(false);
    }
  };

  return (
    <div className="flex flex-col h-full">
      <div
        className="flex-1 overflow-y-auto p-6 flex flex-col gap-5"
        aria-live="polite"
      >
        {!messages.length && (
          <div className="m-auto text-center max-w-md">
            <h2 className="text-xl mb-2">
              {busy ? "Loading…" : "Find a passage in your PDF"}
            </h2>
            <p className="text-muted text-sm">
              Ask about a specific fact. Open the page reference to check the
              evidence. Answers can miss details.
            </p>
            {sample && !busy && (
              <button
                className="cursor-pointer mt-5 border border-border rounded-xl p-3 text-sm text-primary"
                onClick={() =>
                  setInput("How many books may I borrow from the library?")
                }
              >
                How many books may I borrow from the library?
              </button>
            )}
          </div>
        )}
        {messages.map((m, i) => (
          <div
            key={i}
            className={
              m.role === "user"
                ? "self-end bg-primary text-primary-foreground p-4 rounded-2xl max-w-[85%]"
                : "bg-surface self-start p-4 rounded-2xl max-w-[95%]"
            }
          >
            <p className="whitespace-pre-wrap break-words">
              {m.content || "Searching…"}
            </p>
            {m.sources?.map((s) => (
              <details className="mt-3 text-sm" key={s.chunk_index}>
                <summary className="text-primary cursor-pointer">
                  Page {s.page} · Passage {s.chunk_index + 1}
                </summary>
                <blockquote className="border-l-2 pl-3 mt-2 whitespace-pre-wrap">
                  {s.text}
                </blockquote>
              </details>
            ))}
            {m.role === "assistant" && m.id && (
              <div className="flex gap-3 text-xs mt-4 text-muted">
                Helpful?
                {[true, false].map((v) => (
                  <button
                    key={String(v)}
                    className="aria-pressed:underline cursor-pointer"
                    aria-pressed={m.helpful === v}
                    onClick={() => vote(m.id!, v)}
                  >
                    {v ? "Yes" : "No"}
                  </button>
                ))}
              </div>
            )}
          </div>
        ))}
        <div ref={bottom} />
      </div>
      <form
        className="flex gap-2 p-4 border-t border-border"
        onSubmit={(e) => {
          e.preventDefault();
          send();
        }}
      >
        <input
          aria-label="Question"
          placeholder="Ask a question…"
          maxLength={1500}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          className="flex-1 min-w-0 rounded-xl p-3 bg-surface border border-border"
        />
        <button
          className="bg-primary text-primary-foreground px-5 rounded-xl disabled:opacity-50"
          disabled={busy || !input.trim()}
        >
          Send
        </button>
      </form>
    </div>
  );
}
