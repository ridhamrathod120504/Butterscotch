"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowDown,
  ArrowUp,
  ArrowUpDown,
  ChevronLeft,
  ChevronRight,
  Download,
  Loader2,
  Search,
  Sparkles,
  Tag,
  UserPlus,
  Users,
  X,
} from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { useAuthStore } from "@/stores/authStore";
import { useWorkspaceStore } from "@/stores/workspaceStore";
import { LeadGenProgress } from "@/components/leads/LeadGenProgress";
import { LeadGenSettings } from "@/components/leads/LeadGenSettings";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";

// ─── Constants ────────────────────────────────────────────────────────────────

const PAGE_SIZE = 50;
const MAX_BULK_LEADS = 100;
const SEARCH_DEBOUNCE_MS = 300;

const PIPELINE_STAGES = [
  { value: "", label: "All stages" },
  { value: "new", label: "New" },
  { value: "contacted", label: "Contacted" },
  { value: "qualified", label: "Qualified" },
  { value: "proposal", label: "Proposal" },
  { value: "negotiation", label: "Negotiation" },
  { value: "won", label: "Won" },
  { value: "lost", label: "Lost" },
  { value: "archived", label: "Archived" },
] as const;

const LEAD_TIERS = [
  { value: "", label: "All tiers" },
  { value: "hot", label: "Hot (80+)" },
  { value: "warm", label: "Warm (60–79)" },
  { value: "cold", label: "Cold (<60)" },
] as const;

type SortField =
  | "company_name"
  | "contact_person_name"
  | "industry"
  | "phone"
  | "email"
  | "lead_score"
  | "lead_tier"
  | "pipeline_stage";

type SortOrder = "asc" | "desc";

// ─── Types ────────────────────────────────────────────────────────────────────

interface BusinessSummary {
  id: string;
  company_name: string;
}

interface LeadRecord {
  id: string;
  business_id: string;
  company_name: string;
  contact_person_name?: string | null;
  industry?: string | null;
  phone?: string | null;
  email?: string | null;
  lead_score?: number | null;
  lead_tier?: "hot" | "warm" | "cold" | string | null;
  pipeline_stage?: string | null;
  generation_batch_id?: string | null;
  created_at?: string;
}

interface LeadBatchSummary {
  id: string;
  created_at: string;
  total_leads_stored?: number;
  status?: string;
}

interface LeadsResponse {
  leads: LeadRecord[];
  total_count: number;
  filtered_count: number;
  page: number;
  limit: number;
}

// ─── Helpers ──────────────────────────────────────────────────────────────────

function tierBadgeVariant(
  tier?: string | null
): "default" | "secondary" | "outline" {
  if (tier === "hot") return "default";
  if (tier === "warm") return "secondary";
  return "outline";
}

function tierBadgeClassName(tier?: string | null): string {
  if (tier === "hot") {
    return "bg-emerald-600 text-white hover:bg-emerald-600";
  }
  if (tier === "warm") {
    return "bg-amber-100 text-amber-900 dark:bg-amber-900/40 dark:text-amber-200";
  }
  return "";
}

function formatStageLabel(stage?: string | null): string {
  if (!stage) return "New";
  return stage.charAt(0).toUpperCase() + stage.slice(1);
}

// ─── Page Component ───────────────────────────────────────────────────────────

