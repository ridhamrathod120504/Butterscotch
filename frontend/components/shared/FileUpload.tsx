"use client";

/**
 * FileUpload component (Task 2.3)
 *
 * Features:
 * - Drag-and-drop via HTML5 drag events
 * - Click-to-browse via hidden <input type="file">
 * - Accepts PDF, DOC, DOCX — max 10 MB per file, up to 5 files total
 * - Per-file upload progress bar
 * - Inline validation error messages
 * - Calls `onUploadComplete(urls)` once all files are uploaded
 *
 * Requirements: 3.6, 3.7
 */

import React, {
  useCallback,
  useRef,
  useState,
  useId,
  DragEvent,
  ChangeEvent,
} from "react";
import { Upload, X, FileText, CheckCircle, AlertCircle, Loader2 } from "lucide-react";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { useAuthStore } from "@/stores/authStore";

// ─── Constants ────────────────────────────────────────────────────────────────

const MAX_FILES = 5;
const MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024; // 10 MB

const ACCEPTED_TYPES: Record<string, string> = {
  "application/pdf": "PDF",
  "application/msword": "DOC",
  "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "DOCX",
};

const ACCEPTED_EXTENSIONS = [".pdf", ".doc", ".docx"];

// ─── Types ────────────────────────────────────────────────────────────────────

type UploadStatus = "pending" | "uploading" | "done" | "error";

interface FileEntry {
  id: string;
  file: File;
  status: UploadStatus;
  progress: number; // 0–100
  url?: string;
  error?: string;
}

export interface FileUploadProps {
  /**
   * Called when all selected files finish uploading.
   * Receives an array of the uploaded file URLs.
   */
  onUploadComplete?: (urls: string[]) => void;
  /**
   * Business ID used by the backend upload endpoint.
   * Optional — when omitted the component uploads to the
   * `/api/v1/documents/upload` route that does not require an ID.
   */
  businessId?: string;
  /**
   * Pre-existing file URLs (for edit mode).
   */
  initialUrls?: string[];
  className?: string;
}

// ─── Helper: generate a stable per-file ID ───────────────────────────────────

let _counter = 0;
function uid() {
  return `file-${Date.now()}-${++_counter}`;
}

// ─── Component ────────────────────────────────────────────────────────────────

