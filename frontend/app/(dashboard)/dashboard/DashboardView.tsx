"use client";

/**
 * DashboardView — interactive dashboard home page.
 *
 * Requirements: 30.1 – 30.7
 *
 * Features:
 *  - Stats cards: total leads, new leads, hot leads, warm leads (Req 30.2)
 *  - Business profile completion status (Req 30.4)
 *  - Enrichment progress indicator via WebSocket when enriching (Req 30.5)
 *  - "Generate Leads" quick action button (Req 30.6)
 *  - Recent lead generation batches table (Req 30.3)
 *  - Empty state when no business exists (guides user to create one)
 *  - Graceful mock-data fallback when backend endpoints are unavailable
 */

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowRight,
  Building2,
  CheckCircle2,
  Clock,
  Flame,
  Loader2,
  Plus,
  RefreshCw,
  Sparkles,
  TrendingUp,
  Users,
  Zap,
} from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { useWorkspaceStore } from "@/stores/workspaceStore";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { EnrichmentProgress } from "@/components/businesses/EnrichmentProgress";

// ─── API response types ───────────────────────────────────────────────────────

interface LeadStats {
  total: number;
  new_leads: number;
  hot: number;
  warm: number;
}

interface BusinessSummary {
  id: string;
  company_name: string;
  industry?: string;
  enrichment_status: "pending" | "enriching" | "completed" | "pending_followup" | string;
  quality_score?: number;
  job_id?: string; // present while enriching
}

interface BatchSummary {
  id: string;
  status: "pending" | "in_progress" | "completed" | "failed" | string;
  total_leads_found: number;
  total_leads_stored: number;
  average_lead_score?: number;
  cost_usd?: number;
  started_at?: string;
  completed_at?: string;
}

interface DashboardData {
  stats: LeadStats;
  business: BusinessSummary | null;
  recentBatches: BatchSummary[];
}

// ─── Mock fallback ────────────────────────────────────────────────────────────

/** Used when the backend is not yet fully implemented. */
const MOCK_DATA: DashboardData = {
  stats: { total: 0, new_leads: 0, hot: 0, warm: 0 },
  business: null,
  recentBatches: [],
};

// ─── Data fetching ────────────────────────────────────────────────────────────

async function fetchDashboardData(workspaceId?: string): Promise<DashboardData> {
  const params = workspaceId ? `?workspace_id=${encodeURIComponent(workspaceId)}` : "";

  let businessesRes: { businesses: BusinessSummary[] };
  try {
    businessesRes = await api.get<{ businesses: BusinessSummary[] }>(
      `/api/v1/businesses/${params}`
    );
  } catch (err) {
    // If the persisted workspace_id belongs to a previous account (403), fall back to user's default
    if (err instanceof ApiError && err.status === 403 && workspaceId) {
      businessesRes = await api.get<{ businesses: BusinessSummary[] }>(
        "/api/v1/businesses/"
      );
    } else {
      throw err;
    }
  }
  const business = businessesRes.businesses?.[0] ?? null;

  if (!business) {
    return {
      stats: { total: 0, new_leads: 0, hot: 0, warm: 0 },
      business: null,
      recentBatches: [],
    };
  }

  const [leadsResult, batchesResult] = await Promise.allSettled([
    api.get<{
      leads: Array<{ pipeline_stage?: string; lead_tier?: string }>;
      total_count: number;
    }>(`/api/v1/leads?business_id=${business.id}&limit=100`),
    api.get<{ batches: BatchSummary[] }>(
      `/api/v1/leads/batches?business_id=${business.id}`
    ),
  ]);

  let stats: LeadStats = { total: 0, new_leads: 0, hot: 0, warm: 0 };
  if (leadsResult.status === "fulfilled") {
    const leads = leadsResult.value.leads ?? [];
    stats = {
      total: leadsResult.value.total_count ?? leads.length,
      new_leads: leads.filter((l) => l.pipeline_stage === "new").length,
      hot: leads.filter((l) => l.lead_tier === "hot").length,
      warm: leads.filter((l) => l.lead_tier === "warm").length,
    };
  }

  const recentBatches =
    batchesResult.status === "fulfilled"
      ? (batchesResult.value.batches ?? []).slice(0, 5)
      : [];

  return { stats, business, recentBatches };
}

