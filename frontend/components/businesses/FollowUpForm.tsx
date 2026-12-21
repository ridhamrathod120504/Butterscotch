"use client";

/**
 * FollowUpForm
 *
 * Renders a dynamic follow-up questionnaire for a business profile whose
 * quality_score is below 75 or that has critical fields missing (Req 7.1).
 *
 * Features:
 * - Fetches questions from GET /api/v1/businesses/:id/follow-up
 * - Renders up to 10 dynamic fields (text | textarea | select) (Req 7.3)
 * - Marks mandatory fields with a red asterisk (Req 7.3)
 * - Warns the user when skipping optional fields (Req 7.6)
 * - Enforces a maximum of 1 follow-up round (Req 7.7)
 * - POSTs answers to /api/v1/businesses/:id/follow-up and calls onComplete
 */

import React, { useCallback, useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, Loader2, HelpCircle } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { cn } from "@/lib/utils";

// ─── Types ────────────────────────────────────────────────────────────────────

export interface FollowUpQuestion {
  id: string;
  field_name: string;
  question: string;
  is_mandatory: boolean;
  field_type: "text" | "textarea" | "select";
  options?: string[];
  placeholder?: string;
}

interface FollowUpQuestionsResponse {
  questions: FollowUpQuestion[];
}

interface FollowUpSubmitResponse {
  business: Record<string, unknown>;
}

export interface FollowUpFormProps {
  /** The business ID whose follow-up questions will be fetched and answered. */
  businessId: string;
  /**
   * Called after the user successfully submits their answers.
   * Receives the updated business object returned by the backend.
   */
  onComplete?: (business: Record<string, unknown>) => void;
  /**
   * Optional: if already known from the parent that a follow-up round has
   * been completed, pass `true` to render the "already completed" state
   * immediately without an extra fetch.
   */
  followUpCompleted?: boolean;
}

// ─── Helper components ────────────────────────────────────────────────────────

function FieldError({ message }: { message?: string }) {
  if (!message) return null;
  return (
    <p role="alert" className="mt-1 text-xs text-red-500">
      {message}
    </p>
  );
}

function OptionalSkipWarning({ visible }: { visible: boolean }) {
  if (!visible) return null;
  return (
    <p className="mt-1 flex items-center gap-1.5 text-xs text-amber-600 dark:text-amber-400">
      <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
      Leaving optional fields blank may reduce lead quality.
    </p>
  );
}

// ─── Individual field renderer ────────────────────────────────────────────────

interface QuestionFieldProps {
  question: FollowUpQuestion;
  value: string;
  error?: string;
  onChange: (value: string) => void;
  onBlur: () => void;
  showSkipWarning: boolean;
}

function QuestionField({
  question,
  value,
  error,
  onChange,
  onBlur,
  showSkipWarning,
}: QuestionFieldProps) {
  const fieldId = `follow-up-${question.id}`;

  return (
    <div className="space-y-1.5">
      {/* Label row */}
      <div className="flex items-start justify-between gap-2">
        <Label htmlFor={fieldId} className="text-sm font-medium leading-snug">
          {question.question}
          {question.is_mandatory && (
            <span className="ml-1 text-red-500" aria-label="required">
              *
            </span>
          )}
        </Label>
        {!question.is_mandatory && (
          <Badge
            variant="secondary"
            className="shrink-0 text-xs font-normal text-zinc-500"
          >
            Optional
          </Badge>
        )}
      </div>

      {/* Input control */}
      {question.field_type === "textarea" ? (
        <Textarea
          id={fieldId}
          rows={3}
          placeholder={question.placeholder ?? ""}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          onBlur={onBlur}
          aria-invalid={!!error}
          aria-required={question.is_mandatory}
          className={cn(error && "border-red-400 focus-visible:ring-red-400")}
        />
      ) : question.field_type === "select" && question.options?.length ? (
        <Select
          id={fieldId}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          onBlur={onBlur}
          aria-invalid={!!error}
          aria-required={question.is_mandatory}
          className={cn(error && "border-red-400 focus-visible:ring-red-400")}
        >
          <option value="">Select an option…</option>
          {question.options.map((opt) => (
            <option key={opt} value={opt}>
              {opt}
            </option>
          ))}
        </Select>
      ) : (
        <Input
          id={fieldId}
          type="text"
          placeholder={question.placeholder ?? ""}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          onBlur={onBlur}
          aria-invalid={!!error}
          aria-required={question.is_mandatory}
          className={cn(error && "border-red-400 focus-visible:ring-red-400")}
        />
      )}

      <FieldError message={error} />
      <OptionalSkipWarning visible={showSkipWarning} />
    </div>
  );
}

// ─── Main component ───────────────────────────────────────────────────────────

type LoadState = "idle" | "loading" | "loaded" | "error";
type SubmitState = "idle" | "submitting" | "success" | "error";

