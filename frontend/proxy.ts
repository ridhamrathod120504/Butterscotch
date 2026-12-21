import { type NextRequest, NextResponse } from "next/server";

/**
 * Next.js proxy (middleware) for protected routes.
 *
 * Dashboard routes (under /dashboard) require authentication.
 * Auth routes (/login, /signup) redirect authenticated users to the dashboard.
 *
 * Token detection: reads the `auth-token` cookie that the client-side authStore
 * sets whenever the user logs in or the store rehydrates from localStorage.
 */

const DASHBOARD_PREFIX = "/dashboard";
const AUTH_PATHS = ["/login", "/signup"];

export function proxy(request: NextRequest) {
  const { pathname } = request.nextUrl;
  const token = request.cookies.get("auth-token")?.value;
  const isAuthenticated = Boolean(token);

  // Redirect authenticated users away from login/signup
  if (isAuthenticated && AUTH_PATHS.some((p) => pathname === p || pathname.startsWith(p + "/"))) {
    return NextResponse.redirect(new URL(DASHBOARD_PREFIX, request.url));
  }

  // Redirect unauthenticated users away from dashboard routes
  if (!isAuthenticated && pathname.startsWith(DASHBOARD_PREFIX)) {
    const loginUrl = new URL("/login", request.url);
    loginUrl.searchParams.set("callbackUrl", pathname);
    return NextResponse.redirect(loginUrl);
  }

  return NextResponse.next();
}

export const config = {
  /*
   * Match dashboard and auth routes, but skip:
   * - Next.js internals (_next/static, _next/image)
   * - Public static files (favicon, images, etc.)
   * - API routes
   */
  matcher: [
    "/dashboard/:path*",
    "/login",
    "/signup",
  ],
};