// ─── Main component ───────────────────────────────────────────────────────────

export function DashboardView() {
  const { currentWorkspace } = useWorkspaceStore();

  const [data, setData] = useState<DashboardData>(MOCK_DATA);
  const [loadState, setLoadState] = useState<"loading" | "loaded" | "error">("loading");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoadState("loading");
    setErrorMsg(null);
    try {
      const result = await fetchDashboardData(currentWorkspace?.id);
      setData(result);
      setLoadState("loaded");
    } catch (err) {
      // Show stale/mock data with an error banner instead of a blank page
      setData(MOCK_DATA);
      setLoadState("error");
      setErrorMsg(
        err instanceof ApiError
          ? err.message
          : "Could not load dashboard data. Showing defaults."
      );
    }
  }, [currentWorkspace?.id]);

  useEffect(() => {
    load();
  }, [load]);

  const { stats, business, recentBatches } = data;
  const isEnriching = business?.enrichment_status === "enriching";

  // Poll every 5s while enrichment is running so UI updates even if WebSocket drops
  useEffect(() => {
    if (
      business?.enrichment_status !== "enriching" &&
      business?.enrichment_status !== "pending"
    ) {
      return;
    }
    const timer = setInterval(() => {
      fetchDashboardData(currentWorkspace?.id)
        .then((res) => setData(res))
        .catch(() => {});
    }, 5000);
    return () => clearInterval(timer);
  }, [business?.enrichment_status, currentWorkspace?.id]);

  return (
    <div className="space-y-6">
      {/* ── Page header ────────────────────────────────────────────────────── */}
      <div className="flex items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-zinc-900 dark:text-zinc-50">
            Dashboard
          </h1>
          <p className="mt-1 text-sm text-zinc-500">
            {currentWorkspace?.name
              ? `Overview for ${currentWorkspace.name}`
              : "Your lead generation overview"}
          </p>
        </div>

        <Button
          onClick={load}
          variant="ghost"
          size="sm"
          aria-label="Refresh dashboard"
          disabled={loadState === "loading"}
          className="gap-1.5"
        >
          <RefreshCw
            className={`h-4 w-4 ${loadState === "loading" ? "animate-spin" : ""}`}
          />
          Refresh
        </Button>
      </div>

      {/* ── Error banner ───────────────────────────────────────────────────── */}
      {loadState === "error" && errorMsg && (
        <div className="flex items-center gap-2 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800 dark:border-amber-700/40 dark:bg-amber-900/20 dark:text-amber-200">
          <AlertTriangle className="h-4 w-4 shrink-0" />
          {errorMsg}
        </div>
      )}

      {/* ── Enrichment progress (WebSocket) ────────────────────────────────── */}
      {isEnriching && business?.job_id && (
        <EnrichmentProgress
          jobId={business.job_id}
          onComplete={() => load()} // refresh data when enrichment finishes
        />
      )}

      {/* ── Stats cards ────────────────────────────────────────────────────── */}
      <section aria-label="Lead statistics">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <StatsCard
            title="Total Leads"
            value={stats.total}
            icon={<Users className="h-4 w-4" />}
            loading={loadState === "loading"}
          />
          <StatsCard
            title="New Leads"
            value={stats.new_leads}
            icon={<TrendingUp className="h-4 w-4" />}
            loading={loadState === "loading"}
            highlight="blue"
          />
          <StatsCard
            title="Hot Leads"
            value={stats.hot}
            icon={<Flame className="h-4 w-4" />}
            loading={loadState === "loading"}
            highlight="red"
          />
          <StatsCard
            title="Warm Leads"
            value={stats.warm}
            icon={<Sparkles className="h-4 w-4" />}
            loading={loadState === "loading"}
            highlight="amber"
          />
        </div>
      </section>

      {/* ── Business profile + generate leads ──────────────────────────────── */}
      <div className="grid gap-4 lg:grid-cols-3">
        {/* Business profile status */}
        <div className="lg:col-span-2">
          <BusinessProfileCard
            business={business}
            loading={loadState === "loading"}
          />
        </div>

        {/* Generate leads quick action */}
        <GenerateLeadsCard business={business} />
      </div>

      {/* ── Recent batches ──────────────────────────────────────────────────── */}
      <RecentBatchesCard batches={recentBatches} loading={loadState === "loading"} />
    </div>
  );
}

