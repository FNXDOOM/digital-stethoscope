"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { cn } from "@/lib/utils";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from "@/components/ui/tooltip";
import {
  LayoutDashboard, FlaskConical, Network, Cpu, AlertTriangle, BarChart3,
  Brain, Database, Beaker, Activity, Settings, Users, FileText,
  Waves, Zap, GitBranch, Shield, ChevronDown, Gauge, LogIn, LogOut,
} from "lucide-react";
import { useState } from "react";
import { useCurrentUser, useSystemMetrics } from "@/lib/hooks";
import { api } from "@/lib/api";
import { useQueryClient } from "@tanstack/react-query";

const navGroups = [
  {
    label: "Operations",
    items: [
      { href: "/overview",          label: "Command Center",     icon: LayoutDashboard },
      { href: "/readings",          label: "Readings & Severity", icon: Gauge },
      { href: "/acoustic-lab",      label: "Acoustic Lab",       icon: Waves },
      { href: "/pipeline-network",  label: "Pipeline Network",   icon: Network },
      { href: "/devices",           label: "Devices",            icon: Cpu },
      { href: "/incidents",         label: "Incidents",          icon: AlertTriangle },
      { href: "/analytics",         label: "Analytics",          icon: BarChart3 },
    ],
  },
  {
    label: "AI Intelligence",
    items: [
      { href: "/intelligence/leak-detection",  label: "Leak Detection",    icon: Zap },
      { href: "/intelligence/anomalies",       label: "Anomaly Detection", icon: Activity },
      { href: "/intelligence/explainability",  label: "Explainability",    icon: Brain },
      { href: "/intelligence/acoustic-memory", label: "Acoustic Memory",   icon: GitBranch },
    ],
  },
  {
    label: "Research",
    items: [
      { href: "/research/datasets",      label: "Datasets",    icon: Database },
      { href: "/research/models",        label: "Models",      icon: FlaskConical },
      { href: "/research/experiments",   label: "Experiments", icon: Beaker },
      { href: "/research/benchmarks",    label: "Benchmarks",  icon: BarChart3 },
      { href: "/research/reports",       label: "Reports",     icon: FileText },
    ],
  },
  {
    label: "Administration",
    items: [
      { href: "/system/health",      label: "System Health", icon: Activity },
      { href: "/system/audit-logs",  label: "Audit Logs",    icon: Shield },
      { href: "/system/users",       label: "Users",         icon: Users },
      { href: "/system/settings",    label: "Settings",      icon: Settings },
    ],
  },
];

interface NavSidebarProps { collapsed?: boolean; }

export function NavigationSidebar({ collapsed = false }: NavSidebarProps) {
  const pathname = usePathname();
  const router = useRouter();
  const qc = useQueryClient();
  const { data: user } = useCurrentUser();
  const { data: metrics } = useSystemMetrics();

  const [openGroups, setOpenGroups] = useState<Record<string, boolean>>({
    Operations: true, "AI Intelligence": true, Research: false, Administration: false,
  });

  const toggle = (label: string) => setOpenGroups((p) => ({ ...p, [label]: !p[label] }));

  const openIncidents = metrics?.incidents?.open ?? 0;

  const handleSignOut = () => {
    api.setToken(null);
    qc.invalidateQueries({ queryKey: ["auth", "me"] });
    router.push("/sign-in");
  };

  return (
    <TooltipProvider delayDuration={0}>
      <aside className={cn(
        "flex flex-col border-r border-border bg-[#0C1220] transition-all duration-200",
        collapsed ? "w-14" : "w-56"
      )}>
        {/* Logo */}
        <div className={cn("flex h-14 items-center border-b border-border px-4 gap-2.5")}>
          <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-md bg-[#22D3EE]/20 border border-[#22D3EE]/30">
            <Waves className="h-4 w-4 text-[#22D3EE]" />
          </div>
          {!collapsed && (
            <span className="font-semibold text-sm text-foreground whitespace-nowrap">
              Digital Stethoscope
            </span>
          )}
        </div>

        <ScrollArea className="flex-1 py-3">
          {navGroups.map((group) => (
            <div key={group.label} className="mb-1">
              {!collapsed && (
                <button
                  onClick={() => toggle(group.label)}
                  className="flex w-full items-center justify-between px-4 py-1 text-[10px] font-semibold uppercase tracking-wider text-muted-foreground hover:text-foreground transition-colors"
                >
                  {group.label}
                  <ChevronDown className={cn("h-3 w-3 transition-transform", openGroups[group.label] && "rotate-180")} />
                </button>
              )}

              {(collapsed || openGroups[group.label]) && (
                <ul className="space-y-0.5 px-2">
                  {group.items.map(({ href, label, icon: Icon }) => {
                    const active = pathname === href || pathname.startsWith(href + "/");
                    const badgeCount = href === "/incidents" && openIncidents > 0 ? openIncidents : 0;
                    const content = (
                      <Link
                        href={href}
                        className={cn(
                          "flex items-center justify-between gap-2 rounded-md px-2 py-1.5 text-xs font-medium transition-colors",
                          active
                            ? "bg-[#22D3EE]/10 text-[#22D3EE]"
                            : "text-muted-foreground hover:bg-secondary hover:text-foreground"
                        )}
                      >
                        <span className="flex items-center gap-2.5 min-w-0">
                          <Icon className="h-4 w-4 shrink-0" />
                          {!collapsed && <span className="truncate">{label}</span>}
                        </span>
                        {!collapsed && badgeCount > 0 && (
                          <span className="ml-auto rounded-full bg-[#EF4444]/20 px-1.5 py-0.5 text-[10px] font-mono text-[#EF4444]">
                            {badgeCount}
                          </span>
                        )}
                      </Link>
                    );

                    return collapsed ? (
                      <li key={href}>
                        <Tooltip>
                          <TooltipTrigger asChild>{content}</TooltipTrigger>
                          <TooltipContent side="right">{label}</TooltipContent>
                        </Tooltip>
                      </li>
                    ) : (
                      <li key={href}>{content}</li>
                    );
                  })}
                </ul>
              )}
            </div>
          ))}
        </ScrollArea>

        {/* User */}
        <div className={cn("flex items-center gap-2 border-t border-border p-3")}>
          <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-secondary text-xs font-semibold text-foreground uppercase">
            {user?.display_name?.[0] ?? user?.email?.[0] ?? "OP"}
          </div>
          {!collapsed && (
            user ? (
              <div className="min-w-0 flex-1 flex items-center justify-between gap-1">
                <div className="min-w-0">
                  <p className="truncate text-xs font-medium text-foreground">
                    {user.display_name || user.email.split("@")[0]}
                  </p>
                  <p className="truncate text-[10px] text-muted-foreground">{user.email}</p>
                </div>
                <button
                  onClick={handleSignOut}
                  title="Sign out"
                  className="text-muted-foreground hover:text-foreground p-1 rounded"
                >
                  <LogOut className="h-3.5 w-3.5" />
                </button>
              </div>
            ) : (
              <div className="min-w-0 flex-1 flex items-center justify-between gap-1">
                <div className="min-w-0">
                  <p className="truncate text-xs font-medium text-foreground">Operator</p>
                  <p className="truncate text-[10px] text-muted-foreground">Read-only session</p>
                </div>
                <Link
                  href="/sign-in"
                  title="Sign in for operator actions"
                  className="text-[#22D3EE] hover:opacity-80 p-1 rounded flex items-center gap-1 text-[10px] font-medium"
                >
                  <LogIn className="h-3.5 w-3.5" />
                </Link>
              </div>
            )
          )}
        </div>
      </aside>
    </TooltipProvider>
  );
}
