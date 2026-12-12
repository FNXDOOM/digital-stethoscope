"use client";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { NavigationSidebar } from "./navigation-sidebar";
import { WorkspaceHeader } from "./workspace-header";
import { PanelLeftClose, PanelLeftOpen } from "lucide-react";
import { useLiveStream } from "@/lib/use-live-stream";

export function ApplicationShell({ children }: { children: React.ReactNode }) {
  const [collapsed, setCollapsed] = useState(false);
  useLiveStream();

  return (
    <div className="flex h-dvh w-full overflow-hidden bg-background">
      <NavigationSidebar collapsed={collapsed} />

      <div className="flex flex-1 flex-col min-w-0">
        <WorkspaceHeader navigationToggle={
          <Button
            variant="outline"
            size="icon"
            onClick={() => setCollapsed((c) => !c)}
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            aria-controls="workspace-navigation"
            aria-expanded={!collapsed}
            className="hidden shrink-0 sm:inline-flex"
          >
            {collapsed ? <PanelLeftOpen /> : <PanelLeftClose />}
          </Button>
        } />
        <div className="relative flex-1 overflow-auto">
          <main className="h-full px-3 pb-8 pt-6 sm:px-6 lg:px-9 lg:pt-8">
            {children}
          </main>
        </div>
      </div>
    </div>
  );
}