// ─── Stats card ───────────────────────────────────────────────────────────────

type Highlight = "blue" | "red" | "amber";

interface StatsCardProps {
  title: string;
  value: number;
  icon: React.ReactNode;
  loading: boolean;
  highlight?: Highlight;
}

const HIGHLIGHT_CLASSES: Record<Highlight, string> = {
  blue: "text-blue-600 dark:text-blue-400",
  red: "text-red-600 dark:text-red-400",
  amber: "text-amber-600 dark:text-amber-400",
};

function StatsCard({ title, value, icon, loading, highlight }: StatsCardProps) {
  return (
    <Card>
      <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
        <CardTitle className="text-sm font-medium text-zinc-600 dark:text-zinc-400">
          {title}
        </CardTitle>
        <span className="text-zinc-400">{icon}</span>
      </CardHeader>
      <CardContent>
        {loading ? (
          <div className="h-8 w-16 animate-pulse rounded bg-zinc-200 dark:bg-zinc-700" />
        ) : (
          <p
            className={`text-3xl font-bold tabular-nums ${
              highlight ? HIGHLIGHT_CLASSES[highlight] : "text-zinc-900 dark:text-zinc-50"
            }`}
          >
            {value.toLocaleString()}
          </p>
        )}
      </CardContent>
    </Card>
  );
}

// ─── Business profile card ────────────────────────────────────────────────────

function BusinessProfileCard({
  business,
  loading,
}: {
  business: BusinessSummary | null;
  loading: boolean;
}) {
  if (loading) {
    return (
      <Card className="h-full">
        <CardHeader>
          <CardTitle className="text-base">Business Profile</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="h-4 w-48 animate-pulse rounded bg-zinc-200 dark:bg-zinc-700" />
          <div className="h-2 w-full animate-pulse rounded bg-zinc-200 dark:bg-zinc-700" />
          <div className="h-4 w-32 animate-pulse rounded bg-zinc-200 dark:bg-zinc-700" />
        </CardContent>
      </Card>
    );
  }

  if (!business) {
    return (
      <Card className="h-full">
        <CardHeader>
          <CardTitle className="text-base">Business Profile</CardTitle>
          <CardDescription>
            No business profile found. Create one to start generating leads.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Button asChild>
            <Link href="/businesses/new">
              <Plus className="h-4 w-4" />
              Create business profile
            </Link>
          </Button>
        </CardContent>
      </Card>
    );
  }

  const qualityScore = business.quality_score;
  const status = business.enrichment_status;

  return (
    <Card className="h-full">
      <CardHeader>
        <div className="flex items-start justify-between gap-2">
          <div>
            <CardTitle className="text-base">{business.company_name}</CardTitle>
            {business.industry && (
              <CardDescription className="mt-0.5">
                {business.industry}
              </CardDescription>
            )}
          </div>
          <EnrichmentStatusBadge status={status} />
        </div>
      </CardHeader>
      <CardContent className="space-y-4">
        {/* Quality score progress bar */}
        {qualityScore != null && (
          <div className="space-y-1.5">
            <div className="flex items-center justify-between text-xs text-zinc-500">
              <span>Profile quality</span>
              <span
                className={
                  qualityScore >= 75
                    ? "font-medium text-green-600"
                    : qualityScore >= 50
                    ? "font-medium text-amber-600"
                    : "font-medium text-red-600"
                }
              >
                {qualityScore}/100
              </span>
            </div>
            <Progress value={qualityScore} className="h-2" />
          </div>
        )}

        {/* Enriching — inline progress note */}
        {status === "enriching" && (
          <p className="text-xs text-zinc-500">
            Enrichment is running in the background. Check the progress
            indicator above.
          </p>
        )}

        {/* Follow-up needed */}
        {status === "pending_followup" && (
          <div className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2.5 text-xs text-amber-800 dark:border-amber-700/40 dark:bg-amber-900/20 dark:text-amber-200">
            <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
            <span>
              Follow-up questions are required to improve your profile quality.{" "}
              <Link
                href={`/businesses/${business.id}`}
                className="font-medium underline underline-offset-2"
              >
                Answer now →
              </Link>
            </span>
          </div>
        )}

        {/* Completed with low quality */}
        {status === "completed" && qualityScore != null && qualityScore < 75 && (
          <div className="flex items-start gap-2 rounded-lg border border-zinc-200 bg-zinc-50 px-3 py-2.5 text-xs text-zinc-600 dark:border-zinc-700 dark:bg-zinc-800 dark:text-zinc-400">
            <TrendingUp className="mt-0.5 h-3.5 w-3.5 shrink-0" />
            <span>
              Adding more details can improve your lead quality.{" "}
              <Link
                href={`/businesses/${business.id}`}
                className="font-medium underline underline-offset-2"
              >
                Edit profile
              </Link>
            </span>
          </div>
        )}

        <Button asChild variant="outline" size="sm">
          <Link href={`/businesses/${business.id}`}>
            View full profile
            <ArrowRight className="ml-1.5 h-3.5 w-3.5" />
          </Link>
        </Button>
      </CardContent>
    </Card>
  );
}

