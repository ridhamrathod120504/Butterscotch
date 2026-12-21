"use client";

/**
 * LeadGenProgress
 *
 * Displays real-time lead generation progress using WebSocket events (Req 8.2–8.6).
 *
 * Features:
 * - Progress bar with percentage (Req 8.3)
 * - Current step message, e.g. "Scraped 65/100 leads from Google Maps..." (Req 8.4)
 * - Estimated time remaining derived from elapsed time and progress (Req 8.3)
 * - Completion notification with results summary (Req 8.5)
 * - Error notification if the job fails (Req 8.6)
 */

import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Loader2,
  Sparkles,
  X,
} from "lucide-react";
import {
  subscribeToJob,
  unsubscribeFromJob,
  type JobCompleteData,
  type JobFailedData,
  type JobProgressData,
} from "@/lib/websocket";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { cn } from "@/lib/utils";

// ─── Types ────────────────────────────────────────────────────────────────────

export interface LeadGenProgressProps {
  /** Celery task ID returned by POST /api/v1/leads/generate. */
  jobId: string;
  /** Called after lead generation completes successfully. */
  onComplete?: (data: JobCompleteData) => void;
  /** Called when the user dismisses the completion or error banner. */
  onDismiss?: () => void;
  /** Optional class name applied to the outer wrapper. */
  className?: string;
}

type PhaseState =
  | { phase: "connecting" }
  | { phase: "in_progress"; progress: number; message: string }
  | { phase: "completed"; result: JobCompleteData }
  | { phase: "failed"; error: string };

// ─── Helpers ──────────────────────────────────────────────────────────────────

function formatDurationSeconds(seconds: number): string {
  if (seconds < 60) return `~${Math.max(1, Math.round(seconds))}s`;
  const mins = Math.ceil(seconds / 60);
  return `~${mins} min`;
}

function estimateRemainingLabel(progress: number, elapsedMs: number): string {
  if (progress <= 0) return "estimating…";
  if (progress >= 100) return "done";

  if (elapsedMs > 2000 && progress >= 5) {
    const totalEstimatedMs = (elapsedMs / progress) * 100;
    const remainingSeconds = Math.max(1, (totalEstimatedMs - elapsedMs) / 1000);
    return `${formatDurationSeconds(remainingSeconds)} remaining`;
  }

  // Fallback linear estimate based on ~5 min typical run
  const fallbackSeconds = Math.round(300 * (1 - progress / 100));
  return `${formatDurationSeconds(fallbackSeconds)} remaining`;
}

