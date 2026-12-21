/**
 * Frontend error reporting helper.
 *
 * Forwards runtime errors to Sentry when NEXT_PUBLIC_SENTRY_DSN and window.Sentry
 * are configured, and logs structured error context to console.
 */

export function reportFrontendError(
  error: Error & { digest?: string },
  context?: Record<string, unknown>
): void {
  const dsn = process.env.NEXT_PUBLIC_SENTRY_DSN;
  if (dsn && typeof window !== "undefined") {
    const maybeSentry = (
      window as unknown as {
        Sentry?: {
          captureException?: (
            err: unknown,
            ctx?: Record<string, unknown>
          ) => void;
        };
      }
    ).Sentry;
    if (typeof maybeSentry?.captureException === "function") {
      maybeSentry.captureException(error, { extra: context });
      return;
    }
  }

  console.error("[monitoring] Unhandled frontend error", {
    message: error.message,
    digest: error.digest,
    ...context,
  });
}