// ─── Generate leads card ──────────────────────────────────────────────────────

function GenerateLeadsCard({ business }: { business: BusinessSummary | null }) {
  const canGenerate =
    business &&
    (business.enrichment_status === "completed" ||
      business.enrichment_status === "pending_followup");

  return (
    <Card className="flex h-full flex-col">
      <CardHeader>
        <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-zinc-900 dark:bg-zinc-50">
          <Zap className="h-5 w-5 text-white dark:text-zinc-900" />
        </div>
        <CardTitle className="mt-3 text-base">Generate Leads</CardTitle>
        <CardDescription>
          {!business
            ? "Create a business profile first, then generate leads automatically."
            : canGenerate
            ? "Start a new lead generation run for your business."
            : "Your business profile is being enriched. Lead generation will be available once complete."}
        </CardDescription>
      </CardHeader>
      <CardContent className="mt-auto">
        {!business ? (
          <Button asChild className="w-full">
            <Link href="/businesses/new">
              <Plus className="h-4 w-4" />
              Create business
            </Link>
          </Button>
        ) : canGenerate ? (
          <Button asChild className="w-full">
            <Link href={`/businesses/${business.id}`}>
              <Zap className="h-4 w-4" />
              Generate Leads
            </Link>
          </Button>
        ) : (
          <Button disabled className="w-full">
            <Loader2 className="h-4 w-4 animate-spin" />
            Enrichment in progress…
          </Button>
        )}
      </CardContent>
    </Card>
  );
}

// ─── Recent batches card ──────────────────────────────────────────────────────

