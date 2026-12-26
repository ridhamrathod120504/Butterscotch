"use client";

import React, { useEffect, useCallback, useState } from "react";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import {
  ArrowLeft,
  ArrowRight,
  Check,
  Building2,
  FileText,
  Info,
  Upload,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { api, ApiError } from "@/lib/api";
import { useWorkspaceStore } from "@/stores/workspaceStore";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Progress } from "@/components/ui/progress";
import { FileUpload } from "@/components/shared/FileUpload";

// ─── Constants ───────────────────────────────────────────────────────────────

const AUTOSAVE_KEY = "business_onboarding_draft";
const AUTOSAVE_INTERVAL_MS = 30_000;

const STEPS = [
  { id: 1, label: "Basic Info", icon: Building2 },
  { id: 2, label: "Details", icon: Info },
  { id: 3, label: "Documents", icon: Upload },
  { id: 4, label: "Review", icon: FileText },
] as const;

const INDUSTRIES = [
  "Technology",
  "Healthcare",
  "Finance",
  "Retail",
  "Manufacturing",
  "Education",
  "Real Estate",
  "Media & Entertainment",
  "Professional Services",
  "Non-Profit",
  "Government",
  "Other",
] as const;

const COMPANY_SIZES = [
  "1–10",
  "11–50",
  "51–200",
  "201–500",
  "501–1,000",
  "1,000+",
] as const;

// ─── Validation schema ────────────────────────────────────────────────────────

const formSchema = z.object({
  // Step 1
  company_name: z
    .string()
    .min(2, "Company name must be at least 2 characters")
    .max(100, "Company name must be at most 100 characters"),
  industry: z.string().min(1, "Please select an industry"),

  // Step 2
  target_customer: z
    .string()
    .min(50, "Target customer description must be at least 50 characters")
    .max(500, "Target customer description must be at most 500 characters"),
  offerings: z
    .string()
    .min(50, "Offerings description must be at least 50 characters")
    .max(500, "Offerings description must be at most 500 characters"),
  company_size: z.string().optional(),
  geographic_focus: z.string().optional(),

  // Step 3
  website_url: z
    .string()
    .optional()
    .refine(
      (val) => {
        if (!val || val.trim() === "") return true;
        try {
          new URL(val.startsWith("http") ? val : `https://${val}`);
          return true;
        } catch {
          return false;
        }
      },
      { message: "Please enter a valid URL" }
    ),
  additional_context: z.string().max(500, "Must be at most 500 characters").optional(),
});

type FormData = z.infer<typeof formSchema>;

// ─── Step validation fields ───────────────────────────────────────────────────

const STEP_FIELDS: Record<number, (keyof FormData)[]> = {
  1: ["company_name", "industry"],
  2: ["target_customer", "offerings", "company_size", "geographic_focus"],
  3: ["website_url", "additional_context"],
  4: [],
};

// ─── Helpers ──────────────────────────────────────────────────────────────────

function CharCounter({
  value,
  min,
  max,
}: {
  value: string;
  min?: number;
  max: number;
}) {
  const len = value?.length ?? 0;
  const remaining = max - len;
  const belowMin = min !== undefined && len < min && len > 0;
  const overMax = len > max;

  return (
    <span
      className={cn(
        "text-xs tabular-nums",
        overMax
          ? "text-red-500"
          : belowMin
          ? "text-amber-500"
          : remaining <= 50
          ? "text-amber-500"
          : "text-zinc-400"
      )}
    >
      {len}/{max}
      {min !== undefined && len < min && len > 0 && (
        <span className="ml-1 text-amber-500">({min - len} more needed)</span>
      )}
    </span>
  );
}

function FieldError({ message }: { message?: string }) {
  if (!message) return null;
  return <p className="mt-1 text-xs text-red-500">{message}</p>;
}

// ─── Step components ──────────────────────────────────────────────────────────

