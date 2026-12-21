import { Suspense } from "react";
import { Loader2 } from "lucide-react";
import { BusinessDetailView } from "./BusinessDetailView";

/**
 * Server Component wrapper.
 *
 * Next.js 16 cacheComponents mode requires client-side hooks (useParams,
 * useRouter) to be inside a <Suspense> boundary on dynamic segments.
 * The actual page logic lives in BusinessDetailView.tsx ("use client").
 */
export default function BusinessDetailPage() {
  return (
    <Suspense
      fallback={
        <div className="flex h-64 items-center justify-center gap-2 text-sm text-zinc-500">
          <Loader2 className="h-5 w-5 animate-spin" />
          Loading…
        </div>
      }
    >
      <BusinessDetailView />
    </Suspense>
  );
}