function RecentBatchesCard({
  batches,
  loading,
}: {
  batches: BatchSummary[];
  loading: boolean;
}) {
  return (
    <Card>
      <CardHeader>
        <div className="flex items-center justify-between gap-2">
          <CardTitle className="text-base">Recent Lead Generation Runs</CardTitle>
          <Button asChild variant="ghost" size="sm" className="text-xs">
            <Link href="/leads">View all leads →</Link>
          </Button>
        </div>
        <CardDescription>
          Your last few lead generation batches and their results.
        </CardDescription>
      </CardHeader>
      <CardContent>
        {loading ? (
          <div className="space-y-3">
            {[1, 2, 3].map((i) => (
              <div
                key={i}
                className="h-10 w-full animate-pulse rounded bg-zinc-100 dark:bg-zinc-800"
              />
            ))}
          </div>
        ) : batches.length === 0 ? (
          <div className="flex flex-col items-center gap-3 py-10 text-center">
            <div className="flex h-12 w-12 items-center justify-center rounded-full bg-zinc-100 dark:bg-zinc-800">
              <TrendingUp className="h-5 w-5 text-zinc-400" />
            </div>
            <div>
              <p className="text-sm font-medium text-zinc-700 dark:text-zinc-300">
                No runs yet
              </p>
              <p className="mt-1 text-xs text-zinc-500">
                Your lead generation history will appear here.
              </p>
            </div>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-zinc-100 dark:border-zinc-800">
                  <th className="pb-2 pr-4 text-left text-xs font-medium text-zinc-500">
                    Date
                  </th>
                  <th className="pb-2 pr-4 text-right text-xs font-medium text-zinc-500">
                    Leads found
                  </th>
                  <th className="pb-2 pr-4 text-right text-xs font-medium text-zinc-500">
                    Stored
                  </th>
                  <th className="pb-2 pr-4 text-right text-xs font-medium text-zinc-500">
                    Avg score
                  </th>
                  <th className="pb-2 pr-4 text-right text-xs font-medium text-zinc-500">
                    Cost
                  </th>
                  <th className="pb-2 pr-4 text-right text-xs font-medium text-zinc-500">
                    Cost / lead
                  </th>
                  <th className="pb-2 text-right text-xs font-medium text-zinc-500">
                    Status
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-100 dark:divide-zinc-800">
                {batches.map((batch) => (
                  <tr key={batch.id} className="hover:bg-zinc-50 dark:hover:bg-zinc-800/40">
                    <td className="py-3 pr-4 text-zinc-700 dark:text-zinc-300">
                      {batch.started_at
                        ? new Date(batch.started_at).toLocaleDateString(undefined, {
                            month: "short",
                            day: "numeric",
                            hour: "2-digit",
                            minute: "2-digit",
                          })
                        : "—"}
                    </td>
                    <td className="py-3 pr-4 text-right tabular-nums text-zinc-700 dark:text-zinc-300">
                      {batch.total_leads_found.toLocaleString()}
                    </td>
                    <td className="py-3 pr-4 text-right tabular-nums text-zinc-700 dark:text-zinc-300">
                      {batch.total_leads_stored.toLocaleString()}
                    </td>
                    <td className="py-3 pr-4 text-right tabular-nums text-zinc-700 dark:text-zinc-300">
                      {batch.average_lead_score != null
                        ? batch.average_lead_score.toFixed(1)
                        : "—"}
                    </td>
                    <td className="py-3 pr-4 text-right tabular-nums text-zinc-700 dark:text-zinc-300">
                      {batch.cost_usd != null
                        ? `$${batch.cost_usd.toFixed(2)}`
                        : "—"}
                    </td>
                    <td className="py-3 pr-4 text-right tabular-nums text-zinc-700 dark:text-zinc-300">
                      {batch.cost_usd != null && batch.total_leads_stored > 0
                        ? `$${(batch.cost_usd / batch.total_leads_stored).toFixed(4)}`
                        : "—"}
                    </td>
                    <td className="py-3 text-right">
                      <BatchStatusBadge status={batch.status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

// ─── Status badges ────────────────────────────────────────────────────────────

function EnrichmentStatusBadge({ status }: { status: string }) {
  if (status === "completed") {
    return (
      <Badge className="shrink-0 gap-1 bg-green-100 text-green-700 hover:bg-green-100 dark:bg-green-900/30 dark:text-green-400">
        <CheckCircle2 className="h-3 w-3" />
        Complete
      </Badge>
    );
  }
  if (status === "enriching") {
    return (
      <Badge variant="secondary" className="shrink-0 gap-1">
        <Loader2 className="h-3 w-3 animate-spin" />
        Enriching
      </Badge>
    );
  }
  if (status === "pending_followup") {
    return (
      <Badge variant="destructive" className="shrink-0 gap-1 text-xs">
        <AlertTriangle className="h-3 w-3" />
        Follow-up needed
      </Badge>
    );
  }
  if (status === "pending") {
    return (
      <Badge variant="outline" className="shrink-0 gap-1 text-xs">
        <Clock className="h-3 w-3" />
        Pending
      </Badge>
    );
  }
  return (
    <Badge variant="outline" className="shrink-0 text-xs capitalize">
      {status}
    </Badge>
  );
}

function BatchStatusBadge({ status }: { status: string }) {
  if (status === "completed") {
    return (
      <Badge className="text-xs bg-green-100 text-green-700 hover:bg-green-100 dark:bg-green-900/30 dark:text-green-400">
        Completed
      </Badge>
    );
  }
  if (status === "in_progress") {
    return (
      <Badge variant="secondary" className="gap-1 text-xs">
        <Loader2 className="h-3 w-3 animate-spin" />
        Running
      </Badge>
    );
  }
  if (status === "failed") {
    return (
      <Badge variant="destructive" className="text-xs">
        Failed
      </Badge>
    );
  }
  return (
    <Badge variant="outline" className="text-xs capitalize">
      {status}
    </Badge>
  );
}
