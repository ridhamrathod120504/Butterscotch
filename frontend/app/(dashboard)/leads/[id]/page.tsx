import { Suspense } from "react";
import { Loader2 } from "lucide-react";
import { LeadDetailView } from "./LeadDetailView";

/**
 * Server Component wrapper for /leads/[id].
 *
 * Next.js 16 cacheComponents mode requires client-side hooks (useParams,
 * useRouter) to be inside a <Suspense> boundary on dynamic segments.
 */
export default function LeadDetailPage() {
  return (
    <Suspense
      fallback={
        <div className="flex h-64 items-center justify-center gap-2 text-sm text-zinc-500">
          <Loader2 className="h-5 w-5 animate-spin" />
          Loading lead…
        </div>
      }
    >
      <LeadDetailView />
    </Suspense>
  );
}
