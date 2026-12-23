"use client";

import { useState, useRef } from "react";
import { showToast, dismissToast } from "@/components/ToastContainer";

interface UploadResult {
  filename: string;
  document_id: string;
  total_chunks: number;
}

interface FileUploadProps {
  onUploadComplete: (data: UploadResult) => void;
}

export default function FileUpload({ onUploadComplete }: FileUploadProps) {
  const [isDragging, setIsDragging] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  const handleFile = async (file: File) => {
    if (isUploading) return;
    if (file.size > 4194304)
      return showToast("Choose a PDF under 4 MiB", "error");
    if (file.type !== "application/pdf") {
      showToast("Only PDF files are allowed", "error");
      return;
    }

    setError(null);
    setIsUploading(true);
    const toastId = showToast("Processing your document...", "loading");

    const formData = new FormData();
    formData.append("file", file);

    try {
      const res = await fetch("/api/upload", {
        method: "POST",
        body: formData,
      });

      let data = await res.json();

      if (!res.ok) {
        dismissToast(toastId);
        showToast(
          res.status === 429
            ? "Upload limit reached. Try again in a minute."
            : data.error || data.detail || "Upload failed",
          "error",
        );
        return;
      }

      window.dispatchEvent(new Event("documents-changed"));
      for (
        let i = 0;
        i < 240 && !["ready", "failed"].includes(data.state);
        i++
      ) {
        await new Promise((resolve) => setTimeout(resolve, 1000));
        const status = await fetch(
          "/api/jobs?id=" + encodeURIComponent(data.document_id),
        );
        if (!status.ok) throw Error();
        data = await status.json();
      }
      if (data.state !== "ready") {
        setError(
          data.state === "failed"
            ? "Indexing failed. Check that the PDF has selectable text and meets the limits. Remove the failed upload before retrying."
            : "Still indexing. Check the sidebar for progress.",
        );
        return;
      }
      dismissToast(toastId);
      showToast(
        `✓ ${file.name} processed — ${data.total_chunks} chunks ready`,
        "success",
      );
      onUploadComplete({
        filename: data.filename,
        document_id: data.document_id,
        total_chunks: data.total_chunks,
      });
    } catch {
      dismissToast(toastId);
      showToast("Upload failed. Check your connection.", "error");
    } finally {
      dismissToast(toastId);
      window.dispatchEvent(new Event("documents-changed"));
      if (inputRef.current) inputRef.current.value = "";
      setIsUploading(false);
    }
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
    const file = e.dataTransfer.files[0];
    if (file) handleFile(file);
  };

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(true);
  };

  const handleDragLeave = () => {
    setIsDragging(false);
  };

  async function openSample() {
    try {
      const response = await fetch("/campus-guide.pdf");
      if (!response.ok) throw Error();
      await handleFile(
        new File([await response.blob()], "Campus guide.pdf", {
          type: "application/pdf",
        }),
      );
    } catch {
      showToast("The sample guide is unavailable.", "error");
    }
  }

  return (
    <>
      <div
        role="button"
        tabIndex={0}
        onKeyDown={(e) => {
          if (e.key === "Enter") inputRef.current?.click();
        }}
        onDrop={handleDrop}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onClick={() => inputRef.current?.click()}
        className={`group relative flex flex-col items-center justify-center w-full h-56 rounded-2xl cursor-pointer transition-all duration-300 ${
          isDragging
            ? "border-2 border-primary bg-primary/5 scale-[1.02]"
            : "border border-border/40 hover:border-primary/60 hover:bg-white/5 bg-white/[0.02]"
        }`}
        style={{
          boxShadow: isDragging
            ? "0 0 30px rgba(242, 194, 214, 0.15)"
            : undefined,
        }}
      >
        <input
          ref={inputRef}
          type="file"
          accept=".pdf"
          className="hidden"
          onChange={(e) => {
            const file = e.target.files?.[0];
            if (file) handleFile(file);
          }}
        />
        {isUploading ? (
          <div className="flex flex-col items-center gap-3">
            <div className="w-8 h-8 border-2 border-primary border-t-transparent rounded-full animate-spin" />
            <p className="text-muted text-sm">Processing your document...</p>
          </div>
        ) : (
          <div className="flex flex-col items-center gap-2">
            <div className="text-4xl mb-2 group-hover:scale-110 transition-transform duration-200">
              📄
            </div>
            <p className="text-foreground font-medium">Drop your PDF here</p>
            <p className="text-muted text-sm">or click to browse</p>
          </div>
        )}
        {error && <p className="text-red-500 text-sm mt-3">{error}</p>}
      </div>
      <div className="mt-4 flex flex-wrap items-center justify-center gap-2 text-sm">
        <span className="text-muted">No PDF handy?</span>
        <button
          disabled={isUploading}
          onClick={openSample}
          className="cursor-pointer underline underline-offset-4 text-primary disabled:opacity-50"
        >
          Try the sample campus guide
        </button>
      </div>
    </>
  );
}