function StepBasicInfo({
  form,
}: {
  form: ReturnType<typeof useForm<FormData>>;
}) {
  const {
    register,
    watch,
    formState: { errors },
  } = form;
  const companyName = watch("company_name") ?? "";

  return (
    <div className="space-y-5">
      <div>
        <div className="mb-1 flex items-center justify-between">
          <Label htmlFor="company_name">
            Company Name <span className="text-red-500">*</span>
          </Label>
          <span className="text-xs text-zinc-400">{companyName.length}/100</span>
        </div>
        <Input
          id="company_name"
          placeholder="Acme Corporation"
          aria-invalid={!!errors.company_name}
          {...register("company_name")}
        />
        <FieldError message={errors.company_name?.message} />
      </div>

      <div>
        <Label htmlFor="industry" className="mb-1 block">
          Industry <span className="text-red-500">*</span>
        </Label>
        <Select
          id="industry"
          aria-invalid={!!errors.industry}
          {...register("industry")}
        >
          <option value="">Select an industry…</option>
          {INDUSTRIES.map((ind) => (
            <option key={ind} value={ind}>
              {ind}
            </option>
          ))}
        </Select>
        <FieldError message={errors.industry?.message} />
      </div>
    </div>
  );
}

function StepDetails({
  form,
}: {
  form: ReturnType<typeof useForm<FormData>>;
}) {
  const {
    register,
    watch,
    formState: { errors },
  } = form;
  const targetCustomer = watch("target_customer") ?? "";
  const offerings = watch("offerings") ?? "";

  return (
    <div className="space-y-5">
      <div>
        <div className="mb-1 flex items-center justify-between">
          <Label htmlFor="target_customer">
            Target Customer <span className="text-red-500">*</span>
          </Label>
          <CharCounter value={targetCustomer} min={50} max={500} />
        </div>
        <Textarea
          id="target_customer"
          rows={4}
          placeholder="Describe your ideal customer — their role, company type, pain points, and needs…"
          aria-invalid={!!errors.target_customer}
          {...register("target_customer")}
        />
        <FieldError message={errors.target_customer?.message} />
      </div>

      <div>
        <div className="mb-1 flex items-center justify-between">
          <Label htmlFor="offerings">
            Product / Service Offerings <span className="text-red-500">*</span>
          </Label>
          <CharCounter value={offerings} min={50} max={500} />
        </div>
        <Textarea
          id="offerings"
          rows={4}
          placeholder="Describe what you sell or offer — key features, benefits, and differentiators…"
          aria-invalid={!!errors.offerings}
          {...register("offerings")}
        />
        <FieldError message={errors.offerings?.message} />
      </div>

      <div className="grid gap-5 sm:grid-cols-2">
        <div>
          <Label htmlFor="company_size" className="mb-1 block">
            Company Size
          </Label>
          <Select id="company_size" {...register("company_size")}>
            <option value="">Select size…</option>
            {COMPANY_SIZES.map((size) => (
              <option key={size} value={size}>
                {size} employees
              </option>
            ))}
          </Select>
        </div>

        <div>
          <Label htmlFor="geographic_focus" className="mb-1 block">
            Geographic Focus
          </Label>
          <Input
            id="geographic_focus"
            placeholder="e.g. North America, Global, EMEA…"
            {...register("geographic_focus")}
          />
        </div>
      </div>
    </div>
  );
}

function StepDocuments({
  form,
  documentUrls,
  onDocumentUrlsChange,
}: {
  form: ReturnType<typeof useForm<FormData>>;
  documentUrls: string[];
  onDocumentUrlsChange: (urls: string[]) => void;
}) {
  const {
    register,
    watch,
    formState: { errors },
  } = form;
  const additionalContext = watch("additional_context") ?? "";

  return (
    <div className="space-y-5">
      <div>
        <Label htmlFor="website_url" className="mb-1 block">
          Website URL
        </Label>
        <Input
          id="website_url"
          type="text"
          placeholder="https://yourcompany.com"
          aria-invalid={!!errors.website_url}
          {...register("website_url")}
        />
        <FieldError message={errors.website_url?.message} />
      </div>

      <div>
        <div className="mb-1 flex items-center justify-between">
          <Label htmlFor="additional_context">Additional Context</Label>
          <CharCounter value={additionalContext} max={500} />
        </div>
        <Textarea
          id="additional_context"
          rows={4}
          placeholder="Any additional information that might help generate better leads…"
          {...register("additional_context")}
        />
        <FieldError message={errors.additional_context?.message} />
      </div>

      {/* File upload — task 2.3 */}
      <div>
        <Label className="mb-2 block">
          Supporting Documents
          <span className="ml-1.5 text-xs font-normal text-zinc-400">(optional)</span>
        </Label>
        <FileUpload
          initialUrls={documentUrls}
          onUploadComplete={onDocumentUrlsChange}
        />
        {documentUrls.length > 0 && (
          <p className="mt-1.5 text-xs text-zinc-400">
            {documentUrls.length} document{documentUrls.length !== 1 ? "s" : ""} attached
          </p>
        )}
      </div>
    </div>
  );
}

