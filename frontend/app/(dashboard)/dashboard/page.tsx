import { Suspense } from "react";
import { Loader2 } from "lucide-react";
import { DashboardView } from "./DashboardView";

/**
 * Dashboard home page (Req 30).
 *
 * Server Component shell — interactive data-fetching and WebSocket logic
 * lives in DashboardView ("use client") wrapped in Suspense so the shell
 * streaks in fast.
 */
export default function DashboardPage() {
  return (
    <Suspense
      fallback={
        <div className="flex h-64 items-center justify-center gap-2 text-sm text-zinc-500">
          <Loader2 className="h-5 w-5 animate-spin" />
          Loading dashboard…
        </div>
      }
    >
      <DashboardView />
    </Suspense>
  );
}
