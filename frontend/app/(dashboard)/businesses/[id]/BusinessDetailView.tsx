"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import {
  ArrowLeft,
  Building2,
  CheckCircle2,
  Clock,
  ExternalLink,
  Loader2,
  AlertTriangle,
  Zap,
} from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { FollowUpForm } from "@/components/businesses/FollowUpForm";

// ─── Types ────────────────────────────────────────────────────────────────────

interface Business {
  id: string;
  company_name: string;
  industry?: string;
  enrichment_status:
    | "pending"
    | "enriching"
    | "needs_followup"
    | "complete"
    | "completed"
    | "failed"
    | "incomplete";
  quality_score?: number;
  website_url?: string;
  follow_up_completed?: boolean;
  created_at: string;
  updated_at: string;
  value_proposition?: string;
  primary_offerings?: string[];
  geographic_focus?: string[];
}

interface BusinessResponse {
  business: Business;
}

// ─── Helpers ──────────────────────────────────────────────────────────────────

function statusLabel(status: Business["enrichment_status"]): string {
  const labels: Record<string, string> = {
    pending: "Pending",
    enriching: "Enriching…",
    needs_followup: "Needs follow-up",
    complete: "Complete",
    completed: "Complete",
    failed: "Failed",
    incomplete: "Incomplete",
  };
  return labels[status] ?? status;
}

function statusVariant(
  status: Business["enrichment_status"]
): "default" | "secondary" | "destructive" | "outline" {
  if (status === "complete" || status === "completed") return "default";
  if (status === "needs_followup" || status === "incomplete" || status === "failed")
    return "destructive";
  if (status === "enriching") return "secondary";
  return "outline";
}

function QualityScoreBar({ score }: { score?: number }) {
  if (score == null) return null;
  const color =
    score >= 75
      ? "bg-green-500"
      : score >= 50
      ? "bg-amber-500"
      : "bg-red-500";

  return (
    <div className="space-y-1">
      <div className="flex items-center justify-between text-xs text-zinc-500">
        <span>Profile quality</span>
        <span className="font-medium tabular-nums text-zinc-900 dark:text-zinc-50">
          {score}/100
        </span>
      </div>
      <div className="h-2 overflow-hidden rounded-full bg-zinc-100 dark:bg-zinc-800">
        <div
          className={`h-full rounded-full transition-all ${color}`}
          style={{ width: `${score}%` }}
        />
      </div>
      {score < 75 && (
        <p className="text-xs text-amber-600 dark:text-amber-400">
          Quality below 75 — follow-up questions will help improve lead
          generation.
        </p>
      )}
    </div>
  );
}

// ─── Main view ────────────────────────────────────────────────────────────────

