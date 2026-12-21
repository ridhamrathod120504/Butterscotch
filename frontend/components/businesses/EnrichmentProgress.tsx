"use client";

/**
 * EnrichmentProgress
 *
 * Displays real-time enrichment progress for a submitted business profile
 * using WebSocket events (Req 8.1–8.7).
 *
 * Features:
 * - Progress bar with animated fill (Req 8.3)
 * - Current step message, e.g. "Scraping website…" (Req 8.4)
 * - Estimated time remaining derived from current progress (Req 8.3)
 * - Success state on completion (Req 8.5)
 * - Error state with descriptive message on failure (Req 8.6)
 * - Subscribes on mount, unsubscribes on unmount (Req 8.7 — user may navigate
 *   away; enrichment continues in the background)
 */

import React, { useEffect, useState } from "react";
import { CheckCircle2, AlertTriangle, Loader2, Clock } from "lucide-react";
import {
  subscribeToJob,
  unsubscribeFromJob,
  type JobCompleteData,
  type JobFailedData,
  type JobProgressData,
} from "@/lib/websocket";
import { Progress } from "@/components/ui/progress";
import { cn } from "@/lib/utils";

// ─── Types ────────────────────────────────────────────────────────────────────

export interface EnrichmentProgressProps {
  /** Celery task ID returned by the enrich endpoint. */
  jobId: string;
  /** Called after enrichment completes successfully. */
  onComplete?: (data: JobCompleteData) => void;
  /** Optional class name applied to the outer wrapper. */
  className?: string;
}

type PhaseState =
  | { phase: "connecting" }
  | { phase: "in_progress"; progress: number; message: string }
  | { phase: "completed"; result: JobCompleteData }
  | { phase: "failed"; error: string };

// ─── Helpers ──────────────────────────────────────────────────────────────────

/**
 * Derive an estimated time-remaining label from the current progress
 * percentage.  Assumes roughly linear progress and a total task duration of
 * ~5 minutes (300 s) — appropriate for the enrichment pipeline.
 */
function estimatedTimeRemaining(progress: number): string {
  if (progress <= 0) return "estimating…";
  if (progress >= 100) return "done";

  const totalSeconds = 300; // ~5 minutes for the full enrichment pipeline
  const elapsedFraction = progress / 100;
  const remainingSeconds = Math.round(totalSeconds * (1 - elapsedFraction));

  if (remainingSeconds < 60) return `~${remainingSeconds}s remaining`;
  const minutes = Math.ceil(remainingSeconds / 60);
  return `~${minutes} min remaining`;
}

// ─── Component ────────────────────────────────────────────────────────────────

export function EnrichmentProgress({
  jobId,
  onComplete,
  className,
}: EnrichmentProgressProps) {
  const [state, setState] = useState<PhaseState>({ phase: "connecting" });

  useEffect(() => {
    // Start in connecting state whenever jobId changes
    setState({ phase: "connecting" });

    const handleProgress = (data: JobProgressData) => {
      setState({
        phase: "in_progress",
        progress: data.progress,
        message: data.message,
      });
    };

    const handleComplete = (data: JobCompleteData) => {
      setState({ phase: "completed", result: data });
      onComplete?.(data);
    };

    const handleFailed = (data: JobFailedData) => {
      setState({ phase: "failed", error: data.error });
    };

    subscribeToJob(jobId, {
      onProgress: handleProgress,
      onComplete: handleComplete,
      onFailed: handleFailed,
    });

    return () => {
      unsubscribeFromJob(jobId);
    };
  }, [jobId, onComplete]);

  // ── Connecting ─────────────────────────────────────────────────────────────

  if (state.phase === "connecting") {
    return (
      <div
        className={cn(
          "flex items-center gap-3 rounded-xl border border-zinc-200 bg-white p-5 dark:border-zinc-700 dark:bg-zinc-900",
          className
        )}
      >
        <Loader2 className="h-5 w-5 shrink-0 animate-spin text-zinc-400" />
        <div>
          <p className="text-sm font-medium text-zinc-700 dark:text-zinc-200">
            Connecting…
          </p>
          <p className="mt-0.5 text-xs text-zinc-400">
            Establishing real-time connection for job updates.
          </p>
        </div>
      </div>
    );
  }

  // ── In progress ────────────────────────────────────────────────────────────

  if (state.phase === "in_progress") {
    const { progress, message } = state;
    const timeLabel = estimatedTimeRemaining(progress);

    return (
      <div
        className={cn(
          "space-y-3 rounded-xl border border-zinc-200 bg-white p-5 dark:border-zinc-700 dark:bg-zinc-900",
          className
        )}
      >
        {/* Header row */}
        <div className="flex items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Loader2 className="h-4 w-4 shrink-0 animate-spin text-zinc-500" />
            <p className="text-sm font-medium text-zinc-800 dark:text-zinc-100">
              Enriching profile
            </p>
          </div>
          <span className="text-xs font-semibold tabular-nums text-zinc-500 dark:text-zinc-400">
            {progress}%
          </span>
        </div>

        {/* Progress bar */}
        <Progress value={progress} className="h-2" />

        {/* Step message + time remaining */}
        <div className="flex items-center justify-between gap-2">
          <p className="truncate text-xs text-zinc-500 dark:text-zinc-400">
            {message}
          </p>
          <span className="flex shrink-0 items-center gap-1 text-xs text-zinc-400 dark:text-zinc-500">
            <Clock className="h-3 w-3" />
            {timeLabel}
          </span>
        </div>

        {/* Background note */}
        <p className="text-xs text-zinc-400 dark:text-zinc-500">
          You can explore the dashboard while enrichment runs in the background.
        </p>
      </div>
    );
  }

  // ── Completed ──────────────────────────────────────────────────────────────

  if (state.phase === "completed") {
    return (
      <div
        className={cn(
          "space-y-2 rounded-xl border border-green-200 bg-green-50 p-5 dark:border-green-700/40 dark:bg-green-900/20",
          className
        )}
      >
        <div className="flex items-center gap-2">
          <CheckCircle2 className="h-5 w-5 shrink-0 text-green-500" />
          <p className="text-sm font-medium text-green-800 dark:text-green-200">
            Enrichment complete
          </p>
        </div>
        <p className="text-xs text-green-700 dark:text-green-300">
          Your business profile has been enriched successfully.
          {state.result.result?.quality_score !== undefined && (
            <> Quality score: <strong>{String(state.result.result.quality_score)}</strong>.</>
          )}
        </p>
      </div>
    );
  }

  // ── Failed ─────────────────────────────────────────────────────────────────

  return (
    <div
      className={cn(
        "space-y-2 rounded-xl border border-red-200 bg-red-50 p-5 dark:border-red-700/40 dark:bg-red-900/20",
        className
      )}
    >
      <div className="flex items-center gap-2">
        <AlertTriangle className="h-5 w-5 shrink-0 text-red-500" />
        <p className="text-sm font-medium text-red-800 dark:text-red-200">
          Enrichment failed
        </p>
      </div>
      <p className="text-xs text-red-700 dark:text-red-300">
        {state.error || "An unexpected error occurred. Please try again."}
      </p>
    </div>
  );
}
