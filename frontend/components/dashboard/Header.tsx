"use client";

import { useState, useRef, useEffect } from "react";
import { useRouter } from "next/navigation";
import { ChevronDown, LogOut, Plus, User } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { useAuthStore } from "@/stores/authStore";
import { useWorkspaceStore, type Workspace } from "@/stores/workspaceStore";
import { cn } from "@/lib/utils";

export function Header() {
  const router = useRouter();
  const { user, token, clearAuth } = useAuthStore();
  const { currentWorkspace, workspaces, setWorkspaces, setCurrentWorkspace, clearWorkspaces } =
    useWorkspaceStore();

  const [menuOpen, setMenuOpen] = useState(false);
  const [workspaceMenuOpen, setWorkspaceMenuOpen] = useState(false);
  const [creatingWorkspace, setCreatingWorkspace] = useState(false);
  const [newWorkspaceName, setNewWorkspaceName] = useState("");
  const [workspaceError, setWorkspaceError] = useState<string | null>(null);
  const userMenuRef = useRef<HTMLDivElement>(null);
  const workspaceMenuRef = useRef<HTMLDivElement>(null);

  // Sync user's workspaces from API when authenticated user changes
  useEffect(() => {
    if (!token) {
      clearWorkspaces();
      return;
    }
    let active = true;
    api
      .get<{ workspaces: Workspace[] }>("/api/v1/workspaces")
      .then((res) => {
        if (active && Array.isArray(res.workspaces)) {
          setWorkspaces(res.workspaces);
        }
      })
      .catch(() => {
        // Keep existing store state if API is unreachable
      });
    return () => {
      active = false;
    };
  }, [token, user?.id, setWorkspaces, clearWorkspaces]);

  async function handleCreateWorkspace(e: React.FormEvent) {
    e.preventDefault();
    const trimmed = newWorkspaceName.trim();
    if (trimmed.length < 2) {
      setWorkspaceError("Name must be at least 2 characters.");
      return;
    }
    setCreatingWorkspace(true);
    setWorkspaceError(null);
    try {
      const res = await api.post<{ workspace: Workspace }>("/api/v1/workspaces", {
        name: trimmed,
      });
      const updated = [...workspaces, res.workspace];
      setWorkspaces(updated);
      setCurrentWorkspace(res.workspace);
      setNewWorkspaceName("");
      setWorkspaceMenuOpen(false);
    } catch (err) {
      setWorkspaceError(
        err instanceof ApiError ? err.message : "Failed to create workspace."
      );
    } finally {
      setCreatingWorkspace(false);
    }
  }

  // Close menus on outside click
  useEffect(() => {
    function handleClickOutside(e: MouseEvent) {
      if (
        userMenuRef.current &&
        !userMenuRef.current.contains(e.target as Node)
      ) {
        setMenuOpen(false);
      }
      if (
        workspaceMenuRef.current &&
        !workspaceMenuRef.current.contains(e.target as Node)
      ) {
        setWorkspaceMenuOpen(false);
      }
    }
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  function handleLogout() {
    clearWorkspaces();
    clearAuth();
    router.push("/login");
  }

  const initials = user?.name
    ? user.name
        .split(" ")
        .map((n) => n[0])
        .join("")
        .toUpperCase()
        .slice(0, 2)
    : "?";

  return (
    <header className="flex h-16 items-center justify-between border-b border-zinc-200 bg-white px-6 dark:border-zinc-800 dark:bg-zinc-900">
      {/* Workspace switcher */}
      <div className="relative" ref={workspaceMenuRef}>
        <button
          type="button"
          onClick={() => setWorkspaceMenuOpen((o) => !o)}
          className="flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-sm font-medium text-zinc-700 transition-colors hover:bg-zinc-100 dark:text-zinc-200 dark:hover:bg-zinc-800"
          aria-haspopup="listbox"
          aria-expanded={workspaceMenuOpen}
        >
          <span className="max-w-[200px] truncate">
            {currentWorkspace?.name ?? "No workspace"}
          </span>
          <ChevronDown className="h-4 w-4 shrink-0 text-zinc-400" />
        </button>

        {workspaceMenuOpen && (
          <div className="absolute left-0 top-full z-50 mt-1.5 w-64 rounded-xl border border-zinc-200 bg-white py-1 shadow-lg dark:border-zinc-700 dark:bg-zinc-900">
            {workspaces.map((ws) => (
              <button
                key={ws.id}
                type="button"
                role="option"
                aria-selected={ws.id === currentWorkspace?.id}
                onClick={() => {
                  setCurrentWorkspace(ws);
                  setWorkspaceMenuOpen(false);
                }}
                className={cn(
                  "flex w-full items-center justify-between px-4 py-2 text-left text-sm transition-colors",
                  ws.id === currentWorkspace?.id
                    ? "bg-zinc-100 font-medium text-zinc-900 dark:bg-zinc-800 dark:text-zinc-50"
                    : "text-zinc-700 hover:bg-zinc-50 dark:text-zinc-300 dark:hover:bg-zinc-800"
                )}
              >
                <span className="truncate">{ws.name}</span>
                {ws.role && (
                  <span className="ml-2 text-[11px] uppercase text-zinc-400">
                    {ws.role}
                  </span>
                )}
              </button>
            ))}

            <form
              onSubmit={handleCreateWorkspace}
              className="mt-1 border-t border-zinc-100 px-3 pt-2 pb-1.5 dark:border-zinc-800"
            >
              <div className="flex items-center gap-1.5">
                <input
                  type="text"
                  placeholder="New workspace…"
                  value={newWorkspaceName}
                  disabled={creatingWorkspace}
                  onChange={(e) => setNewWorkspaceName(e.target.value)}
                  className="h-7 flex-1 rounded-md border border-zinc-200 bg-white px-2 text-xs text-zinc-900 focus:outline-none focus:ring-1 focus:ring-zinc-900 dark:border-zinc-700 dark:bg-zinc-800 dark:text-zinc-100"
                />
                <button
                  type="submit"
                  disabled={creatingWorkspace}
                  aria-label="Create workspace"
                  className="inline-flex h-7 items-center gap-1 rounded-md bg-zinc-900 px-2 text-xs font-medium text-white hover:bg-zinc-800 disabled:opacity-50 dark:bg-zinc-100 dark:text-zinc-900"
                >
                  <Plus className="h-3.5 w-3.5" />
                  Add
                </button>
              </div>
              {workspaceError && (
                <p className="mt-1 text-[11px] text-red-600 dark:text-red-400">
                  {workspaceError}
                </p>
              )}
            </form>
          </div>
        )}
      </div>

      {/* User menu */}
      <div className="relative" ref={userMenuRef}>
        <button
          type="button"
          onClick={() => setMenuOpen((o) => !o)}
          className="flex items-center gap-2 rounded-lg px-2.5 py-1.5 text-sm transition-colors hover:bg-zinc-100 dark:hover:bg-zinc-800"
          aria-haspopup="menu"
          aria-expanded={menuOpen}
        >
          {/* Avatar */}
          <span className="flex h-7 w-7 items-center justify-center rounded-full bg-zinc-900 text-xs font-semibold text-white dark:bg-zinc-100 dark:text-zinc-900">
            {initials}
          </span>
          <span className="hidden max-w-[140px] truncate text-zinc-700 dark:text-zinc-300 sm:block">
            {user?.name ?? user?.email}
          </span>
          <ChevronDown className="h-4 w-4 shrink-0 text-zinc-400" />
        </button>

        {menuOpen && (
          <div className="absolute right-0 top-full z-50 mt-1.5 w-52 rounded-xl border border-zinc-200 bg-white py-1 shadow-lg dark:border-zinc-700 dark:bg-zinc-900">
            {/* User info */}
            <div className="border-b border-zinc-100 px-4 py-2.5 dark:border-zinc-800">
              <p className="truncate text-sm font-medium text-zinc-900 dark:text-zinc-50">
                {user?.name}
              </p>
              <p className="truncate text-xs text-zinc-500 dark:text-zinc-400">
                {user?.email}
              </p>
            </div>

            {/* Profile link */}
            <button
              type="button"
              onClick={() => {
                setMenuOpen(false);
                router.push("/settings");
              }}
              className="flex w-full items-center gap-2 px-4 py-2 text-sm text-zinc-700 transition-colors hover:bg-zinc-50 dark:text-zinc-300 dark:hover:bg-zinc-800"
            >
              <User className="h-4 w-4 text-zinc-400" />
              Profile &amp; Settings
            </button>

            {/* Logout */}
            <button
              type="button"
              onClick={handleLogout}
              className="flex w-full items-center gap-2 px-4 py-2 text-sm text-red-600 transition-colors hover:bg-red-50 dark:text-red-400 dark:hover:bg-red-950/40"
            >
              <LogOut className="h-4 w-4" />
              Log out
            </button>
          </div>
        )}
      </div>
    </header>
  );
}
