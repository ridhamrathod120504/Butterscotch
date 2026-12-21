/**
 * Socket.io client singleton for real-time enrichment progress updates.
 *
 * Usage:
 *   import { subscribeToJob, unsubscribeFromJob } from "@/lib/websocket";
 *
 *   // Inside a useEffect:
 *   subscribeToJob(jobId, {
 *     onProgress: (data) => setProgress(data.progress),
 *     onComplete: (data) => handleComplete(data),
 *     onFailed:   (data) => handleError(data.error),
 *   });
 *
 *   // On unmount:
 *   unsubscribeFromJob(jobId);
 *
 * Requirements: 8.1–8.7
 */

import { io, Socket } from "socket.io-client";

// ─── Types ────────────────────────────────────────────────────────────────────

/** Payload emitted by the server on the ``job_progress`` event (Req 8.2, 8.4). */
export interface JobProgressData {
  job_id: string;
  /** Integer 0–100. */
  progress: number;
  /** Human-readable step description, e.g. "Scraping website…". */
  message: string;
  status: "in_progress" | string;
}

/** Payload emitted by the server on the ``job_complete`` event (Req 8.5). */
export interface JobCompleteData {
  job_id: string;
  status: "completed" | string;
  result: Record<string, unknown>;
}

/** Payload emitted by the server on the ``job_failed`` event (Req 8.6). */
export interface JobFailedData {
  job_id: string;
  status: "failed" | string;
  error: string;
}

export interface JobCallbacks {
  onProgress?: (data: JobProgressData) => void;
  onComplete?: (data: JobCompleteData) => void;
  onFailed?: (data: JobFailedData) => void;
}

// ─── Singleton socket ─────────────────────────────────────────────────────────

/**
 * Returns the shared Socket.io client, creating it on first call.
 * The connection is lazy — it only opens once a job is subscribed to.
 */
function getSocket(): Socket {
  if (!_socket) {
    const url = process.env.NEXT_PUBLIC_API_URL ?? "";
    _socket = io(url, {
      path: "/socket.io",
      transports: ["websocket", "polling"],
      autoConnect: true,
    });

    _socket.on("connect", () => {
      console.debug("[websocket] connected, sid=%s", _socket?.id);
    });

    _socket.on("disconnect", (reason) => {
      console.debug("[websocket] disconnected, reason=%s", reason);
    });

    _socket.on("connect_error", (err) => {
      console.error("[websocket] connection error:", err.message);
    });
  }
  return _socket;
}

let _socket: Socket | null = null;

// ─── Per-job callback registry ────────────────────────────────────────────────

/**
 * Maps job_id → registered callbacks.
 * Stored module-level so subscribe/unsubscribe can share state without
 * needing a React context.
 */
const _jobCallbacks = new Map<string, JobCallbacks>();

// A single set of socket-level listeners is registered once and dispatches
// to per-job callbacks.  This avoids accumulating duplicate listeners.
let _listenersAttached = false;

function attachGlobalListeners(socket: Socket): void {
  if (_listenersAttached) return;
  _listenersAttached = true;

  socket.on("job_progress", (data: JobProgressData) => {
    _jobCallbacks.get(data.job_id)?.onProgress?.(data);
  });

  socket.on("job_complete", (data: JobCompleteData) => {
    _jobCallbacks.get(data.job_id)?.onComplete?.(data);
  });

  socket.on("job_failed", (data: JobFailedData) => {
    _jobCallbacks.get(data.job_id)?.onFailed?.(data);
  });
}

// ─── Public API ───────────────────────────────────────────────────────────────

/**
 * Subscribe to real-time events for a specific enrichment job.
 *
 * Joins the server-side room for ``jobId`` and registers ``callbacks``
 * for the duration of the subscription (Req 8.1).
 *
 * @param jobId     - Celery task ID returned by the enrich endpoint.
 * @param callbacks - Handler functions for progress, completion, and failure.
 */
export function subscribeToJob(jobId: string, callbacks: JobCallbacks): void {
  const socket = getSocket();
  attachGlobalListeners(socket);

  _jobCallbacks.set(jobId, callbacks);

  // Ask the server to join the room once the socket is connected.
  if (socket.connected) {
    socket.emit("subscribe_job", { job_id: jobId });
  } else {
    socket.once("connect", () => {
      socket.emit("subscribe_job", { job_id: jobId });
    });
  }
}

/**
 * Unsubscribe from events for a specific enrichment job.
 *
 * Removes the client-side callbacks and asks the server to leave the room,
 * stopping further event delivery for this job.
 *
 * @param jobId - Celery task ID previously passed to ``subscribeToJob``.
 */
export function unsubscribeFromJob(jobId: string): void {
  _jobCallbacks.delete(jobId);

  const socket = _socket;
  if (socket?.connected) {
    socket.emit("unsubscribe_job", { job_id: jobId });
  }
}
