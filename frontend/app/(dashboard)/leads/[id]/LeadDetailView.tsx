"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import {
  AlertTriangle,
  ArrowLeft,
  Building2,
  CheckCircle2,
  Clock,
  ExternalLink,
  Globe,
  Loader2,
  Mail,
  MapPin,
  MessageSquare,
  Pencil,
  Phone,
  Save,
  User,
  X,
  XCircle,
} from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Progress } from "@/components/ui/progress";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";

// ─── Constants ────────────────────────────────────────────────────────────────

const NOTES_AUTOSAVE_MS = 800;

const PIPELINE_STAGES = [
  { value: "new", label: "New" },
  { value: "contacted", label: "Contacted" },
  { value: "qualified", label: "Qualified" },
  { value: "proposal", label: "Proposal" },
  { value: "negotiation", label: "Negotiation" },
  { value: "won", label: "Won" },
  { value: "lost", label: "Lost" },
  { value: "archived", label: "Archived" },
] as const;

// ─── Types ────────────────────────────────────────────────────────────────────

interface LeadDetail {
  id: string;
  business_id: string;
  company_name: string;
  contact_person_name?: string | null;
  email?: string | null;
  phone?: string | null;
  website?: string | null;
  linkedin_url?: string | null;
  facebook_url?: string | null;
  instagram_handle?: string | null;
  address?: string | null;
  city?: string | null;
  state?: string | null;
  country?: string | null;
  industry?: string | null;
  company_size?: string | null;
  annual_revenue_estimate?: string | null;
  lead_score?: number | null;
  lead_tier?: "hot" | "warm" | "cold" | string | null;
  data_completeness?: number | null;
  score_breakdown?: Record<string, number | string> | null;
  email_valid?: boolean | null;
  phone_valid?: boolean | null;
  website_active?: boolean | null;
  source?: string | null;
  source_url?: string | null;
  generation_batch_id?: string | null;
  pipeline_stage?: string | null;
  last_contacted_at?: string | null;
  contact_count?: number | null;
  last_contact_method?: string | null;
  notes?: string | null;
  created_at?: string | null;
  updated_at?: string | null;
}

interface EditableFields {
  company_name: string;
  contact_person_name: string;
  email: string;
  phone: string;
  website: string;
  linkedin_url: string;
  facebook_url: string;
  instagram_handle: string;
  industry: string;
  company_size: string;
  annual_revenue_estimate: string;
  address: string;
  city: string;
  state: string;
  country: string;
}

type SaveStatus = "idle" | "saving" | "saved" | "error";

// ─── Helpers ──────────────────────────────────────────────────────────────────

function toEditableFields(lead: LeadDetail): EditableFields {
  return {
    company_name: lead.company_name ?? "",
    contact_person_name: lead.contact_person_name ?? "",
    email: lead.email ?? "",
    phone: lead.phone ?? "",
    website: lead.website ?? "",
    linkedin_url: lead.linkedin_url ?? "",
    facebook_url: lead.facebook_url ?? "",
    instagram_handle: lead.instagram_handle ?? "",
    industry: lead.industry ?? "",
    company_size: lead.company_size ?? "",
    annual_revenue_estimate: lead.annual_revenue_estimate ?? "",
    address: lead.address ?? "",
    city: lead.city ?? "",
    state: lead.state ?? "",
    country: lead.country ?? "",
  };
}

function validateEditableFields(fields: EditableFields): string | null {
  if (!fields.company_name.trim()) {
    return "Company name is required.";
  }
  if (fields.email.trim() && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(fields.email.trim())) {
    return "Please enter a valid email address.";
  }
  const urlFields: Array<[string, string]> = [
    ["Website", fields.website],
    ["LinkedIn URL", fields.linkedin_url],
    ["Facebook URL", fields.facebook_url],
  ];
  for (const [label, val] of urlFields) {
    if (val.trim() && !/^https?:\/\/[^\s]+$/i.test(val.trim())) {
      return `${label} must start with http:// or https://.`;
    }
  }
  return null;
}