export function FollowUpForm({
  businessId,
  onComplete,
  followUpCompleted = false,
}: FollowUpFormProps) {
  // ── State ──────────────────────────────────────────────────────────────────

  const [loadState, setLoadState] = useState<LoadState>("idle");
  const [submitState, setSubmitState] = useState<SubmitState>("idle");
  const [loadError, setLoadError] = useState<string | null>(null);
  const [submitError, setSubmitError] = useState<string | null>(null);

  const [questions, setQuestions] = useState<FollowUpQuestion[]>([]);
  // Answers keyed by question.id
  const [answers, setAnswers] = useState<Record<string, string>>({});
  // Which optional fields the user blurred without entering a value
  const [touchedEmpty, setTouchedEmpty] = useState<Set<string>>(new Set());
  // Validation errors keyed by question.id
  const [errors, setErrors] = useState<Record<string, string>>({});

  // Enforce max 1 follow-up round: track whether this round is done
  const [roundCompleted, setRoundCompleted] = useState(followUpCompleted);

  // ── Fetch questions ────────────────────────────────────────────────────────

  const fetchQuestions = useCallback(async () => {
    setLoadState("loading");
    setLoadError(null);
    try {
      const data = await api.get<FollowUpQuestionsResponse>(
        `/api/v1/businesses/${businessId}/follow-up`
      );
      // Backend may return up to 10 questions per design; cap defensively
      setQuestions(data.questions.slice(0, 10));
      // Initialise all answers to empty strings
      const initial: Record<string, string> = {};
      data.questions.slice(0, 10).forEach((q) => {
        initial[q.id] = "";
      });
      setAnswers(initial);
      setLoadState("loaded");
    } catch (err) {
      const message =
        err instanceof ApiError
          ? err.message
          : "Failed to load follow-up questions. Please try again.";
      setLoadError(message);
      setLoadState("error");
    }
  }, [businessId]);

  useEffect(() => {
    if (!roundCompleted) {
      fetchQuestions();
    }
  }, [fetchQuestions, roundCompleted]);

  // ── Field interaction ──────────────────────────────────────────────────────

  function handleChange(questionId: string, value: string) {
    setAnswers((prev) => ({ ...prev, [questionId]: value }));
    // Clear error as the user types
    if (errors[questionId]) {
      setErrors((prev) => {
        const next = { ...prev };
        delete next[questionId];
        return next;
      });
    }
    // Clear skip warning once the user starts filling in
    if (value.trim() !== "") {
      setTouchedEmpty((prev) => {
        const next = new Set(prev);
        next.delete(questionId);
        return next;
      });
    }
  }

  function handleBlur(question: FollowUpQuestion) {
    const value = answers[question.id] ?? "";
    if (!question.is_mandatory && value.trim() === "") {
      // Show skip warning for optional fields left blank on blur
      setTouchedEmpty((prev) => new Set(prev).add(question.id));
    }
  }

  // ── Validation ─────────────────────────────────────────────────────────────

  function validate(): boolean {
    const newErrors: Record<string, string> = {};
    for (const q of questions) {
      const value = (answers[q.id] ?? "").trim();
      if (q.is_mandatory && value === "") {
        newErrors[q.id] = "This field is required.";
      }
    }
    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  }

  // ── Submit ─────────────────────────────────────────────────────────────────

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();

    // Mark all optional blank fields as touched to surface warnings
    const newTouched = new Set(touchedEmpty);
    questions.forEach((q) => {
      if (!q.is_mandatory && (answers[q.id] ?? "").trim() === "") {
        newTouched.add(q.id);
      }
    });
    setTouchedEmpty(newTouched);

    if (!validate()) return;

    setSubmitState("submitting");
    setSubmitError(null);

    try {
      // Send only non-empty answers; include mandatory empty ones (validation
      // above ensures they are filled, but guard anyway).
      const payload: Record<string, string> = {};
      for (const q of questions) {
        const val = (answers[q.id] ?? "").trim();
        if (val !== "") {
          payload[q.field_name] = val;
        }
      }

      const data = await api.post<FollowUpSubmitResponse>(
        `/api/v1/businesses/${businessId}/follow-up`,
        { answers: payload }
      );

      setSubmitState("success");
      // Enforce max 1 follow-up round: mark as completed
      setRoundCompleted(true);
      onComplete?.(data.business);
    } catch (err) {
      const message =
        err instanceof ApiError
          ? err.message
          : "Failed to submit answers. Please try again.";
      setSubmitError(message);
      setSubmitState("error");
    }
  }

  // ── Derived flags ──────────────────────────────────────────────────────────

  const isSubmitting = submitState === "submitting";
  const skippedOptionalCount = questions.filter(
    (q) => !q.is_mandatory && (answers[q.id] ?? "").trim() === ""
  ).length;

  // ── Render: already completed ──────────────────────────────────────────────

  if (roundCompleted) {
    return (
      <Card>
        <CardContent className="flex flex-col items-center gap-3 py-10 text-center">
          <CheckCircle2 className="h-10 w-10 text-green-500" />
          <div>
            <p className="font-semibold text-zinc-900 dark:text-zinc-50">
              Follow-up complete
            </p>
            <p className="mt-1 text-sm text-zinc-500">
              Your answers have been submitted. The business profile is being
              updated — this usually takes under a minute.
            </p>
          </div>
        </CardContent>
      </Card>
    );
  }

  // ── Render: loading ────────────────────────────────────────────────────────

  if (loadState === "idle" || loadState === "loading") {
    return (
      <Card>
        <CardContent className="flex items-center justify-center gap-2 py-10 text-sm text-zinc-500">
          <Loader2 className="h-4 w-4 animate-spin" />
          Loading follow-up questions…
        </CardContent>
      </Card>
    );
  }

  // ── Render: load error ─────────────────────────────────────────────────────

  if (loadState === "error") {
    return (
      <Card>
        <CardContent className="flex flex-col items-center gap-3 py-10 text-center">
          <AlertTriangle className="h-8 w-8 text-red-500" />
          <p className="text-sm text-zinc-700 dark:text-zinc-300">
            {loadError}
          </p>
          <Button variant="outline" size="sm" onClick={fetchQuestions}>
            Retry
          </Button>
        </CardContent>
      </Card>
    );
  }

  // ── Render: empty questions ────────────────────────────────────────────────

  if (questions.length === 0) {
    return (
      <Card>
        <CardContent className="flex items-center justify-center gap-2 py-10 text-sm text-zinc-500">
          <HelpCircle className="h-4 w-4" />
          No follow-up questions are needed for this business profile.
        </CardContent>
      </Card>
    );
  }

  // ── Render: form ───────────────────────────────────────────────────────────

  const mandatoryCount = questions.filter((q) => q.is_mandatory).length;
  const optionalCount = questions.length - mandatoryCount;

  return (
    <Card>
      <CardHeader>
        <div className="flex items-start justify-between gap-3">
          <div>
            <CardTitle>A few more details</CardTitle>
            <CardDescription className="mt-1">
              Help us fill in missing information to improve your lead quality.
            </CardDescription>
          </div>
          <Badge variant="secondary" className="shrink-0 text-xs">
            {questions.length} question{questions.length !== 1 ? "s" : ""}
          </Badge>
        </div>

        {/* Summary badges */}
        <div className="mt-3 flex flex-wrap gap-2">
          {mandatoryCount > 0 && (
            <span className="inline-flex items-center gap-1 rounded-full bg-red-50 px-2.5 py-0.5 text-xs font-medium text-red-700 dark:bg-red-900/20 dark:text-red-400">
              <span className="text-red-500">*</span>
              {mandatoryCount} required
            </span>
          )}
          {optionalCount > 0 && (
            <span className="inline-flex items-center gap-1 rounded-full bg-zinc-100 px-2.5 py-0.5 text-xs font-medium text-zinc-600 dark:bg-zinc-800 dark:text-zinc-400">
              {optionalCount} optional
            </span>
          )}
        </div>
      </CardHeader>

      <form onSubmit={handleSubmit} noValidate>
        <CardContent className="space-y-6">
          {questions.map((question) => (
            <QuestionField
              key={question.id}
              question={question}
              value={answers[question.id] ?? ""}
              error={errors[question.id]}
              onChange={(val) => handleChange(question.id, val)}
              onBlur={() => handleBlur(question)}
              showSkipWarning={
                !question.is_mandatory &&
                touchedEmpty.has(question.id) &&
                (answers[question.id] ?? "").trim() === ""
              }
            />
          ))}

          {/* Global skip warning when multiple optional fields are blank */}
          {skippedOptionalCount > 0 && (
            <div className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-800 dark:border-amber-700/40 dark:bg-amber-900/20 dark:text-amber-300">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>
                You are skipping{" "}
                <strong>
                  {skippedOptionalCount} optional field
                  {skippedOptionalCount !== 1 ? "s" : ""}
                </strong>
                . Providing more detail improves the accuracy and quality of
                generated leads.
              </span>
            </div>
          )}

          {/* Submit error */}
          {submitError && (
            <div className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700 dark:border-red-700/40 dark:bg-red-900/20 dark:text-red-400">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
              {submitError}
            </div>
          )}
        </CardContent>

        <CardFooter className="flex items-center justify-between border-t border-zinc-100 dark:border-zinc-700">
          <p className="text-xs text-zinc-400">
            Maximum 1 follow-up round per business profile.
          </p>
          <Button type="submit" disabled={isSubmitting}>
            {isSubmitting ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                Submitting…
              </>
            ) : (
              <>
                <CheckCircle2 className="h-4 w-4" />
                Submit answers
              </>
            )}
          </Button>
        </CardFooter>
      </form>
    </Card>
  );
}
