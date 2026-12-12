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
    <div className="flex h-screen w-full overflow-hidden bg-background">
      <NavigationSidebar collapsed={collapsed} />

      <div className="flex flex-1 flex-col min-w-0">
        <WorkspaceHeader />
        <div className="relative flex-1 overflow-auto">
          {/* Collapse toggle */}
          <Button
            variant="ghost"
            size="icon"
            className="absolute left-2 top-2 z-10 h-7 w-7 text-muted-foreground opacity-50 hover:opacity-100"
            onClick={() => setCollapsed((c) => !c)}
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          >
            {collapsed ? <PanelLeftOpen className="h-4 w-4" /> : <PanelLeftClose className="h-4 w-4" />}
          </Button>
          <main className="h-full px-6 pt-10 pb-6">
            {children}
          </main>
        </div>
      </div>
    </div>
  );
}