export function FileUpload({
  onUploadComplete,
  businessId,
  initialUrls = [],
  className,
}: FileUploadProps) {
  const inputId = useId();
  const inputRef = useRef<HTMLInputElement>(null);

  const [entries, setEntries] = useState<FileEntry[]>([]);
  const [isDragOver, setIsDragOver] = useState(false);
  const [globalError, setGlobalError] = useState<string | null>(null);

  const { token } = useAuthStore.getState();

  // ── Validation ─────────────────────────────────────────────────────────────

  function validateFile(file: File): string | null {
    if (!Object.prototype.hasOwnProperty.call(ACCEPTED_TYPES, file.type)) {
      const hasExt = ACCEPTED_EXTENSIONS.some((ext) =>
        file.name.toLowerCase().endsWith(ext)
      );
      if (!hasExt) {
        return `"${file.name}" is not a supported file type. Use PDF, DOC, or DOCX.`;
      }
    }
    if (file.size > MAX_FILE_SIZE_BYTES) {
      const mb = (file.size / (1024 * 1024)).toFixed(1);
      return `"${file.name}" is ${mb} MB — the maximum allowed size is 10 MB.`;
    }
    return null;
  }

  // ── Accept new files ────────────────────────────────────────────────────────

  const addFiles = useCallback(
    (incoming: File[]) => {
      setGlobalError(null);

      const currentCount = entries.length;
      const remaining = MAX_FILES - currentCount;

      if (remaining <= 0) {
        setGlobalError(`You can upload at most ${MAX_FILES} files.`);
        return;
      }

      const accepted: File[] = [];
      const errors: string[] = [];

      for (const file of incoming) {
        const err = validateFile(file);
        if (err) {
          errors.push(err);
        } else if (accepted.length < remaining) {
          accepted.push(file);
        } else {
          errors.push(`"${file.name}" was skipped — maximum ${MAX_FILES} files reached.`);
        }
      }

      if (errors.length > 0) {
        setGlobalError(errors.join(" "));
      }

      if (accepted.length === 0) return;

      const newEntries: FileEntry[] = accepted.map((file) => ({
        id: uid(),
        file,
        status: "pending",
        progress: 0,
      }));

      setEntries((prev) => {
        const updated = [...prev, ...newEntries];
        // Kick off uploads after state is set
        return updated;
      });

      // Start uploads immediately
      newEntries.forEach((entry) => uploadFile(entry));
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [entries.length, businessId, token]
  );

  // ── Upload single file via backend ─────────────────────────────────────────

  async function uploadFile(entry: FileEntry) {
    const BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "";

    const uploadPath = businessId
      ? `/api/v1/businesses/${businessId}/documents`
      : `/api/v1/documents/upload`;

    // Mark uploading
    setEntries((prev) =>
      prev.map((e) =>
        e.id === entry.id ? { ...e, status: "uploading", progress: 0 } : e
      )
    );

    try {
      const formData = new FormData();
      formData.append("file", entry.file);

      // Use XMLHttpRequest to track upload progress
      await new Promise<void>((resolve, reject) => {
        const xhr = new XMLHttpRequest();

        xhr.upload.addEventListener("progress", (event) => {
          if (event.lengthComputable) {
            const pct = Math.round((event.loaded / event.total) * 100);
            setEntries((prev) =>
              prev.map((e) =>
                e.id === entry.id ? { ...e, progress: pct } : e
              )
            );
          }
        });

        xhr.addEventListener("load", () => {
          if (xhr.status >= 200 && xhr.status < 300) {
            try {
              const response: { url: string } = JSON.parse(xhr.responseText);
              setEntries((prev) => {
                const updated = prev.map((e) =>
                  e.id === entry.id
                    ? { ...e, status: "done" as UploadStatus, progress: 100, url: response.url }
                    : e
                );
                // Notify parent when ALL files are done
                const allDone = updated.every(
                  (e) => e.status === "done" || e.status === "error"
                );
                if (allDone && onUploadComplete) {
                  const urls = updated
                    .filter((e) => e.status === "done" && e.url)
                    .map((e) => e.url!);
                  // Also include pre-existing URLs
                  onUploadComplete([...initialUrls, ...urls]);
                }
                return updated;
              });
              resolve();
            } catch {
              reject(new Error("Invalid JSON response from server"));
            }
          } else {
            let message = `Upload failed (${xhr.status})`;
            try {
              const body = JSON.parse(xhr.responseText);
              message = body?.detail ?? body?.error?.message ?? message;
            } catch {
              // ignore
            }
            reject(new Error(message));
          }
        });

        xhr.addEventListener("error", () => reject(new Error("Network error during upload")));
        xhr.addEventListener("abort", () => reject(new Error("Upload was cancelled")));

        xhr.open("POST", `${BASE_URL}${uploadPath}`);

        if (token) {
          xhr.setRequestHeader("Authorization", `Bearer ${token}`);
        }

        xhr.send(formData);
      });
    } catch (err) {
      const message = err instanceof Error ? err.message : "Upload failed";
      setEntries((prev) =>
        prev.map((e) =>
          e.id === entry.id ? { ...e, status: "error", error: message } : e
        )
      );
    }
  }

  // ── Retry ──────────────────────────────────────────────────────────────────

  function retryEntry(entry: FileEntry) {
    setEntries((prev) =>
      prev.map((e) =>
        e.id === entry.id ? { ...e, status: "pending", progress: 0, error: undefined } : e
      )
    );
    uploadFile({ ...entry, status: "pending", progress: 0, error: undefined });
  }

  // ── Remove ─────────────────────────────────────────────────────────────────

  function removeEntry(id: string) {
    setEntries((prev) => {
      const updated = prev.filter((e) => e.id !== id);
      if (onUploadComplete) {
        const urls = updated
          .filter((e) => e.status === "done" && e.url)
          .map((e) => e.url!);
        onUploadComplete([...initialUrls, ...urls]);
      }
      return updated;
    });
    setGlobalError(null);
  }

  // ── Drag events ─────────────────────────────────────────────────────────────

  function onDragOver(e: DragEvent<HTMLDivElement>) {
    e.preventDefault();
    e.dataTransfer.dropEffect = "copy";
    setIsDragOver(true);
  }

  function onDragLeave(e: DragEvent<HTMLDivElement>) {
    // Only leave if truly leaving the drop zone (not moving to a child)
    if (!e.currentTarget.contains(e.relatedTarget as Node)) {
      setIsDragOver(false);
    }
  }

  function onDrop(e: DragEvent<HTMLDivElement>) {
    e.preventDefault();
    setIsDragOver(false);
    const files = Array.from(e.dataTransfer.files);
    addFiles(files);
  }

  // ── Input change ──────────────────────────────────────────────────────────

  function onInputChange(e: ChangeEvent<HTMLInputElement>) {
    if (!e.target.files) return;
    addFiles(Array.from(e.target.files));
    // Reset input so the same file can be re-added after removal
    e.target.value = "";
  }

  const totalCount = entries.length;
  const canAddMore = totalCount < MAX_FILES;

  // ── Render ────────────────────────────────────────────────────────────────

  return (
    <div className={cn("space-y-3", className)}>
      {/* Hidden file input */}
      <input
        ref={inputRef}
        id={inputId}
        type="file"
        multiple
        accept={[...Object.keys(ACCEPTED_TYPES), ...ACCEPTED_EXTENSIONS].join(",")}
        onChange={onInputChange}
        className="sr-only"
        aria-label="Upload documents"
      />

      {/* Drop zone */}
      <div
        role="button"
        tabIndex={canAddMore ? 0 : -1}
        aria-disabled={!canAddMore}
        onDragOver={onDragOver}
        onDragLeave={onDragLeave}
        onDrop={onDrop}
        onClick={() => canAddMore && inputRef.current?.click()}
        onKeyDown={(e) => {
          if (canAddMore && (e.key === "Enter" || e.key === " ")) {
            e.preventDefault();
            inputRef.current?.click();
          }
        }}
        className={cn(
          "flex flex-col items-center justify-center gap-3 rounded-lg border-2 border-dashed p-8 text-center transition-colors",
          isDragOver && canAddMore
            ? "border-zinc-900 bg-zinc-50 dark:border-zinc-100 dark:bg-zinc-800"
            : "border-zinc-200 bg-zinc-50 dark:border-zinc-700 dark:bg-zinc-800/40",
          canAddMore
            ? "cursor-pointer hover:border-zinc-400 hover:bg-zinc-100 dark:hover:border-zinc-500 dark:hover:bg-zinc-800"
            : "cursor-not-allowed opacity-60"
        )}
      >
        <Upload
          className={cn(
            "h-8 w-8 transition-colors",
            isDragOver ? "text-zinc-700 dark:text-zinc-200" : "text-zinc-400"
          )}
          aria-hidden
        />
        {canAddMore ? (
          <>
            <div>
              <p className="text-sm font-medium text-zinc-700 dark:text-zinc-300">
                {isDragOver ? "Drop to upload" : "Drop files here or click to browse"}
              </p>
              <p className="mt-0.5 text-xs text-zinc-400">
                PDF, DOC, DOCX — up to {MAX_FILES - totalCount} more file
                {MAX_FILES - totalCount !== 1 ? "s" : ""}, max 10 MB each
              </p>
            </div>
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={(e) => {
                e.stopPropagation();
                inputRef.current?.click();
              }}
            >
              Browse Files
            </Button>
          </>
        ) : (
          <p className="text-sm font-medium text-zinc-500 dark:text-zinc-400">
            Maximum of {MAX_FILES} files reached
          </p>
        )}
      </div>

      {/* Global validation error */}
      {globalError && (
        <div
          role="alert"
          className="flex items-start gap-2 rounded-md bg-red-50 px-3 py-2 text-xs text-red-600 dark:bg-red-950/40 dark:text-red-400"
        >
          <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden />
          <span>{globalError}</span>
        </div>
      )}

      {/* File list */}
      {entries.length > 0 && (
        <ul className="space-y-2" aria-label="Uploaded files">
          {entries.map((entry) => (
            <li
              key={entry.id}
              className="flex items-start gap-3 rounded-md border border-zinc-200 bg-white p-3 dark:border-zinc-700 dark:bg-zinc-900"
            >
              {/* File icon */}
              <FileText
                className="mt-0.5 h-5 w-5 shrink-0 text-zinc-400"
                aria-hidden
              />

              {/* Info + progress */}
              <div className="min-w-0 flex-1 space-y-1">
                <div className="flex items-center justify-between gap-2">
                  <span className="truncate text-sm font-medium text-zinc-800 dark:text-zinc-200">
                    {entry.file.name}
                  </span>
                  <span className="shrink-0 text-xs text-zinc-400">
                    {(entry.file.size / (1024 * 1024)).toFixed(1)} MB
                  </span>
                </div>

                {/* Status line */}
                {entry.status === "uploading" && (
                  <div className="space-y-1">
                    <div className="flex items-center justify-between text-xs text-zinc-500">
                      <span className="flex items-center gap-1">
                        <Loader2 className="h-3 w-3 animate-spin" aria-hidden />
                        Uploading…
                      </span>
                      <span>{entry.progress}%</span>
                    </div>
                    <Progress value={entry.progress} className="h-1" />
                  </div>
                )}

                {entry.status === "done" && (
                  <span className="flex items-center gap-1 text-xs text-green-600 dark:text-green-400">
                    <CheckCircle className="h-3.5 w-3.5" aria-hidden />
                    Uploaded
                  </span>
                )}

                {entry.status === "error" && (
                  <div className="flex items-start gap-1">
                    <span className="flex items-start gap-1 text-xs text-red-500 dark:text-red-400">
                      <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden />
                      {entry.error ?? "Upload failed"}
                    </span>
                    <button
                      type="button"
                      onClick={() => retryEntry(entry)}
                      className="ml-2 shrink-0 text-xs font-medium text-zinc-500 underline hover:text-zinc-800 dark:hover:text-zinc-200"
                    >
                      Retry
                    </button>
                  </div>
                )}

                {entry.status === "pending" && (
                  <span className="text-xs text-zinc-400">Waiting to upload…</span>
                )}
              </div>

              {/* Remove button */}
              <button
                type="button"
                onClick={() => removeEntry(entry.id)}
                aria-label={`Remove ${entry.file.name}`}
                className="mt-0.5 shrink-0 rounded p-0.5 text-zinc-400 hover:bg-zinc-100 hover:text-zinc-700 dark:hover:bg-zinc-800 dark:hover:text-zinc-200"
              >
                <X className="h-4 w-4" aria-hidden />
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