function ReviewRow({ label, value }: { label: string; value?: string }) {
  if (!value || value.trim() === "") return null;
  return (
    <div className="grid grid-cols-[140px_1fr] gap-2 py-2 text-sm">
      <span className="font-medium text-zinc-500">{label}</span>
      <span className="break-words text-zinc-900 dark:text-zinc-100">
        {value}
      </span>
    </div>
  );
}

function StepReview({ values, documentUrls }: { values: FormData; documentUrls: string[] }) {
  return (
    <div className="space-y-6">
      <section>
        <h3 className="mb-3 text-sm font-semibold uppercase tracking-wide text-zinc-500">
          Basic Info
        </h3>
        <div className="divide-y divide-zinc-100 rounded-lg border border-zinc-200 px-4 dark:divide-zinc-700 dark:border-zinc-700">
          <ReviewRow label="Company Name" value={values.company_name} />
          <ReviewRow label="Industry" value={values.industry} />
        </div>
      </section>

      <section>
        <h3 className="mb-3 text-sm font-semibold uppercase tracking-wide text-zinc-500">
          Details
        </h3>
        <div className="divide-y divide-zinc-100 rounded-lg border border-zinc-200 px-4 dark:divide-zinc-700 dark:border-zinc-700">
          <ReviewRow label="Target Customer" value={values.target_customer} />
          <ReviewRow label="Offerings" value={values.offerings} />
          <ReviewRow label="Company Size" value={values.company_size} />
          <ReviewRow label="Geographic Focus" value={values.geographic_focus} />
        </div>
      </section>

      <section>
        <h3 className="mb-3 text-sm font-semibold uppercase tracking-wide text-zinc-500">
          Documents
        </h3>
        <div className="divide-y divide-zinc-100 rounded-lg border border-zinc-200 px-4 dark:divide-zinc-700 dark:border-zinc-700">
          <ReviewRow label="Website URL" value={values.website_url} />
          <ReviewRow
            label="Additional Context"
            value={values.additional_context}
          />
          {documentUrls.length > 0 && (
            <div className="grid grid-cols-[140px_1fr] gap-2 py-2 text-sm">
              <span className="font-medium text-zinc-500">Documents</span>
              <ul className="space-y-0.5">
                {documentUrls.map((url, i) => (
                  <li key={i} className="truncate text-zinc-900 dark:text-zinc-100">
                    <a
                      href={url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="underline hover:text-zinc-600"
                    >
                      {url.split("/").pop() ?? `Document ${i + 1}`}
                    </a>
                  </li>
                ))}
              </ul>
            </div>
          )}
          {!values.website_url && !values.additional_context && documentUrls.length === 0 && (
            <p className="py-3 text-sm text-zinc-400">No optional details provided.</p>
          )}
        </div>
      </section>
    </div>
  );
}

// ─── Main page ────────────────────────────────────────────────────────────────

export default function NewBusinessPage() {
  const router = useRouter();
  const { currentWorkspace, setWorkspaces } = useWorkspaceStore();
  const [currentStep, setCurrentStep] = useState(1);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [lastSaved, setLastSaved] = useState<Date | null>(null);
  // Document URLs collected from the FileUpload component (task 2.3)
  const [documentUrls, setDocumentUrls] = useState<string[]>([]);

  const form = useForm<FormData>({
    resolver: zodResolver(formSchema),
    mode: "onChange",
    defaultValues: {
      company_name: "",
      industry: "",
      target_customer: "",
      offerings: "",
      company_size: "",
      geographic_focus: "",
      website_url: "",
      additional_context: "",
    },
  });

  const { handleSubmit, trigger, watch, getValues, reset } = form;

  // Hydrate saved draft on client only to avoid SSR hydration mismatch (#418)
  useEffect(() => {
    const draft = loadDraft();
    if (Object.keys(draft).length > 0) {
      reset((prev) => ({ ...prev, ...draft }));
    }
  }, [reset]);

  // ── Auto-save ──────────────────────────────────────────────────────────────

  const saveDraft = useCallback(() => {
    try {
      const values = getValues();
      localStorage.setItem(AUTOSAVE_KEY, JSON.stringify(values));
      setLastSaved(new Date());
    } catch {
      // localStorage unavailable (SSR, private mode quota exceeded)
    }
  }, [getValues]);

  useEffect(() => {
    const timer = setInterval(saveDraft, AUTOSAVE_INTERVAL_MS);
    return () => clearInterval(timer);
  }, [saveDraft]);

  // Save immediately on unmount
  useEffect(() => {
    return () => {
      saveDraft();
    };
  }, [saveDraft]);

  // ── Step navigation ────────────────────────────────────────────────────────

  async function goNext() {
    const fieldsToValidate = STEP_FIELDS[currentStep];
    const valid = await trigger(fieldsToValidate);
    if (!valid) return;

    // Also manually save on step transition
    saveDraft();
    setCurrentStep((s) => Math.min(s + 1, STEPS.length));
  }

  function goBack() {
    setCurrentStep((s) => Math.max(s - 1, 1));
  }

  // ── Submit ─────────────────────────────────────────────────────────────────

  async function onSubmit(data: FormData) {
    setIsSubmitting(true);
    setSubmitError(null);
    try {
      let workspaceId = currentWorkspace?.id;
      if (!workspaceId) {
        const wsRes = await api.get<{ workspaces: Array<{ id: string; name: string; role?: string }> }>("/api/v1/workspaces");
        if (wsRes.workspaces?.length) {
          setWorkspaces(wsRes.workspaces as Parameters<typeof setWorkspaces>[0]);
          workspaceId = wsRes.workspaces[0].id;
        }
      }

      if (!workspaceId) {
        throw new Error("No workspace found. Please refresh or create a workspace first.");
      }

      const rawWebsite = data.website_url?.trim();
      const websiteUrl = rawWebsite
        ? /^https?:\/\//i.test(rawWebsite)
          ? rawWebsite
          : `https://${rawWebsite}`
        : null;

      const geoFocus = data.geographic_focus
        ? data.geographic_focus
            .split(",")
            .map((s) => s.trim())
            .filter(Boolean)
        : [];

      const payload = {
        workspace_id: workspaceId,
        company_name: data.company_name.trim(),
        industry: data.industry,
        target_customer: data.target_customer.trim(),
        offerings: data.offerings.trim(),
        company_size: data.company_size?.trim() || null,
        geographic_focus: geoFocus,
        website_url: websiteUrl,
        additional_context: data.additional_context?.trim() || null,
        document_urls: documentUrls,
      };

      const res = await api.post<{ business: { id: string }; job_id: string | null }>(
        "/api/v1/businesses/",
        payload
      );

      localStorage.removeItem(AUTOSAVE_KEY);
      if (res.business?.id) {
        router.push(`/businesses/${res.business.id}`);
      } else {
        router.push("/dashboard?onboarding=complete");
      }
    } catch (err) {
      const message =
        err instanceof ApiError
          ? err.message
          : err instanceof Error
          ? err.message
          : "Failed to create business. Please try again.";
      setSubmitError(message);
      setIsSubmitting(false);
    }
  }

  const progressPercent = ((currentStep - 1) / (STEPS.length - 1)) * 100;
  const values = watch();

  // ── Render ─────────────────────────────────────────────────────────────────

  return (
    <div className="mx-auto w-full max-w-2xl px-4 py-6 sm:px-6">
      {/* Page header */}
      <div className="mb-6">
        <button
          type="button"
          onClick={() => router.back()}
          className="mb-4 flex items-center gap-1 text-sm text-zinc-500 hover:text-zinc-900 dark:hover:text-zinc-100"
        >
          <ArrowLeft className="h-4 w-4" />
          Back
        </button>
        <h1 className="text-2xl font-bold tracking-tight text-zinc-900 dark:text-zinc-50">
          Add a Business
        </h1>
        <p className="mt-1 text-sm text-zinc-500">
          Provide details about the business so we can generate targeted leads.
        </p>
      </div>

      {/* Step indicators */}
      <div className="mb-6">
        <div className="mb-3 flex items-center justify-between">
          {STEPS.map((step) => {
            const Icon = step.icon;
            const done = currentStep > step.id;
            const active = currentStep === step.id;
            return (
              <div key={step.id} className="flex flex-1 flex-col items-center">
                <div
                  className={cn(
                    "flex h-8 w-8 items-center justify-center rounded-full border-2 text-xs font-semibold transition-colors",
                    done
                      ? "border-zinc-900 bg-zinc-900 text-white dark:border-zinc-50 dark:bg-zinc-50 dark:text-zinc-900"
                      : active
                      ? "border-zinc-900 bg-white text-zinc-900 dark:border-zinc-50 dark:bg-zinc-900 dark:text-zinc-50"
                      : "border-zinc-200 bg-white text-zinc-400 dark:border-zinc-700 dark:bg-zinc-900"
                  )}
                >
                  {done ? <Check className="h-4 w-4" /> : <Icon className="h-4 w-4" />}
                </div>
                <span
                  className={cn(
                    "mt-1 hidden text-xs font-medium sm:block",
                    active
                      ? "text-zinc-900 dark:text-zinc-50"
                      : "text-zinc-400 dark:text-zinc-500"
                  )}
                >
                  {step.label}
                </span>
              </div>
            );
          })}
        </div>
        <Progress value={progressPercent} className="h-1" />
      </div>

      {/* Form card */}
      <form onSubmit={handleSubmit(onSubmit)} noValidate>
        <Card>
          <CardHeader className="pb-4">
            <div className="flex items-center justify-between">
              <div>
                <Badge variant="secondary" className="mb-2 text-xs">
                  Step {currentStep} of {STEPS.length}
                </Badge>
                <CardTitle className="text-lg">
                  {STEPS[currentStep - 1].label}
                </CardTitle>
                <CardDescription>
                  {currentStep === 1 && "Start with the company basics."}
                  {currentStep === 2 && "Tell us about your customers and what you offer."}
                  {currentStep === 3 && "Add optional supporting materials."}
                  {currentStep === 4 && "Review everything before submitting."}
                </CardDescription>
              </div>
              {lastSaved && (
                <span className="hidden shrink-0 text-xs text-zinc-400 sm:block">
                  Saved {lastSaved.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
                </span>
              )}
            </div>
          </CardHeader>

          <CardContent>
            {currentStep === 1 && <StepBasicInfo form={form} />}
            {currentStep === 2 && <StepDetails form={form} />}
            {currentStep === 3 && (
              <StepDocuments
                form={form}
                documentUrls={documentUrls}
                onDocumentUrlsChange={setDocumentUrls}
              />
            )}
            {currentStep === 4 && <StepReview values={values as FormData} documentUrls={documentUrls} />}
          </CardContent>

          {submitError && (
            <div className="mx-6 mb-4 rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-red-900/50 dark:bg-red-950/30 dark:text-red-400">
              {submitError}
            </div>
          )}

          {/* Navigation footer */}
          <div className="flex items-center justify-between border-t border-zinc-100 p-6 dark:border-zinc-700">
            <Button
              type="button"
              variant="outline"
              onClick={goBack}
              disabled={currentStep === 1}
            >
              <ArrowLeft className="h-4 w-4" />
              Back
            </Button>

            {currentStep < STEPS.length ? (
              <Button key="next-btn" type="button" onClick={goNext}>
                Next
                <ArrowRight className="h-4 w-4" />
              </Button>
            ) : (
              <Button key="submit-btn" type="submit" disabled={isSubmitting}>
                {isSubmitting ? (
                  <>
                    <span className="animate-spin">⟳</span>
                    Submitting…
                  </>
                ) : (
                  <>
                    <Check className="h-4 w-4" />
                    Submit
                  </>
                )}
              </Button>
            )}
          </div>
        </Card>
      </form>

      {/* Mobile auto-save notice */}
      {lastSaved && (
        <p className="mt-3 text-center text-xs text-zinc-400 sm:hidden">
          Draft saved at{" "}
          {lastSaved.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
        </p>
      )}
    </div>
  );
}

// ─── Draft persistence helpers ────────────────────────────────────────────────

function loadDraft(): Partial<FormData> {
  if (typeof window === "undefined") return {};
  try {
    const raw = localStorage.getItem(AUTOSAVE_KEY);
    if (!raw) return {};
    return JSON.parse(raw) as Partial<FormData>;
  } catch {
    return {};
  }
}
