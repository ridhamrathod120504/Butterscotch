import { create } from "zustand";
import { persist } from "zustand/middleware";

export interface AuthUser {
  id: string;
  email: string;
  name: string;
}

interface AuthState {
  user: AuthUser | null;
  token: string | null;
  isAuthenticated: boolean;
  setAuth: (user: AuthUser, token: string) => void;
  clearAuth: () => void;
}

/** Sync the token to a cookie so the Next.js middleware can read it on the server. */
function syncTokenCookie(token: string | null) {
  if (typeof document === "undefined") return;
  if (token) {
    // SameSite=Lax, no HttpOnly so JS can clear it, path=/ so all routes can read it
    document.cookie = `auth-token=${encodeURIComponent(token)}; path=/; SameSite=Lax`;
  } else {
    // Clear the cookie by setting an expired date
    document.cookie = "auth-token=; path=/; SameSite=Lax; expires=Thu, 01 Jan 1970 00:00:00 GMT";
  }
}

/** Clear workspace & draft storage when switching users or logging out. */
function clearSessionCaches() {
  if (typeof window === "undefined") return;
  try {
    localStorage.removeItem("workspace-storage");
    localStorage.removeItem("business_onboarding_draft");
  } catch {
    // ignore storage errors
  }
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set, get) => ({
      user: null,
      token: null,
      isAuthenticated: false,

      setAuth: (user, token) => {
        const prevUserId = get().user?.id;
        if (prevUserId && prevUserId !== user.id) {
          clearSessionCaches();
        }
        syncTokenCookie(token);
        set({ user, token, isAuthenticated: true });
      },

      clearAuth: () => {
        syncTokenCookie(null);
        clearSessionCaches();
        set({ user: null, token: null, isAuthenticated: false });
      },
    }),
    {
      name: "auth-storage",
      // Only persist user and token; isAuthenticated is derived on rehydration
      partialize: (state) => ({ user: state.user, token: state.token }),
      onRehydrateStorage: () => (state) => {
        if (state) {
          state.isAuthenticated = !!(state.user && state.token);
          // Re-sync cookie in case it was cleared externally
          syncTokenCookie(state.token ?? null);
        }
      },
    }
  )
);
