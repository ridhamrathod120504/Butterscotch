"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  Building2,
  CheckCircle2,
  Loader2,
  Plus,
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

// ─── Types ────────────────────────────────────────────────────────────────────

interface BusinessSummary {
  id: string;
  company_name: string;
  industry?: string;
  enrichment_status: string;
  quality_score?: number;
  created_at: string;
}

interface BusinessListResponse {
  businesses: BusinessSummary[];
}

// ─── Main page ────────────────────────────────────────────────────────────────

export default function BusinessesPage() {
  const { currentWorkspace } = useWorkspaceStore();
  const [businesses, setBusinesses] = useState<BusinessSummary[]>([]);
  const [loadState, setLoadState] = useState<"loading" | "loaded" | "error">(
    "loading"
  );
  const [loadError, setLoadError] = useState<string | null>(null);

  const fetchBusinesses = useCallback(async () => {
    setLoadState("loading");
    setLoadError(null);
    try {
      const query = currentWorkspace?.id
        ? `?workspace_id=${encodeURIComponent(currentWorkspace.id)}`
        : "";
      const data = await api.get<BusinessListResponse>(
        `/api/v1/businesses/${query}`
      );
      setBusinesses(data.businesses);
      setLoadState("loaded");
    } catch (err) {
      const message =
        err instanceof ApiError
          ? err.message
          : "Failed to load businesses. Please try again.";
      setLoadError(message);
      setLoadState("error");
    }
  }, [currentWorkspace?.id]);

  useEffect(() => {
    fetchBusinesses();
  }, [fetchBusinesses]);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-zinc-900 dark:text-zinc-50">
            Businesses
          </h1>
          <p className="mt-1 text-sm text-zinc-500">
            Manage your business profiles and generate leads.
          </p>
        </div>
        <Button asChild>
          <Link href="/businesses/new">
            <Plus className="h-4 w-4" />
            Add business
          </Link>
        </Button>
      </div>

      {/* Loading */}
      {loadState === "loading" && (
        <div className="flex h-40 items-center justify-center gap-2 text-sm text-zinc-500">
          <Loader2 className="h-4 w-4 animate-spin" />
          Loading businesses…
        </div>
      )}

      {/* Error */}
      {loadState === "error" && (
        <Card>
          <CardContent className="flex flex-col items-center gap-3 py-10 text-center">
            <AlertTriangle className="h-8 w-8 text-red-500" />
            <p className="text-sm text-zinc-700 dark:text-zinc-300">
              {loadError}
            </p>
            <Button variant="outline" size="sm" onClick={fetchBusinesses}>
              Retry
            </Button>
          </CardContent>
        </Card>
      )}

      {/* Empty state */}
      {loadState === "loaded" && businesses.length === 0 && (
        <Card>
          <CardContent className="flex flex-col items-center gap-4 py-16 text-center">
            <Building2 className="h-10 w-10 text-zinc-300" />
            <div>
              <p className="font-semibold text-zinc-900 dark:text-zinc-50">
                No businesses yet
              </p>
              <p className="mt-1 text-sm text-zinc-500">
                Add your first business to start generating leads.
              </p>
            </div>
            <Button asChild>
              <Link href="/businesses/new">
                <Plus className="h-4 w-4" />
                Add business
              </Link>
            </Button>
          </CardContent>
        </Card>
      )}

      {/* Business list */}
      {loadState === "loaded" && businesses.length > 0 && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {businesses.map((biz) => (
            <Link
              key={biz.id}
              href={`/businesses/${biz.id}`}
              className="group block"
            >
              <Card className="h-full transition-shadow group-hover:shadow-md">
                <CardHeader className="pb-3">
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-center gap-2 overflow-hidden">
                      <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md border border-zinc-200 bg-white dark:border-zinc-700 dark:bg-zinc-800">
                        <Building2 className="h-4 w-4 text-zinc-500" />
                      </div>
                      <CardTitle className="truncate text-sm">
                        {biz.company_name}
                      </CardTitle>
                    </div>
                    <StatusBadge status={biz.enrichment_status} />
                  </div>
                  {biz.industry && (
                    <CardDescription className="mt-1 truncate text-xs">
                      {biz.industry}
                    </CardDescription>
                  )}
                </CardHeader>
                <CardContent className="pt-0">
                  {biz.quality_score != null && (
                    <div className="space-y-1">
                      <div className="flex items-center justify-between text-xs text-zinc-500">
                        <span>Quality</span>
                        <span
                          className={
                            biz.quality_score >= 75
                              ? "text-green-600"
                              : biz.quality_score >= 50
                              ? "text-amber-600"
                              : "text-red-600"
                          }
                        >
                          {biz.quality_score}/100
                        </span>
                      </div>
                      <div className="h-1.5 overflow-hidden rounded-full bg-zinc-100 dark:bg-zinc-800">
                        <div
                          className={`h-full rounded-full ${
                            biz.quality_score >= 75
                              ? "bg-green-500"
                              : biz.quality_score >= 50
                              ? "bg-amber-500"
                              : "bg-red-500"
                          }`}
                          style={{ width: `${biz.quality_score}%` }}
                        />
                      </div>
                    </div>
                  )}
                </CardContent>
              </Card>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}

function StatusBadge({ status }: { status: string }) {
  if (status === "complete") {
    return (
      <Badge className="shrink-0 gap-1 text-xs">
        <CheckCircle2 className="h-3 w-3" />
        Complete
      </Badge>
    );
  }
  if (status === "needs_followup") {
    return (
      <Badge variant="destructive" className="shrink-0 gap-1 text-xs">
        <AlertTriangle className="h-3 w-3" />
        Follow-up needed
      </Badge>
    );
  }
  if (status === "enriching") {
    return (
      <Badge variant="secondary" className="shrink-0 gap-1 text-xs">
        <Loader2 className="h-3 w-3 animate-spin" />
        Enriching
      </Badge>
    );
  }
  return (
    <Badge variant="outline" className="shrink-0 text-xs">
      {status}
    </Badge>
  );
}
