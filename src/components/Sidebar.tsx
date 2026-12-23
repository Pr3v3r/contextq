"use client";

import { useState, useEffect } from "react";
import ThemeToggle from "@/components/ThemeToggle";
import { showToast } from "@/components/ToastContainer";

interface Document {
  id: string;
  documentId: string;
  filename: string;
  totalChunks: number;
  state: string;
  createdAt: string;
}

interface SidebarProps {
  onDelete: (id: string) => void;
  onSelectDocument: (documentId: string, filename: string) => void;
  selectedDocumentId: string | null;
  onUploadClick: () => void;
}

export default function Sidebar({
  onDelete,
  onSelectDocument,
  selectedDocumentId,
  onUploadClick,
}: SidebarProps) {
  const [isOpen, setIsOpen] = useState(false);
  const [documents, setDocuments] = useState<Document[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    let timer: ReturnType<typeof setTimeout>;
    const fetchDocuments = async () => {
      try {
        const res = await fetch("/api/documents");
        const data = await res.json();
        if (!res.ok) throw Error();
        setDocuments(data.documents);
        clearTimeout(timer);
        if (
          data.documents.some((doc: Document) =>
            ["queued", "processing", "retry"].includes(doc.state),
          )
        )
          timer = setTimeout(fetchDocuments, 3000);
      } catch {
        showToast("Failed to load documents", "error");
      } finally {
        setIsLoading(false);
      }
    };
    fetchDocuments();
    window.addEventListener("documents-changed", fetchDocuments);
    return () => {
      clearTimeout(timer);
      window.removeEventListener("documents-changed", fetchDocuments);
    };
  }, []);

  return (
    <>
      <button
        onClick={() => setIsOpen(true)}
        className="md:hidden cursor-pointer fixed top-4 left-4 z-50 p-2 rounded-lg bg-surface text-foreground"
      >
        ☰
      </button>

      {isOpen && (
        <div
          onClick={() => setIsOpen(false)}
          className="md:hidden fixed inset-0 bg-black/50 z-40"
        />
      )}

      <aside
        className={`fixed md:static top-0 left-0 overflow-y-auto h-screen w-64 bg-surface text-foreground border-r border-border p-4 flex flex-col z-50 transition-transform duration-200 ${
          isOpen ? "translate-x-0" : "-translate-x-full md:translate-x-0"
        }`}
      >
        {/* Header */}
        <div className="flex items-center justify-between mb-6">
          <h1 className="text-lg font-bold tracking-tight">ContextQ</h1>
          <div className="flex items-center gap-2">
            <ThemeToggle />
            <button
              onClick={() => setIsOpen(false)}
              className="md:hidden text-muted"
            >
              ✕
            </button>
          </div>
        </div>

        {/* Document list */}
        {isLoading ? (
          <div className="flex flex-col gap-2">
            {[1, 2, 3].map((i) => (
              <div
                key={i}
                className="h-9 rounded-lg bg-surface-elevated animate-pulse"
              />
            ))}
          </div>
        ) : documents.length === 0 ? (
          <p className="text-muted text-sm px-3">No documents yet</p>
        ) : (
          documents.map((doc) => (
            <div className="flex items-center" key={doc.id}>
              <button
                disabled={!["ready", "legacy"].includes(doc.state)}
                title={doc.filename}
                onClick={() => {
                  onSelectDocument(doc.documentId, doc.filename);
                  setIsOpen(false);
                }}
                className={`w-full text-left px-3 py-2 rounded-lg text-sm transition-colors truncate cursor-pointer ${
                  selectedDocumentId === doc.documentId
                    ? "bg-primary text-primary-foreground"
                    : "text-foreground hover:bg-surface-elevated"
                }`}
              >
                {doc.state === "ready"
                  ? "📄"
                  : doc.state === "legacy"
                    ? "History only · "
                    : doc.state + " · "}
                {doc.filename}
              </button>
              <button
                className="p-2 cursor-pointer text-muted"
                aria-label={"Delete " + doc.filename}
                onClick={async () => {
                  if (!confirm("Delete this index and its chat history?"))
                    return;
                  const res = await fetch(
                    "/api/documents?id=" + encodeURIComponent(doc.documentId),
                    { method: "DELETE" },
                  ).catch(() => null);
                  if (!res?.ok) return showToast("Deletion failed", "error");
                  onDelete(doc.documentId);
                  window.dispatchEvent(new Event("documents-changed"));
                }}
              >
                ×
              </button>
            </div>
          ))
        )}

        {/* Upload button pinned at bottom */}
        <div className="mt-4 pt-4 border-t border-border">
          <button
            onClick={() => {
              setIsOpen(false);
              onUploadClick();
            }}
            className="w-full bg-primary cursor-pointer text-primary-foreground rounded-lg py-2 px-4 font-medium hover:opacity-90 transition-opacity text-sm"
          >
            + Upload Document
          </button>
        </div>
      </aside>
    </>
  );
}