function formatDateTime(value?: string | null): string {
  if (!value) return "—";
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return value;
  return parsed.toLocaleString(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

function formatBreakdownLabel(key: string): string {
  return key
    .replace(/_/g, " ")
    .replace(/\b\w/g, (ch) => ch.toUpperCase());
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

function ValidationPill({
  label,
  valid,
}: {
  label: string;
  valid?: boolean | null;
}) {
  return (
    <div className="flex items-center justify-between rounded-md border border-zinc-200 px-3 py-2 text-xs dark:border-zinc-800">
      <span className="font-medium text-zinc-700 dark:text-zinc-300">{label}</span>
      {valid ? (
        <span className="inline-flex items-center gap-1 font-medium text-emerald-600 dark:text-emerald-400">
          <CheckCircle2 className="h-3.5 w-3.5" />
          Verified
        </span>
      ) : (
        <span className="inline-flex items-center gap-1 text-zinc-500">
          <XCircle className="h-3.5 w-3.5" />
          Unverified
        </span>
      )}
    </div>
  );
}

// ─── Component ────────────────────────────────────────────────────────────────

export function LeadDetailView() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const leadId = params?.id ?? "";

  const [lead, setLead] = useState<LeadDetail | null>(null);
  const [loadState, setLoadState] = useState<"loading" | "loaded" | "error">("loading");
  const [loadError, setLoadError] = useState<string | null>(null);

  // Pipeline stage
  const [stageSaving, setStageSaving] = useState(false);
  const [stageError, setStageError] = useState<string | null>(null);

  // Inline editing
  const [isEditing, setIsEditing] = useState(false);
  const [formFields, setFormFields] = useState<EditableFields | null>(null);
  const [editSaving, setEditSaving] = useState(false);
  const [editError, setEditError] = useState<string | null>(null);

  // Notes auto-save
  const [notesValue, setNotesValue] = useState("");
  const [notesStatus, setNotesStatus] = useState<SaveStatus>("idle");
  const lastSavedNotesRef = useRef("");

  // Quick action placeholder feedback
  const [quickActionNotice, setQuickActionNotice] = useState<string | null>(null);

  const applyLoadedLead = useCallback((loaded: LeadDetail) => {
    setLead(loaded);
    setFormFields(toEditableFields(loaded));
    const initialNotes = loaded.notes ?? "";
    setNotesValue(initialNotes);
    lastSavedNotesRef.current = initialNotes;
    setLoadState("loaded");
  }, []);

  const fetchLead = useCallback(async () => {
    if (!leadId) return;
    setLoadState("loading");
    setLoadError(null);
    try {
      const data = await api.get<{ lead: LeadDetail }>(`/api/v1/leads/${leadId}`);
      applyLoadedLead(data.lead);
    } catch (err) {
      const msg =
        err instanceof ApiError ? err.message : "Failed to load lead details.";
      setLoadError(msg);
      setLoadState("error");
    }
  }, [leadId, applyLoadedLead]);

  useEffect(() => {
    if (!leadId) return;
    let active = true;
    api
      .get<{ lead: LeadDetail }>(`/api/v1/leads/${leadId}`)
      .then((data) => {
        if (active) {
          applyLoadedLead(data.lead);
        }
      })
      .catch((err) => {
        if (active) {
          const msg =
            err instanceof ApiError ? err.message : "Failed to load lead details.";
          setLoadError(msg);
          setLoadState("error");
        }
      });
    return () => {
      active = false;
    };
  }, [leadId, applyLoadedLead]);

  // Close modal on Escape when not editing
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !isEditing) {
        router.push("/leads");
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [isEditing, router]);

  // Auto-save notes (debounced 800ms)
  const persistNotes = useCallback(
    async (value: string) => {
      if (!leadId || value === lastSavedNotesRef.current) return;
      setNotesStatus("saving");
      try {
        const res = await api.patch<{ lead: LeadDetail }>(`/api/v1/leads/${leadId}`, {
          notes: value,
        });
        lastSavedNotesRef.current = res.lead.notes ?? value;
        setLead(res.lead);
        setNotesStatus("saved");
      } catch {
        setNotesStatus("error");
      }
    },
    [leadId]
  );

  useEffect(() => {
    if (loadState !== "loaded") return;
    if (notesValue === lastSavedNotesRef.current) return;

    const timer = window.setTimeout(() => {
      persistNotes(notesValue);
    }, NOTES_AUTOSAVE_MS);

    return () => window.clearTimeout(timer);
  }, [notesValue, loadState, persistNotes]);

  const handleStageChange = async (newStage: string) => {
    if (!lead || newStage === (lead.pipeline_stage ?? "new")) return;
    const previousStage = lead.pipeline_stage ?? "new";
    setLead({ ...lead, pipeline_stage: newStage });
    setStageSaving(true);
    setStageError(null);
    try {
      const res = await api.patch<{ lead: LeadDetail }>(`/api/v1/leads/${lead.id}`, {
        pipeline_stage: newStage,
      });
      setLead(res.lead);
    } catch (err) {
      setLead({ ...lead, pipeline_stage: previousStage });
      setStageError(
        err instanceof ApiError ? err.message : "Failed to update pipeline stage."
      );
    } finally {
      setStageSaving(false);
    }
  };

  const handleStartEdit = () => {
    if (!lead) return;
    setFormFields(toEditableFields(lead));
    setEditError(null);
    setIsEditing(true);
  };

  const handleCancelEdit = () => {
    if (lead) {
      setFormFields(toEditableFields(lead));
    }
    setEditError(null);
    setIsEditing(false);
  };

  const handleSaveEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!lead || !formFields) return;

    const validationError = validateEditableFields(formFields);
    if (validationError) {
      setEditError(validationError);
      return;
    }

    setEditSaving(true);
    setEditError(null);
    try {
      const payload = {
        company_name: formFields.company_name.trim(),
        contact_person_name: formFields.contact_person_name.trim() || null,
        email: formFields.email.trim() || null,
        phone: formFields.phone.trim() || null,
        website: formFields.website.trim() || null,
        linkedin_url: formFields.linkedin_url.trim() || null,
        facebook_url: formFields.facebook_url.trim() || null,
        instagram_handle: formFields.instagram_handle.trim() || null,
        industry: formFields.industry.trim() || null,
        company_size: formFields.company_size.trim() || null,
        annual_revenue_estimate: formFields.annual_revenue_estimate.trim() || null,
        address: formFields.address.trim() || null,
        city: formFields.city.trim() || null,
        state: formFields.state.trim() || null,
        country: formFields.country.trim() || null,
      };
      const res = await api.patch<{ lead: LeadDetail }>(
        `/api/v1/leads/${lead.id}`,
        payload
      );
      setLead(res.lead);
      setFormFields(toEditableFields(res.lead));
      setIsEditing(false);
    } catch (err) {
      setEditError(
        err instanceof ApiError ? err.message : "Failed to save lead changes."
      );
    } finally {
      setEditSaving(false);
    }
  };

  const handleQuickAction = (channel: "Email" | "Call" | "WhatsApp") => {
    setQuickActionNotice(
      `${channel} outreach integration is coming soon. Use the contact details below to reach out manually.`
    );
  };

  const updateField = (key: keyof EditableFields, value: string) => {
    setFormFields((prev) => (prev ? { ...prev, [key]: value } : prev));
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-zinc-950/50 p-4 backdrop-blur-sm sm:p-6"
      role="dialog"
      aria-modal="true"
      aria-labelledby="lead-detail-title"
    >
      <div className="my-4 w-full max-w-4xl rounded-xl border border-zinc-200 bg-white shadow-2xl dark:border-zinc-800 dark:bg-zinc-950">
        {/* Top Bar */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-zinc-200 px-6 py-4 dark:border-zinc-800">
          <div className="flex items-center gap-3">
            <Link
              href="/leads"
              className="inline-flex items-center gap-1.5 text-sm font-medium text-zinc-500 transition-colors hover:text-zinc-900 dark:hover:text-zinc-100"
            >
              <ArrowLeft className="h-4 w-4" />
              Back to Leads
            </Link>
          </div>
          <Button
            type="button"
            variant="ghost"
            size="icon"
            aria-label="Close lead detail"
            onClick={() => router.push("/leads")}
          >
            <X className="h-4 w-4" />
          </Button>
        </div>

        {/* Loading State */}
        {loadState === "loading" && (
          <div className="flex h-64 items-center justify-center gap-2 text-sm text-zinc-500">
            <Loader2 className="h-5 w-5 animate-spin" />
            Loading lead details…
          </div>
        )}

        {/* Error State */}
        {loadState === "error" && (
          <div className="flex flex-col items-center justify-center gap-3 px-6 py-16 text-center">
            <AlertTriangle className="h-8 w-8 text-red-500" />
            <p className="text-sm font-medium text-zinc-900 dark:text-zinc-100">
              {loadError ?? "Could not load lead"}
            </p>
            <div className="flex gap-2">
              <Button type="button" variant="outline" size="sm" onClick={fetchLead}>
                Retry
              </Button>
              <Button type="button" size="sm" onClick={() => router.push("/leads")}>
                Return to Leads
              </Button>
            </div>
          </div>
        )}

        {/* Loaded Content */}
        {loadState === "loaded" && lead && formFields && (
          <div className="space-y-6 p-6">
            {/* Header & Pipeline Stage */}
            <div className="flex flex-col gap-4 border-b border-zinc-200 pb-5 dark:border-zinc-800 sm:flex-row sm:items-start sm:justify-between">
              <div className="space-y-2">
                <div className="flex flex-wrap items-center gap-2.5">
                  <h1
                    id="lead-detail-title"
                    className="text-xl font-bold tracking-tight text-zinc-900 dark:text-zinc-50"
                  >
                    {lead.company_name}
                  </h1>
                  <Badge className={tierBadgeClassName(lead.lead_tier)}>
                    {(lead.lead_tier ?? "cold").toUpperCase()}
                  </Badge>
                  <Badge variant="outline">
                    Score: {lead.lead_score ?? "—"}/100
                  </Badge>
                </div>
                <p className="text-sm text-zinc-500">
                  {[lead.industry, lead.city, lead.state, lead.country]
                    .filter(Boolean)
                    .join(" · ") || "No industry or location recorded"}
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <div className="w-40">
                  <Label htmlFor="pipeline-stage-select" className="sr-only">
                    Pipeline stage
                  </Label>
                  <Select
                    id="pipeline-stage-select"
                    aria-label="Pipeline stage"
                    value={lead.pipeline_stage ?? "new"}
                    disabled={stageSaving}
                    onChange={(e) => handleStageChange(e.target.value)}
                  >
                    {PIPELINE_STAGES.map((stage) => (
                      <option key={stage.value} value={stage.value}>
                        {stage.label}
                      </option>
                    ))}
                  </Select>
                </div>

                {!isEditing ? (
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={handleStartEdit}
                  >
                    <Pencil className="h-3.5 w-3.5" />
                    Edit Lead
                  </Button>
                ) : (
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    onClick={handleCancelEdit}
                    disabled={editSaving}
                  >
                    Cancel
                  </Button>
                )}
              </div>
            </div>

            {stageError && (
              <p className="text-xs text-red-600 dark:text-red-400">{stageError}</p>
            )}

            {/* Quick Action Buttons */}
            <div className="space-y-2">
              <div className="flex flex-wrap gap-2">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => handleQuickAction("Email")}
                >
                  <Mail className="h-4 w-4" />
                  Email
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => handleQuickAction("Call")}
                >
                  <Phone className="h-4 w-4" />
                  Call
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => handleQuickAction("WhatsApp")}
                >
                  <MessageSquare className="h-4 w-4" />
                  WhatsApp
                </Button>
              </div>
              {quickActionNotice && (
                <p className="rounded-md bg-zinc-100 px-3 py-2 text-xs text-zinc-700 dark:bg-zinc-900 dark:text-zinc-300">
                  {quickActionNotice}
                </p>
              )}
            </div>

            {/* Inline Edit Form OR Read-Only Grid */}
            {isEditing ? (
              <form onSubmit={handleSaveEdit} className="space-y-5">
                <Card>
                  <CardHeader>
                    <CardTitle className="text-base">Edit Lead Details</CardTitle>
                  </CardHeader>
                  <CardContent className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                    <div className="space-y-1.5">
                      <Label htmlFor="edit-company-name">Company Name *</Label>
                      <Input
                        id="edit-company-name"
                        value={formFields.company_name}
                        onChange={(e) => updateField("company_name", e.target.value)}
                        required
                      />
                    </div>
                    <div className="space-y-1.5">
                      <Label htmlFor="edit-contact-person">Contact Person</Label>
                      <Input
                        id="edit-contact-person"
                        value={formFields.contact_person_name}
                        onChange={(e) =>
                          updateField("contact_person_name", e.target.value)
                        }
                      />
                    </div>
                    <div className="space-y-1.5">
                      <Label htmlFor="edit-email">Email</Label>
                      <Input
                        id="edit-email"
                        type="email"
                        value={formFields.email}
                        onChange={(e) => updateField("email", e.target.value)}
                      />
                    </div>
                    <div className="space-y-1.5">
                      <Label htmlFor="edit-phone">Phone</Label>
                      <Input
                        id="edit-phone"
                        value={formFields.phone}
                        onChange={(e) => updateField("phone", e.target.value)}
                      />
                    </div>
                    <div className="space-y-1.5">
                      <Label htmlFor="edit-industry">Industry</Label>
                      <Input
                        id="edit-industry"
                        value={formFields.industry}
                        onChange={(e) => updateField("industry", e.target.value)}
                      />
                    </div>
                    <div className="space-y-1.5">
                      <Label htmlFor="edit-company-size">Company Size</Label>
                      <Input
                        id="edit-company-size"
                        value={formFields.company_size}
                        onChange={(e) => updateField("company_size", e.target.value)}
                      />
                    </div>
                    <div className="space-y-1.5">
                      <Label htmlFor="edit-revenue">Annual Revenue Estimate</Label>
                      <Input
                        id="edit-revenue"
                        value={formFields.annual_revenue_estimate}
                        onChange={(e) =>
                          updateField("annual_revenue_estimate", e.target.value)
                        }
                      />
                    </div>
                    <div className="space-y-1.5">
                      <Label htmlFor="edit-website">Website</Label>
                      <Input
                        id="edit-website"
                        placeholder="https://example.com"
                        value={formFields.website}
                        onChange={(e) => updateField("website", e.target.value)}
                      />
                    </div>
                    <div className="space-y-1.5">
                      <Label htmlFor="edit-linkedin">LinkedIn URL</Label>
                      <Input
                        id="edit-linkedin"
                        placeholder="https://linkedin.com/company/..."
                        value={formFields.linkedin_url}
                        onChange={(e) => updateField("linkedin_url", e.target.value)}
                      />
                    </div>
                    <div className="space-y-1.5">
                      <Label htmlFor="edit-facebook">Facebook URL</Label>
                      <Input
                        id="edit-facebook"
                        placeholder="https://facebook.com/..."
                        value={formFields.facebook_url}
                        onChange={(e) => updateField("facebook_url", e.target.value)}
                      />
                    </div>
                    <div className="space-y-1.5">
                      <Label htmlFor="edit-instagram">Instagram Handle</Label>
                      <Input
                        id="edit-instagram"
                        value={formFields.instagram_handle}
                        onChange={(e) =>
                          updateField("instagram_handle", e.target.value)
                        }
                      />
                    </div>
                    <div className="space-y-1.5">
                      <Label htmlFor="edit-address">Address</Label>
                      <Input
                        id="edit-address"
                        value={formFields.address}
                        onChange={(e) => updateField("address", e.target.value)}
                      />
                    </div>
                    <div className="space-y-1.5">
                      <Label htmlFor="edit-city">City</Label>
                      <Input
                        id="edit-city"
                        value={formFields.city}
                        onChange={(e) => updateField("city", e.target.value)}
                      />
                    </div>
                    <div className="space-y-1.5">
                      <Label htmlFor="edit-state">State</Label>
                      <Input
                        id="edit-state"
                        value={formFields.state}
                        onChange={(e) => updateField("state", e.target.value)}
                      />
                    </div>
                    <div className="space-y-1.5">
                      <Label htmlFor="edit-country">Country</Label>
                      <Input
                        id="edit-country"
                        value={formFields.country}
                        onChange={(e) => updateField("country", e.target.value)}
                      />
                    </div>
                  </CardContent>
                </Card>

                {editError && (
                  <p className="text-sm text-red-600 dark:text-red-400">{editError}</p>
                )}

                <div className="flex justify-end gap-2">
                  <Button
                    type="button"
                    variant="outline"
                    onClick={handleCancelEdit}
                    disabled={editSaving}
                  >
                    Cancel
                  </Button>
                  <Button type="submit" disabled={editSaving}>
                    {editSaving ? (
                      <>
                        <Loader2 className="h-4 w-4 animate-spin" />
                        Saving…
                      </>
                    ) : (
                      <>
                        <Save className="h-4 w-4" />
                        Save Changes
                      </>
                    )}
                  </Button>
                </div>
              </form>
            ) : (
              <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
                {/* Contact & Company Info */}
                <Card>
                  <CardHeader>
                    <CardTitle className="flex items-center gap-2 text-base">
                      <User className="h-4 w-4 text-zinc-500" />
                      Contact & Company Details
                    </CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-3 text-sm">
                    <div className="grid grid-cols-3 gap-2">
                      <span className="text-zinc-500">Contact Person</span>
                      <span className="col-span-2 font-medium text-zinc-900 dark:text-zinc-100">
                        {lead.contact_person_name || "—"}
                      </span>
                    </div>
                    <div className="grid grid-cols-3 gap-2">
                      <span className="text-zinc-500">Email</span>
                      <span className="col-span-2 break-all text-zinc-900 dark:text-zinc-100">
                        {lead.email || "—"}
                      </span>
                    </div>
                    <div className="grid grid-cols-3 gap-2">
                      <span className="text-zinc-500">Phone</span>
                      <span className="col-span-2 text-zinc-900 dark:text-zinc-100">
                        {lead.phone || "—"}
                      </span>
                    </div>
                    <div className="grid grid-cols-3 gap-2">
                      <span className="text-zinc-500">Company Size</span>
                      <span className="col-span-2 text-zinc-900 dark:text-zinc-100">
                        {lead.company_size || "—"}
                      </span>
                    </div>
                    <div className="grid grid-cols-3 gap-2">
                      <span className="text-zinc-500">Est. Revenue</span>
                      <span className="col-span-2 text-zinc-900 dark:text-zinc-100">
                        {lead.annual_revenue_estimate || "—"}
                      </span>
                    </div>
                    <div className="grid grid-cols-3 gap-2">
                      <span className="flex items-center gap-1 text-zinc-500">
                        <MapPin className="h-3.5 w-3.5" />
                        Address
                      </span>
                      <span className="col-span-2 text-zinc-900 dark:text-zinc-100">
                        {[lead.address, lead.city, lead.state, lead.country]
                          .filter(Boolean)
                          .join(", ") || "—"}
                      </span>
                    </div>
                  </CardContent>
                </Card>

                {/* Online Presence & Source */}
                <Card>
                  <CardHeader>
                    <CardTitle className="flex items-center gap-2 text-base">
                      <Globe className="h-4 w-4 text-zinc-500" />
                      Links & Source
                    </CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-3 text-sm">
                    <div className="grid grid-cols-3 gap-2">
                      <span className="text-zinc-500">Website</span>
                      <span className="col-span-2 truncate">
                        {lead.website ? (
                          <a
                            href={lead.website}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1 text-blue-600 hover:underline dark:text-blue-400"
                          >
                            {lead.website}
                            <ExternalLink className="h-3 w-3 shrink-0" />
                          </a>
                        ) : (
                          "—"
                        )}
                      </span>
                    </div>
                    <div className="grid grid-cols-3 gap-2">
                      <span className="text-zinc-500">LinkedIn</span>
                      <span className="col-span-2 truncate">
                        {lead.linkedin_url ? (
                          <a
                            href={lead.linkedin_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1 text-blue-600 hover:underline dark:text-blue-400"
                          >
                            {lead.linkedin_url}
                            <ExternalLink className="h-3 w-3 shrink-0" />
                          </a>
                        ) : (
                          "—"
                        )}
                      </span>
                    </div>
                    <div className="grid grid-cols-3 gap-2">
                      <span className="text-zinc-500">Facebook</span>
                      <span className="col-span-2 truncate">
                        {lead.facebook_url ? (
                          <a
                            href={lead.facebook_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1 text-blue-600 hover:underline dark:text-blue-400"
                          >
                            {lead.facebook_url}
                            <ExternalLink className="h-3 w-3 shrink-0" />
                          </a>
                        ) : (
                          "—"
                        )}
                      </span>
                    </div>
                    <div className="grid grid-cols-3 gap-2">
                      <span className="text-zinc-500">Instagram</span>
                      <span className="col-span-2 text-zinc-900 dark:text-zinc-100">
                        {lead.instagram_handle || "—"}
                      </span>
                    </div>
                    <div className="grid grid-cols-3 gap-2">
                      <span className="text-zinc-500">Source</span>
                      <span className="col-span-2 text-zinc-900 dark:text-zinc-100">
                        {lead.source || "—"}
                      </span>
                    </div>
                    <div className="grid grid-cols-3 gap-2">
                      <span className="text-zinc-500">Source URL</span>
                      <span className="col-span-2 truncate">
                        {lead.source_url ? (
                          <a
                            href={lead.source_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1 text-blue-600 hover:underline dark:text-blue-400"
                          >
                            {lead.source_url}
                            <ExternalLink className="h-3 w-3 shrink-0" />
                          </a>
                        ) : (
                          "—"
                        )}
                      </span>
                    </div>
                  </CardContent>
                </Card>
              </div>
            )}

            {/* Validation Status & Score Breakdown */}
            <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2 text-base">
                    <Building2 className="h-4 w-4 text-zinc-500" />
                    Validation Status
                  </CardTitle>
                </CardHeader>
                <CardContent className="space-y-2.5">
                  <ValidationPill label="Email Address" valid={lead.email_valid} />
                  <ValidationPill label="Phone Number" valid={lead.phone_valid} />
                  <ValidationPill label="Website Active" valid={lead.website_active} />
                  <div className="pt-2">
                    <div className="mb-1 flex items-center justify-between text-xs text-zinc-500">
                      <span>Data Completeness</span>
                      <span className="font-medium text-zinc-900 dark:text-zinc-100">
                        {lead.data_completeness ?? 0}%
                      </span>
                    </div>
                    <Progress value={lead.data_completeness ?? 0} />
                  </div>
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle className="text-base">
                    Score Breakdown ({lead.lead_score ?? 0}/100)
                  </CardTitle>
                </CardHeader>
                <CardContent className="space-y-2.5 text-sm">
                  {lead.score_breakdown &&
                  Object.keys(lead.score_breakdown).length > 0 ? (
                    Object.entries(lead.score_breakdown).map(([key, val]) => (
                      <div
                        key={key}
                        className="flex items-center justify-between border-b border-zinc-100 pb-1.5 last:border-none dark:border-zinc-800"
                      >
                        <span className="text-zinc-600 dark:text-zinc-300">
                          {formatBreakdownLabel(key)}
                        </span>
                        <span className="font-semibold text-zinc-900 dark:text-zinc-100">
                          {String(val)}
                        </span>
                      </div>
                    ))
                  ) : (
                    <p className="text-xs text-zinc-500">
                      Detailed score breakdown is not available for this lead.
                    </p>
                  )}
                </CardContent>
              </Card>
            </div>

            {/* Notes with Auto-Save & Contact History Timeline */}
            <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
              <Card>
                <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                  <CardTitle className="text-base">Notes</CardTitle>
                  <span className="text-xs text-zinc-500">
                    {notesStatus === "saving" && "Saving…"}
                    {notesStatus === "saved" && "Saved"}
                    {notesStatus === "error" && (
                      <span className="text-red-500">Failed to save</span>
                    )}
                  </span>
                </CardHeader>
                <CardContent>
                  <Textarea
                    aria-label="Lead notes"
                    rows={5}
                    placeholder="Add outreach notes, call summaries, or follow-up reminders…"
                    value={notesValue}
                    onChange={(e) => {
                      setNotesValue(e.target.value);
                      setNotesStatus("idle");
                    }}
                    onBlur={() => persistNotes(notesValue)}
                  />
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2 text-base">
                    <Clock className="h-4 w-4 text-zinc-500" />
                    Contact History
                  </CardTitle>
                </CardHeader>
                <CardContent className="space-y-4 text-sm">
                  {lead.last_contacted_at || (lead.contact_count ?? 0) > 0 ? (
                    <ol className="relative space-y-4 border-l border-zinc-200 pl-4 dark:border-zinc-800">
                      <li>
                        <span className="absolute -left-1.5 mt-1.5 h-3 w-3 rounded-full border border-white bg-emerald-500 dark:border-zinc-950" />
                        <p className="font-medium text-zinc-900 dark:text-zinc-100">
                          Last Contacted via{" "}
                          {lead.last_contact_method
                            ? lead.last_contact_method.toUpperCase()
                            : "Outreach"}
                        </p>
                        <p className="text-xs text-zinc-500">
                          {formatDateTime(lead.last_contacted_at)} · Total touches:{" "}
                          {lead.contact_count ?? 1}
                        </p>
                      </li>
                      <li>
                        <span className="absolute -left-1.5 mt-1.5 h-3 w-3 rounded-full border border-white bg-zinc-400 dark:border-zinc-950" />
                        <p className="font-medium text-zinc-900 dark:text-zinc-100">
                          Lead Created
                        </p>
                        <p className="text-xs text-zinc-500">
                          {formatDateTime(lead.created_at)}
                        </p>
                      </li>
                    </ol>
                  ) : (
                    <div className="space-y-3">
                      <p className="text-xs text-zinc-500">
                        No outreach recorded yet.
                      </p>
                      <div className="border-l border-zinc-200 pl-4 dark:border-zinc-800">
                        <p className="font-medium text-zinc-900 dark:text-zinc-100">
                          Lead Created
                        </p>
                        <p className="text-xs text-zinc-500">
                          {formatDateTime(lead.created_at)}
                        </p>
                      </div>
                    </div>
                  )}
                </CardContent>
              </Card>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