export default function LeadsPage() {
  // Businesses
  const [businesses, setBusinesses] = useState<BusinessSummary[]>([]);
  const [selectedBusinessId, setSelectedBusinessId] = useState<string>("");
  const [batches, setBatches] = useState<LeadBatchSummary[]>([]);

  // Filters & search
  const [searchInput, setSearchInput] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [stageFilter, setStageFilter] = useState("");
  const [tierFilter, setTierFilter] = useState("");
  const [batchFilter, setBatchFilter] = useState("");

  // Sorting & pagination
  const [sortBy, setSortBy] = useState<SortField>("lead_score");
  const [sortOrder, setSortOrder] = useState<SortOrder>("desc");
  const [page, setPage] = useState(1);

  // Data state
  const [leads, setLeads] = useState<LeadRecord[]>([]);
  const [totalCount, setTotalCount] = useState(0);
  const [filteredCount, setFilteredCount] = useState(0);
  const [loadState, setLoadState] = useState<"loading" | "loaded" | "error">(
    "loading"
  );
  const [loadError, setLoadError] = useState<string | null>(null);

  // Bulk selection & actions
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [bulkStage, setBulkStage] = useState("qualified");
  const [bulkAssignee, setBulkAssignee] = useState("");
  const [bulkTag, setBulkTag] = useState("");
  const [bulkBusy, setBulkBusy] = useState(false);
  const [bulkNotice, setBulkNotice] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);

  // Lead generation modal & real-time progress
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [activeJobId, setActiveJobId] = useState<string | null>(null);

  // Debounce search input (300ms)
  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedSearch(searchInput.trim());
      setPage(1);
    }, SEARCH_DEBOUNCE_MS);
    return () => clearTimeout(timer);
  }, [searchInput]);

  const { currentWorkspace } = useWorkspaceStore();

  // Load businesses on mount and when active workspace changes
  useEffect(() => {
    let active = true;
    async function loadBusinesses() {
      try {
        const query = currentWorkspace?.id
          ? `?workspace_id=${encodeURIComponent(currentWorkspace.id)}`
          : "";
        const res = await api.get<{ businesses: BusinessSummary[] }>(
          `/api/v1/businesses/${query}`
        );
        if (!active) return;
        const list = res.businesses ?? [];
        setBusinesses(list);
        if (list.length > 0) {
          setSelectedBusinessId((prev) =>
            list.some((b) => b.id === prev) ? prev : list[0].id
          );
        } else {
          setSelectedBusinessId("");
          setLeads([]);
          setTotalCount(0);
          setFilteredCount(0);
          setLoadState("loaded");
        }
      } catch (err) {
        if (!active) return;
        setLoadError(
          err instanceof ApiError
            ? err.message
            : "Failed to load businesses."
        );
        setLoadState("error");
      }
    }
    loadBusinesses();
    return () => {
      active = false;
    };
  }, [currentWorkspace?.id]);

  // Load batches when selected business changes
  useEffect(() => {
    if (!selectedBusinessId) return;
    let active = true;
    api
      .get<{ batches: LeadBatchSummary[] }>(
        `/api/v1/leads/batches?business_id=${encodeURIComponent(selectedBusinessId)}`
      )
      .then((res) => {
        if (active) setBatches(res.batches ?? []);
      })
      .catch(() => {
        if (active) setBatches([]);
      });
    return () => {
      active = false;
    };
  }, [selectedBusinessId]);

  const fetchLeads = useCallback(async () => {
    if (!selectedBusinessId) return;
    setLoadState("loading");
    setLoadError(null);

    const params = new URLSearchParams({
      business_id: selectedBusinessId,
      page: String(page),
      limit: String(PAGE_SIZE),
      sort_by: sortBy,
      sort_order: sortOrder,
    });
    if (stageFilter) params.set("pipeline_stage", stageFilter);
    if (tierFilter) params.set("lead_tier", tierFilter);
    if (batchFilter) params.set("generation_batch_id", batchFilter);
    if (debouncedSearch) params.set("search", debouncedSearch);

    try {
      const data = await api.get<LeadsResponse>(
        `/api/v1/leads?${params.toString()}`
      );
      setLeads(data.leads ?? []);
      setTotalCount(data.total_count ?? 0);
      setFilteredCount(data.filtered_count ?? 0);
      setLoadState("loaded");
    } catch (err) {
      setLoadError(
        err instanceof ApiError
          ? err.message
          : "Failed to load leads. Please try again."
      );
      setLoadState("error");
    }
  }, [
    selectedBusinessId,
    page,
    sortBy,
    sortOrder,
    stageFilter,
    tierFilter,
    batchFilter,
    debouncedSearch,
  ]);

  useEffect(() => {
    fetchLeads();
  }, [fetchLeads]);

  const handleSort = (field: SortField) => {
    if (sortBy === field) {
      setSortOrder((prev) => (prev === "asc" ? "desc" : "asc"));
    } else {
      setSortBy(field);
      setSortOrder(field === "lead_score" ? "desc" : "asc");
    }
    setPage(1);
  };

  const hasActiveFilters = Boolean(
    debouncedSearch || stageFilter || tierFilter || batchFilter
  );

  const clearFilters = () => {
    setSearchInput("");
    setDebouncedSearch("");
    setStageFilter("");
    setTierFilter("");
    setBatchFilter("");
    setPage(1);
  };

  const toggleSelectLead = (leadId: string) => {
    setBulkNotice(null);
    setSelectedIds((prev) => {
      if (prev.includes(leadId)) {
        return prev.filter((id) => id !== leadId);
      }
      if (prev.length >= MAX_BULK_LEADS) {
        setBulkNotice({
          type: "error",
          text: `You can select up to ${MAX_BULK_LEADS} leads per bulk action.`,
        });
        return prev;
      }
      return [...prev, leadId];
    });
  };

  const allOnPageSelected =
    leads.length > 0 && leads.every((lead) => selectedIds.includes(lead.id));

  const toggleSelectAllOnPage = () => {
    setBulkNotice(null);
    if (allOnPageSelected) {
      const pageIds = new Set(leads.map((l) => l.id));
      setSelectedIds((prev) => prev.filter((id) => !pageIds.has(id)));
      return;
    }
    setSelectedIds((prev) => {
      const merged = new Set(prev);
      for (const lead of leads) {
        if (merged.size >= MAX_BULK_LEADS) break;
        merged.add(lead.id);
      }
      if (prev.length + leads.length > MAX_BULK_LEADS && merged.size === MAX_BULK_LEADS) {
        setBulkNotice({
          type: "error",
          text: `Selection capped at ${MAX_BULK_LEADS} leads per bulk action.`,
        });
      }
      return Array.from(merged);
    });
  };

  const runBulkUpdate = async (payload: {
    action: "change_stage" | "assign_user" | "add_tag";
    pipeline_stage?: string;
    assigned_to?: string;
    tag?: string;
  }) => {
    if (!selectedBusinessId || selectedIds.length === 0) return;
    setBulkBusy(true);
    setBulkNotice(null);
    try {
      const res = await api.patch<{ updated_count: number }>("/api/v1/leads/bulk", {
        business_id: selectedBusinessId,
        lead_ids: selectedIds,
        ...payload,
      });
      setBulkNotice({
        type: "success",
        text: `Updated ${res.updated_count} lead${res.updated_count === 1 ? "" : "s"}.`,
      });
      setSelectedIds([]);
      setBulkTag("");
      await fetchLeads();
    } catch (err) {
      setBulkNotice({
        type: "error",
        text: err instanceof ApiError ? err.message : "Bulk action failed.",
      });
    } finally {
      setBulkBusy(false);
    }
  };

  const handleBulkExportCsv = async () => {
    if (!selectedBusinessId || selectedIds.length === 0) return;
    setBulkBusy(true);
    setBulkNotice(null);
    try {
      const { token } = useAuthStore.getState();
      const baseUrl = process.env.NEXT_PUBLIC_API_URL ?? "";
      const params = new URLSearchParams({
        business_id: selectedBusinessId,
        lead_ids: selectedIds.join(","),
      });
      const response = await fetch(`${baseUrl}/api/v1/leads/export?${params.toString()}`, {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      if (!response.ok) {
        throw new Error(`Export failed with status ${response.status}`);
      }
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = "leads-export.csv";
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
      setBulkNotice({
        type: "success",
        text: `Exported ${selectedIds.length} lead${selectedIds.length === 1 ? "" : "s"} to CSV.`,
      });
    } catch (err) {
      setBulkNotice({
        type: "error",
        text: err instanceof Error ? err.message : "CSV export failed.",
      });
    } finally {
      setBulkBusy(false);
    }
  };

  const totalPages = Math.max(1, Math.ceil(filteredCount / PAGE_SIZE));
  const rangeStart = filteredCount === 0 ? 0 : (page - 1) * PAGE_SIZE + 1;
  const rangeEnd = Math.min(page * PAGE_SIZE, filteredCount);

  const columns: { key: SortField; label: string }[] = useMemo(
    () => [
      { key: "company_name", label: "Company" },
      { key: "contact_person_name", label: "Contact" },
      { key: "industry", label: "Industry" },
      { key: "phone", label: "Phone" },
      { key: "email", label: "Email" },
      { key: "lead_score", label: "Score" },
      { key: "lead_tier", label: "Tier" },
      { key: "pipeline_stage", label: "Stage" },
    ],
    []
  );

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-zinc-900 dark:text-zinc-50">
            CRM Leads
          </h1>
          <p className="mt-1 text-sm text-zinc-500">
            Search, filter, and manage generated leads across your pipeline.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          {businesses.length > 1 && (
            <div className="flex items-center gap-2">
              <label
                htmlFor="business-select"
                className="text-xs font-medium text-zinc-500"
              >
                Business
              </label>
              <select
                id="business-select"
                value={selectedBusinessId}
                onChange={(e) => {
                  setSelectedBusinessId(e.target.value);
                  setBatchFilter("");
                  setSelectedIds([]);
                  setBulkNotice(null);
                  setPage(1);
                }}
                className="h-9 rounded-md border border-zinc-200 bg-white px-3 text-sm text-zinc-900 focus:outline-none focus:ring-2 focus:ring-zinc-900 dark:border-zinc-800 dark:bg-zinc-950 dark:text-zinc-50"
              >
                {businesses.map((biz) => (
                  <option key={biz.id} value={biz.id}>
                    {biz.company_name}
                  </option>
                ))}
              </select>
            </div>
          )}

          {selectedBusinessId && (
            <Button
              type="button"
              size="sm"
              onClick={() => setSettingsOpen(true)}
            >
              <Sparkles className="h-4 w-4" />
              Generate Leads
            </Button>
          )}
        </div>
      </div>

      {/* Real-time Lead Generation Progress */}
      {activeJobId && (
        <LeadGenProgress
          key={activeJobId}
          jobId={activeJobId}
          onComplete={() => {
            fetchLeads();
          }}
          onDismiss={() => setActiveJobId(null)}
        />
      )}

      {/* Filters & Search Bar */}
      <Card>
        <CardContent className="pt-6">
          <div className="grid grid-cols-1 gap-3 md:grid-cols-12">
            {/* Search */}
            <div className="relative md:col-span-5">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-zinc-400" />
              <Input
                type="search"
                aria-label="Search leads"
                placeholder="Search company, contact, industry, or email..."
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                className="pl-9"
              />
            </div>

            {/* Pipeline stage filter */}
            <div className="md:col-span-2">
              <select
                aria-label="Filter by pipeline stage"
                value={stageFilter}
                onChange={(e) => {
                  setStageFilter(e.target.value);
                  setPage(1);
                }}
                className="h-10 w-full rounded-md border border-zinc-200 bg-white px-3 text-sm text-zinc-900 focus:outline-none focus:ring-2 focus:ring-zinc-900 dark:border-zinc-800 dark:bg-zinc-950 dark:text-zinc-50"
              >
                {PIPELINE_STAGES.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>

            {/* Lead tier filter */}
            <div className="md:col-span-2">
              <select
                aria-label="Filter by lead tier"
                value={tierFilter}
                onChange={(e) => {
                  setTierFilter(e.target.value);
                  setPage(1);
                }}
                className="h-10 w-full rounded-md border border-zinc-200 bg-white px-3 text-sm text-zinc-900 focus:outline-none focus:ring-2 focus:ring-zinc-900 dark:border-zinc-800 dark:bg-zinc-950 dark:text-zinc-50"
              >
                {LEAD_TIERS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>

            {/* Batch filter */}
            <div className="md:col-span-3 flex gap-2">
              <select
                aria-label="Filter by generation batch"
                value={batchFilter}
                onChange={(e) => {
                  setBatchFilter(e.target.value);
                  setPage(1);
                }}
                className="h-10 w-full rounded-md border border-zinc-200 bg-white px-3 text-sm text-zinc-900 focus:outline-none focus:ring-2 focus:ring-zinc-900 dark:border-zinc-800 dark:bg-zinc-950 dark:text-zinc-50"
              >
                <option value="">All batches</option>
                {batches.map((b) => (
                  <option key={b.id} value={b.id}>
                    Batch {new Date(b.created_at).toLocaleDateString()} (
                    {b.total_leads_stored ?? 0})
                  </option>
                ))}
              </select>

              {hasActiveFilters && (
                <Button
                  type="button"
                  variant="outline"
                  size="icon"
                  onClick={clearFilters}
                  title="Clear all filters"
                  aria-label="Clear all filters"
                >
                  <X className="h-4 w-4" />
                </Button>
              )}
            </div>
          </div>

          {/* Counts */}
          <div className="mt-4 flex flex-wrap items-center justify-between gap-2 text-xs text-zinc-500">
            <span>
              {hasActiveFilters ? (
                <>
                  Showing <strong className="text-zinc-900 dark:text-zinc-100">{rangeStart}–{rangeEnd}</strong> of{" "}
                  <strong className="text-zinc-900 dark:text-zinc-100">{filteredCount}</strong>{" "}
                  matching leads ({totalCount} total)
                </>
              ) : (
                <>
                  Showing <strong className="text-zinc-900 dark:text-zinc-100">{rangeStart}–{rangeEnd}</strong> of{" "}
                  <strong className="text-zinc-900 dark:text-zinc-100">{totalCount}</strong> total leads
                </>
              )}
            </span>
            <span>
              Page {page} of {totalPages}
            </span>
          </div>
        </CardContent>
      </Card>

      {/* Loading State */}
      {loadState === "loading" && (
        <Card>
          <CardContent className="flex items-center justify-center py-16">
            <Loader2 className="h-6 w-6 animate-spin text-zinc-400" />
            <span className="ml-2 text-sm text-zinc-500">Loading leads...</span>
          </CardContent>
        </Card>
      )}

      {/* Error State */}
      {loadState === "error" && (
        <Card>
          <CardContent className="flex flex-col items-center justify-center py-16 text-center">
            <AlertTriangle className="h-8 w-8 text-red-500" />
            <p className="mt-3 text-sm font-medium text-zinc-900 dark:text-zinc-100">
              {loadError}
            </p>
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="mt-4"
              onClick={fetchLeads}
            >
              Retry
            </Button>
          </CardContent>
        </Card>
      )}

      {/* Empty State */}
      {loadState === "loaded" && leads.length === 0 && (
        <Card>
          <CardContent className="flex flex-col items-center justify-center py-16 text-center">
            <Users className="h-10 w-10 text-zinc-300 dark:text-zinc-700" />
            <h2 className="mt-3 text-base font-semibold text-zinc-900 dark:text-zinc-100">
              {businesses.length === 0
                ? "No businesses found"
                : hasActiveFilters
                  ? "No leads match your filters"
                  : "No leads generated yet"}
            </h2>
            <p className="mt-1 max-w-sm text-sm text-zinc-500">
              {businesses.length === 0
                ? "Onboard a business profile first to start generating leads."
                : hasActiveFilters
                  ? "Try adjusting your search query or clearing active filters."
                  : "Run a lead generation job from your business dashboard to populate the CRM."}
            </p>
            {hasActiveFilters && (
              <Button
                type="button"
                variant="outline"
                size="sm"
                className="mt-4"
                onClick={clearFilters}
              >
                Clear filters
              </Button>
            )}
          </CardContent>
        </Card>
      )}

      {/* Bulk Action Bar */}
      {selectedIds.length > 0 && (
        <Card className="border-zinc-300 bg-zinc-50 dark:border-zinc-700 dark:bg-zinc-900">
          <CardContent className="flex flex-wrap items-center gap-3 py-3">
            <div className="flex items-center gap-2">
              <span className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">
                {selectedIds.length} selected
              </span>
              <span className="text-xs text-zinc-500">
                (max {MAX_BULK_LEADS})
              </span>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                disabled={bulkBusy}
                onClick={() => {
                  setSelectedIds([]);
                  setBulkNotice(null);
                }}
              >
                <X className="h-3.5 w-3.5" />
                Clear
              </Button>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <Select
                aria-label="Bulk change stage"
                value={bulkStage}
                disabled={bulkBusy}
                onChange={(e) => setBulkStage(e.target.value)}
                className="h-8 w-36 text-xs"
              >
                {PIPELINE_STAGES.filter((s) => s.value !== "").map((s) => (
                  <option key={s.value} value={s.value}>
                    {s.label}
                  </option>
                ))}
              </Select>
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={bulkBusy}
                onClick={() =>
                  runBulkUpdate({
                    action: "change_stage",
                    pipeline_stage: bulkStage,
                  })
                }
              >
                Change Stage
              </Button>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <Input
                aria-label="Assign to user ID"
                placeholder="User ID…"
                value={bulkAssignee}
                disabled={bulkBusy}
                onChange={(e) => setBulkAssignee(e.target.value)}
                className="h-8 w-40 text-xs"
              />
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={bulkBusy}
                onClick={() => {
                  const target =
                    bulkAssignee.trim() || useAuthStore.getState().user?.id || "";
                  if (!target) {
                    setBulkNotice({
                      type: "error",
                      text: "Enter a user ID or sign in to assign leads.",
                    });
                    return;
                  }
                  runBulkUpdate({ action: "assign_user", assigned_to: target });
                }}
              >
                <UserPlus className="h-3.5 w-3.5" />
                Assign
              </Button>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <Input
                aria-label="Bulk tag"
                placeholder="Tag name…"
                value={bulkTag}
                disabled={bulkBusy}
                onChange={(e) => setBulkTag(e.target.value)}
                className="h-8 w-32 text-xs"
              />
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={bulkBusy || !bulkTag.trim()}
                onClick={() =>
                  runBulkUpdate({ action: "add_tag", tag: bulkTag.trim() })
                }
              >
                <Tag className="h-3.5 w-3.5" />
                Add Tag
              </Button>
            </div>

            <Button
              type="button"
              size="sm"
              disabled={bulkBusy}
              onClick={handleBulkExportCsv}
              className="ml-auto"
            >
              {bulkBusy ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Download className="h-3.5 w-3.5" />
              )}
              Export CSV
            </Button>
          </CardContent>
        </Card>
      )}

      {bulkNotice && (
        <p
          className={
            bulkNotice.type === "error"
              ? "text-xs text-red-600 dark:text-red-400"
              : "text-xs text-emerald-600 dark:text-emerald-400"
          }
        >
          {bulkNotice.text}
        </p>
      )}

      {/* Data Table */}
      {loadState === "loaded" && leads.length > 0 && (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-sm">
              <thead>
                <tr className="border-b border-zinc-200 bg-zinc-50/80 dark:border-zinc-800 dark:bg-zinc-900/60">
                  <th scope="col" className="w-10 px-4 py-3">
                    <input
                      type="checkbox"
                      aria-label="Select all leads on page"
                      checked={allOnPageSelected}
                      onChange={toggleSelectAllOnPage}
                      className="h-4 w-4 rounded border-zinc-300 text-zinc-900 focus:ring-zinc-900"
                    />
                  </th>
                  {columns.map((col) => {
                    const isSorted = sortBy === col.key;
                    const ariaSort = isSorted
                      ? sortOrder === "asc"
                        ? "ascending"
                        : "descending"
                      : "none";

                    return (
                      <th
                        key={col.key}
                        scope="col"
                        aria-sort={ariaSort}
                        className="whitespace-nowrap px-4 py-3 text-xs font-semibold uppercase tracking-wide text-zinc-500"
                      >
                        <button
                          type="button"
                          onClick={() => handleSort(col.key)}
                          className="inline-flex items-center gap-1 hover:text-zinc-900 focus:outline-none focus-visible:underline dark:hover:text-zinc-100"
                        >
                          {col.label}
                          {isSorted ? (
                            sortOrder === "asc" ? (
                              <ArrowUp className="h-3.5 w-3.5" />
                            ) : (
                              <ArrowDown className="h-3.5 w-3.5" />
                            )
                          ) : (
                            <ArrowUpDown className="h-3.5 w-3.5 opacity-40" />
                          )}
                        </button>
                      </th>
                    );
                  })}
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-200 dark:divide-zinc-800">
                {leads.map((lead) => {
                  const isSelected = selectedIds.includes(lead.id);
                  return (
                  <tr
                    key={lead.id}
                    className={
                      isSelected
                        ? "bg-zinc-50 transition-colors dark:bg-zinc-900/60"
                        : "transition-colors hover:bg-zinc-50 dark:hover:bg-zinc-900/40"
                    }
                  >
                    <td className="w-10 px-4 py-3">
                      <input
                        type="checkbox"
                        aria-label={`Select ${lead.company_name}`}
                        checked={isSelected}
                        onChange={() => toggleSelectLead(lead.id)}
                        className="h-4 w-4 rounded border-zinc-300 text-zinc-900 focus:ring-zinc-900"
                      />
                    </td>
                    <td className="px-4 py-3 font-medium text-zinc-900 dark:text-zinc-100">
                      <Link
                        href={`/leads/${lead.id}`}
                        className="hover:underline focus-visible:underline"
                      >
                        {lead.company_name}
                      </Link>
                    </td>
                    <td className="px-4 py-3 text-zinc-600 dark:text-zinc-300">
                      {lead.contact_person_name || "—"}
                    </td>
                    <td className="px-4 py-3 text-zinc-600 dark:text-zinc-300">
                      {lead.industry || "—"}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-zinc-600 dark:text-zinc-300">
                      {lead.phone || "—"}
                    </td>
                    <td className="px-4 py-3 text-zinc-600 dark:text-zinc-300">
                      {lead.email || "—"}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 font-semibold text-zinc-900 dark:text-zinc-100">
                      {lead.lead_score ?? "—"}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3">
                      <Badge
                        variant={tierBadgeVariant(lead.lead_tier)}
                        className={tierBadgeClassName(lead.lead_tier)}
                      >
                        {(lead.lead_tier || "cold").toUpperCase()}
                      </Badge>
                    </td>
                    <td className="whitespace-nowrap px-4 py-3">
                      <Badge variant="outline">
                        {formatStageLabel(lead.pipeline_stage)}
                      </Badge>
                    </td>
                  </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {/* Pagination */}
          <div className="flex items-center justify-between border-t border-zinc-200 px-4 py-3 dark:border-zinc-800">
            <p className="text-xs text-zinc-500">
              Showing {rangeStart}–{rangeEnd} of {filteredCount}
            </p>
            <div className="flex items-center gap-2">
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
              >
                <ChevronLeft className="h-4 w-4" />
                Previous
              </Button>
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={page >= totalPages}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              >
                Next
                <ChevronRight className="h-4 w-4" />
              </Button>
            </div>
          </div>
        </Card>
      )}

      {selectedBusinessId && (
        <LeadGenSettings
          businessId={selectedBusinessId}
          open={settingsOpen}
          onClose={() => setSettingsOpen(false)}
          onJobStarted={(jobId) => setActiveJobId(jobId)}
        />
      )}
    </div>
  );
}