export function BusinessDetailView() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const businessId = params.id;

  const [business, setBusiness] = useState<Business | null>(null);
  const [loadState, setLoadState] = useState<"loading" | "loaded" | "error">(
    "loading"
  );
  const [loadError, setLoadError] = useState<string | null>(null);

  const fetchBusiness = useCallback(async () => {
    setLoadState("loading");
    setLoadError(null);
    try {
      const data = await api.get<BusinessResponse | Business>(
        `/api/v1/businesses/${businessId}`
      );
      setBusiness("business" in data ? data.business : data);
      setLoadState("loaded");
    } catch (err) {
      const message =
        err instanceof ApiError
          ? err.message
          : "Failed to load business details. Please try again.";
      setLoadError(message);
      setLoadState("error");
    }
  }, [businessId]);

  useEffect(() => {
    fetchBusiness();
  }, [fetchBusiness]);

  // Poll every 5s while enrichment is running so detail page updates automatically
  useEffect(() => {
    if (
      business?.enrichment_status !== "enriching" &&
      business?.enrichment_status !== "pending"
    ) {
      return;
    }
    const timer = setInterval(async () => {
      try {
        const data = await api.get<BusinessResponse | Business>(
          `/api/v1/businesses/${businessId}`
        );
        const next = "business" in data ? data.business : data;
        setBusiness(next);
      } catch {
        // ignore transient poll errors
      }
    }, 5000);
    return () => clearInterval(timer);
  }, [business?.enrichment_status, businessId]);

  function handleFollowUpComplete(updatedBusiness: Record<string, unknown>) {
    setBusiness((prev) =>
      prev
        ? {
            ...prev,
            ...(updatedBusiness as Partial<Business>),
            follow_up_completed: true,
            enrichment_status: "complete",
          }
        : prev
    );
  }

  if (loadState === "loading") {
    return (
      <div className="flex h-64 items-center justify-center gap-2 text-sm text-zinc-500">
        <Loader2 className="h-5 w-5 animate-spin" />
        Loading business profile…
      </div>
    );
  }

  if (loadState === "error" || !business) {
    return (
      <div className="mx-auto max-w-xl space-y-4 py-10 text-center">
        <AlertTriangle className="mx-auto h-10 w-10 text-red-500" />
        <p className="text-sm text-zinc-700 dark:text-zinc-300">
          {loadError ?? "Business not found."}
        </p>
        <div className="flex justify-center gap-3">
          <Button variant="outline" onClick={() => router.back()}>
            Go back
          </Button>
          <Button onClick={fetchBusiness}>Retry</Button>
        </div>
      </div>
    );
  }

  const needsFollowUp =
    business.enrichment_status === "needs_followup" ||
    (business.quality_score != null && business.quality_score < 75);

  return (
    <div className="mx-auto w-full max-w-3xl space-y-6 px-4 py-6 sm:px-6">
      {/* Back button + heading */}
      <div>
        <button
          type="button"
          onClick={() => router.back()}
          className="mb-4 flex items-center gap-1 text-sm text-zinc-500 hover:text-zinc-900 dark:hover:text-zinc-100"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to businesses
        </button>

        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border border-zinc-200 bg-white dark:border-zinc-700 dark:bg-zinc-800">
              <Building2 className="h-5 w-5 text-zinc-500" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-zinc-900 dark:text-zinc-50">
                {business.company_name}
              </h1>
              {business.industry && (
                <p className="text-sm text-zinc-500">{business.industry}</p>
              )}
            </div>
          </div>

          <Badge variant={statusVariant(business.enrichment_status)}>
            {business.enrichment_status === "enriching" && (
              <Loader2 className="mr-1 h-3 w-3 animate-spin" />
            )}
            {business.enrichment_status === "complete" && (
              <CheckCircle2 className="mr-1 h-3 w-3" />
            )}
            {business.enrichment_status === "needs_followup" && (
              <AlertTriangle className="mr-1 h-3 w-3" />
            )}
            {statusLabel(business.enrichment_status)}
          </Badge>
        </div>
      </div>

      {/* Profile overview card */}
      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-base">Profile Overview</CardTitle>
          {business.website_url && (
            <CardDescription>
              <a
                href={business.website_url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 text-xs text-zinc-500 underline hover:text-zinc-900 dark:hover:text-zinc-100"
              >
                {business.website_url}
                <ExternalLink className="h-3 w-3" />
              </a>
            </CardDescription>
          )}
        </CardHeader>
        <CardContent className="space-y-4">
          <QualityScoreBar score={business.quality_score} />

          {business.value_proposition && (
            <div>
              <p className="mb-0.5 text-xs font-medium uppercase tracking-wide text-zinc-400">
                Value Proposition
              </p>
              <p className="text-sm text-zinc-700 dark:text-zinc-300">
                {business.value_proposition}
              </p>
            </div>
          )}

          <div className="grid gap-4 sm:grid-cols-2">
            {business.primary_offerings &&
              (Array.isArray(business.primary_offerings)
                ? business.primary_offerings.length > 0
                : Boolean(business.primary_offerings)) && (
                <div>
                  <p className="mb-1.5 text-xs font-medium uppercase tracking-wide text-zinc-400">
                    Offerings
                  </p>
                  <ul className="space-y-0.5">
                    {(Array.isArray(business.primary_offerings)
                      ? business.primary_offerings
                      : [String(business.primary_offerings)]
                    ).map((o) => (
                      <li
                        key={o}
                        className="flex items-center gap-1.5 text-sm text-zinc-700 dark:text-zinc-300"
                      >
                        <Zap className="h-3 w-3 text-zinc-400" />
                        {o}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

            {business.geographic_focus &&
              business.geographic_focus.length > 0 && (
                <div>
                  <p className="mb-1.5 text-xs font-medium uppercase tracking-wide text-zinc-400">
                    Geographic Focus
                  </p>
                  <div className="flex flex-wrap gap-1.5">
                    {business.geographic_focus.map((g) => (
                      <Badge key={g} variant="secondary" className="text-xs">
                        {g}
                      </Badge>
                    ))}
                  </div>
                </div>
              )}
          </div>

          {/* Timestamps */}
          <div className="flex flex-wrap gap-4 border-t border-zinc-100 pt-3 text-xs text-zinc-400 dark:border-zinc-700">
            <span className="flex items-center gap-1">
              <Clock className="h-3 w-3" />
              Created{" "}
              {new Date(business.created_at).toLocaleDateString(undefined, {
                year: "numeric",
                month: "short",
                day: "numeric",
              })}
            </span>
            {business.updated_at !== business.created_at && (
              <span className="flex items-center gap-1">
                <Clock className="h-3 w-3" />
                Updated{" "}
                {new Date(business.updated_at).toLocaleDateString(undefined, {
                  year: "numeric",
                  month: "short",
                  day: "numeric",
                })}
              </span>
            )}
          </div>
        </CardContent>
      </Card>

      {/* Follow-up form — shown when quality_score < 75 or status = needs_followup (Req 7.1) */}
      {needsFollowUp && (
        <section aria-labelledby="followup-heading">
          <h2
            id="followup-heading"
            className="mb-3 text-sm font-semibold text-zinc-900 dark:text-zinc-50"
          >
            Follow-up Questions
          </h2>
          <FollowUpForm
            businessId={businessId}
            followUpCompleted={business.follow_up_completed ?? false}
            onComplete={handleFollowUpComplete}
          />
        </section>
      )}
    </div>
  );
}