function readNumericField(
  record: Record<string, unknown> | undefined,
  key: string
): number | null {
  if (!record) return null;
  const value = record[key];
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

// ─── Component ────────────────────────────────────────────────────────────────

export function LeadGenProgress({
  jobId,
  onComplete,
  onDismiss,
  className,
}: LeadGenProgressProps) {
  const [state, setState] = useState<PhaseState>({ phase: "connecting" });
  const [elapsedMs, setElapsedMs] = useState(0);
  const startedAtRef = useRef<number>(0);

  useEffect(() => {
    startedAtRef.current = Date.now();

    const handleProgress = (data: JobProgressData) => {
      setElapsedMs(Date.now() - startedAtRef.current);
      setState({
        phase: "in_progress",
        progress: Math.min(100, Math.max(0, data.progress)),
        message: data.message || "Generating leads…",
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
        role="status"
        aria-live="polite"
        className={cn(
          "flex items-center gap-3 rounded-xl border border-zinc-200 bg-white p-5 dark:border-zinc-700 dark:bg-zinc-900",
          className
        )}
      >
        <Loader2 className="h-5 w-5 shrink-0 animate-spin text-zinc-400" />
        <div>
          <p className="text-sm font-medium text-zinc-700 dark:text-zinc-200">
            Starting lead generation…
          </p>
          <p className="mt-0.5 text-xs text-zinc-400">
            Connecting to real-time job updates.
          </p>
        </div>
      </div>
    );
  }

  // ── In Progress ────────────────────────────────────────────────────────────

  if (state.phase === "in_progress") {
    const { progress, message } = state;
    const timeLabel = estimateRemainingLabel(progress, elapsedMs);

    return (
      <div
        role="status"
        aria-live="polite"
        className={cn(
          "space-y-3 rounded-xl border border-zinc-200 bg-white p-5 dark:border-zinc-700 dark:bg-zinc-900",
          className
        )}
      >
        <div className="flex items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 shrink-0 text-zinc-700 dark:text-zinc-300" />
            <p className="text-sm font-medium text-zinc-900 dark:text-zinc-100">
              Generating leads
            </p>
          </div>
          <span className="text-xs font-semibold tabular-nums text-zinc-600 dark:text-zinc-300">
            {progress}%
          </span>
        </div>

        <Progress value={progress} className="h-2" />

        <div className="flex items-center justify-between gap-2">
          <p className="truncate text-xs text-zinc-600 dark:text-zinc-300">
            {message}
          </p>
          <span className="flex shrink-0 items-center gap-1 text-xs text-zinc-400 dark:text-zinc-500">
            <Clock className="h-3 w-3" />
            {timeLabel}
          </span>
        </div>
      </div>
    );
  }

  // ── Completed ──────────────────────────────────────────────────────────────

  if (state.phase === "completed") {
    const summary = state.result.result;
    const totalFound = readNumericField(summary, "total_leads_found");
    const totalValid = readNumericField(summary, "total_leads_valid");
    const totalStored = readNumericField(summary, "total_leads_stored");
    const avgScore = readNumericField(summary, "average_lead_score");
    const durationSec = readNumericField(summary, "duration_seconds");

    return (
      <div
        role="status"
        aria-live="polite"
        className={cn(
          "space-y-3 rounded-xl border border-emerald-200 bg-emerald-50 p-5 dark:border-emerald-700/40 dark:bg-emerald-900/20",
          className
        )}
      >
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="h-5 w-5 shrink-0 text-emerald-600 dark:text-emerald-400" />
            <p className="text-sm font-semibold text-emerald-900 dark:text-emerald-100">
              Lead generation complete
            </p>
          </div>
          {onDismiss && (
            <Button
              type="button"
              variant="ghost"
              size="icon"
              aria-label="Dismiss completion notice"
              onClick={onDismiss}
              className="h-7 w-7 text-emerald-700 hover:text-emerald-900 dark:text-emerald-300"
            >
              <X className="h-4 w-4" />
            </Button>
          )}
        </div>

        <div className="grid grid-cols-2 gap-2 text-xs text-emerald-800 dark:text-emerald-200 sm:grid-cols-4">
          {totalStored !== null && (
            <div>
              <span className="block text-emerald-600 dark:text-emerald-400">
                Stored
              </span>
              <strong className="text-sm">{totalStored}</strong>
            </div>
          )}
          {totalValid !== null && (
            <div>
              <span className="block text-emerald-600 dark:text-emerald-400">
                Valid
              </span>
              <strong className="text-sm">{totalValid}</strong>
            </div>
          )}
          {totalFound !== null && (
            <div>
              <span className="block text-emerald-600 dark:text-emerald-400">
                Scraped
              </span>
              <strong className="text-sm">{totalFound}</strong>
            </div>
          )}
          {avgScore !== null && (
            <div>
              <span className="block text-emerald-600 dark:text-emerald-400">
                Avg Score
              </span>
              <strong className="text-sm">{avgScore}</strong>
            </div>
          )}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
          {durationSec !== null ? (
            <span className="text-xs text-emerald-700 dark:text-emerald-300">
              Finished in {Math.round(durationSec)}s
            </span>
          ) : (
            <span />
          )}
          <Link
            href="/leads"
            className="text-xs font-medium text-emerald-800 underline hover:text-emerald-950 dark:text-emerald-200"
          >
            View leads in CRM
          </Link>
        </div>
      </div>
    );
  }

  // ── Failed ─────────────────────────────────────────────────────────────────

  return (
    <div
      role="alert"
      className={cn(
        "space-y-2 rounded-xl border border-red-200 bg-red-50 p-5 dark:border-red-700/40 dark:bg-red-900/20",
        className
      )}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-2">
          <AlertTriangle className="h-5 w-5 shrink-0 text-red-500" />
          <p className="text-sm font-semibold text-red-900 dark:text-red-100">
            Lead generation failed
          </p>
        </div>
        {onDismiss && (
          <Button
            type="button"
            variant="ghost"
            size="icon"
            aria-label="Dismiss error notice"
            onClick={onDismiss}
            className="h-7 w-7 text-red-700 hover:text-red-900 dark:text-red-300"
          >
            <X className="h-4 w-4" />
          </Button>
        )}
      </div>
      <p className="text-xs text-red-700 dark:text-red-300">
        {state.error || "An unexpected error occurred while generating leads."}
      </p>
    </div>
  );
}
