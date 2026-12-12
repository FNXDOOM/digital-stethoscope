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
    Operations: true, "AI Intelligence": true,
  });

  const activeGroup = navGroups.find((group) =>
    group.items.some(({ href }) => pathname === href || pathname.startsWith(href + "/"))
  )?.label;
  const toggle = (label: string) => setOpenGroups((p) => ({
    ...p,
    [label]: !(p[label] ?? label === activeGroup),
  }));

  const openIncidents = metrics?.incidents?.open ?? 0;

  const handleSignOut = () => {
    api.setToken(null);
    qc.invalidateQueries({ queryKey: ["auth", "me"] });
    router.push("/sign-in");
  };

  return (
    <TooltipProvider delayDuration={0}>
      <aside id="workspace-navigation" aria-label="Workspace navigation" className={cn(
        "flex w-12 shrink-0 flex-col border-r bg-card",
        collapsed ? "sm:w-16" : "sm:w-60"
      )}>
        {/* Logo */}
        <Link href="/overview" aria-label="Digital Stethoscope overview" className="flex h-16 shrink-0 items-center gap-2.5 border-b px-2 sm:px-3.5">
          <div className="signal-mark flex h-8 w-8 shrink-0 items-center justify-center rounded-lg sm:h-9 sm:w-9">
            <Waves className="h-[18px] w-[18px]" />
          </div>
          {!collapsed && (
            <span className="hidden leading-tight sm:block">
              <span className="brand-type block text-sm tracking-tight">Digital Stethoscope</span>
              <span className="instrument-eyebrow text-muted-foreground">Field workspace</span>
            </span>
          )}
        </Link>

        <ScrollArea className="flex-1 py-3">
          {navGroups.map((group) => {
            const expanded = openGroups[group.label] ?? group.label === activeGroup;
            return (
            <div key={group.label} className="mb-3">
              {!collapsed && (
                <button
                  onClick={() => toggle(group.label)}
                  aria-expanded={expanded}
                  className="instrument-eyebrow hidden min-h-7 w-full items-center justify-between px-4 text-muted-foreground transition-colors hover:text-foreground sm:flex"
                >
                  {group.label}
                  <ChevronDown className={cn("h-3 w-3 transition-transform", expanded && "rotate-180")} />
                </button>
              )}

                <ul className={cn("space-y-0.5 px-1 sm:px-2",
                   !collapsed && !expanded && "sm:hidden")}>
                  {group.items.map(({ href, label, icon: Icon }) => {
                    const active = pathname === href || pathname.startsWith(href + "/");
                    const badgeCount = href === "/incidents" && openIncidents > 0 ? openIncidents : 0;
                    const content = (
                      <Link
                        href={href}
                        aria-label={label}
                        aria-current={active ? "page" : undefined}
                        className={cn(
                          "flex min-h-9 items-center justify-center gap-2 rounded-md px-2 text-[13px] font-medium transition-colors",
                          !collapsed && "sm:justify-between sm:px-3",
                          active
                            ? "bg-accent font-semibold text-primary"
                            : "text-muted-foreground hover:bg-secondary hover:text-foreground"
                        )}
                      >
                        <span className="flex items-center gap-2.5 min-w-0">
                          <Icon className="h-4 w-4 shrink-0" />
                          {!collapsed && <span className="hidden truncate sm:inline">{label}</span>}
                        </span>
                        {!collapsed && badgeCount > 0 && (
                          <span className="ml-auto hidden rounded-full bg-destructive/10 px-1.5 py-0.5 font-mono text-[10px] text-destructive sm:inline">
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
            </div>
            );
          })}
        </ScrollArea>

        {/* User */}
        <div className="hidden items-center gap-2 border-t p-3 sm:flex">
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
                  aria-label="Sign out"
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
                  aria-label="Sign in"
                  className="flex min-h-7 items-center rounded p-1 text-primary hover:bg-accent"
                >
                  <LogIn className="h-3.5 w-3.5" />
                </Link>
              </div>
            )
          )}
        </div>
        {user ? (
          <button onClick={handleSignOut} aria-label="Sign out" className="grid h-12 shrink-0 place-items-center border-t text-primary sm:hidden">
            <LogOut className="h-4 w-4" />
          </button>
        ) : (
          <Link href="/sign-in" aria-label="Sign in" className="grid h-12 shrink-0 place-items-center border-t text-primary sm:hidden">
            <LogIn className="h-4 w-4" />
          </Link>
        )}
      </aside>
    </TooltipProvider>
  );
}
