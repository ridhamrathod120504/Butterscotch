import { create } from "zustand";
import { persist } from "zustand/middleware";

export interface Workspace {
  id: string;
  name: string;
  role: "owner" | "admin" | "member" | "viewer";
}

interface WorkspaceState {
  currentWorkspace: Workspace | null;
  workspaces: Workspace[];
  setWorkspaces: (workspaces: Workspace[]) => void;
  setCurrentWorkspace: (workspace: Workspace) => void;
  clearWorkspaces: () => void;
}

export const useWorkspaceStore = create<WorkspaceState>()(
  persist(
    (set) => ({
      currentWorkspace: null,
      workspaces: [],

      setWorkspaces: (workspaces) => {
        set((state) => ({
          workspaces,
          // Auto-select first workspace if none is currently selected or current is stale
          currentWorkspace:
            state.currentWorkspace &&
            workspaces.some((w) => w.id === state.currentWorkspace!.id)
              ? state.currentWorkspace
              : (workspaces[0] ?? null),
        }));
      },

      setCurrentWorkspace: (workspace) => set({ currentWorkspace: workspace }),

      clearWorkspaces: () => set({ currentWorkspace: null, workspaces: [] }),
    }),
    {
      name: "workspace-storage",
      partialize: (state) => ({
        currentWorkspace: state.currentWorkspace,
        workspaces: state.workspaces,
      }),
    }
  )
);
