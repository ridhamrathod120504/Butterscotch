"use client";

import React from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useAuthStore } from "@/stores/authStore";
import { useWorkspaceStore } from "@/stores/workspaceStore";

export default function SettingsPage() {
  const { user } = useAuthStore();
  const { currentWorkspace, workspaces } = useWorkspaceStore();

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-zinc-900 dark:text-zinc-50">
          Settings
        </h1>
        <p className="mt-1 text-sm text-zinc-500">
          Account and active workspace details.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Account</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            <div>
              <span className="text-zinc-500">Name: </span>
              <span className="font-medium text-zinc-900 dark:text-zinc-100">
                {user?.name || "—"}
              </span>
            </div>
            <div>
              <span className="text-zinc-500">Email: </span>
              <span className="font-medium text-zinc-900 dark:text-zinc-100">
                {user?.email || "—"}
              </span>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-base">Active Workspace</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            <div>
              <span className="text-zinc-500">Workspace: </span>
              <span className="font-medium text-zinc-900 dark:text-zinc-100">
                {currentWorkspace?.name || "—"}
              </span>
            </div>
            <div>
              <span className="text-zinc-500">Role: </span>
              <span className="font-medium uppercase text-zinc-900 dark:text-zinc-100">
                {currentWorkspace?.role || "owner"}
              </span>
            </div>
            <div>
              <span className="text-zinc-500">Total Workspaces: </span>
              <span className="font-medium text-zinc-900 dark:text-zinc-100">
                {workspaces.length}
              </span>
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
