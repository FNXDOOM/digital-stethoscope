"use client";
import { useEffect, useState } from "react";
import { ChevronRight, Search, Bell, Sun, Moon, Check, AlertTriangle } from "lucide-react";
import { usePathname, useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { DropdownMenu, DropdownMenuContent, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { DataSourceIndicator } from "./data-source-indicator";
import { useTheme } from "next-themes";
import { useAlerts, useAcknowledgeAlert } from "@/lib/hooks";
import { api } from "@/lib/api";
import Link from "next/link";
import { toast } from "sonner";

function Breadcrumbs() {
  const pathname = usePathname();
  const parts = pathname.split("/").filter(Boolean);
  return (
    <nav aria-label="Breadcrumb" className="flex min-w-0 items-center gap-1 overflow-hidden text-xs text-muted-foreground">
      <span className="hidden font-medium text-foreground lg:inline">Workspace</span>
      {parts.map((part, i) => (
        <span key={part + i} className={i === parts.length - 1 ? "flex min-w-0 items-center gap-1" : "hidden items-center gap-1 lg:flex"}>
          <ChevronRight className="hidden h-3 w-3 shrink-0 lg:block" />
          <span className={i === parts.length - 1 ? "truncate font-semibold capitalize text-foreground" : "capitalize"}>
            {part.replace(/-/g, " ")}
          </span>
        </span>
      ))}
    </nav>
  );
}

export function WorkspaceHeader({ navigationToggle }: { navigationToggle: React.ReactNode }) {
  const { theme, setTheme } = useTheme();
  const router = useRouter();
  const [searchOpen, setSearchOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<Array<{ kind: string; id: string; title: string; subtitle: string; href: string }>>([]);
  const [searching, setSearching] = useState(false);

  const { data: alertsData } = useAlerts({ is_acknowledged: false, limit: 10 });
  const ackAlert = useAcknowledgeAlert();
  const unackAlerts = (alertsData?.items ?? []) as Array<Record<string, unknown>>;

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setSearchOpen((v) => !v);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  useEffect(() => {
    if (!query.trim()) {
      setResults([]);
      return;
    }
    const timer = setTimeout(async () => {
      setSearching(true);
      try {
        const res = await api.globalSearch(query.trim());
        setResults(res.results);
      } catch {
        setResults([]);
      } finally {
        setSearching(false);
      }
    }, 220);
    return () => clearTimeout(timer);
  }, [query]);

  const handleAck = async (id: string) => {
    try {
      await ackAlert.mutateAsync(id);
      toast.success("Alert acknowledged");
    } catch {
      toast.error("Sign in required to acknowledge alerts", {
        action: { label: "Sign in", onClick: () => router.push("/sign-in") },
      });
    }
  };

  return (
    <header className="flex h-16 shrink-0 items-center justify-between gap-2 border-b bg-card px-3 sm:gap-4 sm:px-6 lg:px-9">
      <div className="flex min-w-0 items-center gap-3">
        {navigationToggle}
        <Breadcrumbs />
      </div>
      <div className="flex shrink-0 items-center gap-1 sm:gap-2">
        <div className="hidden md:block"><DataSourceIndicator /></div>
        <Button
          variant="ghost"
          size="sm"
          className="h-9 gap-1.5 px-2 text-xs text-muted-foreground"
          aria-label="Search (Ctrl+K)"
          onClick={() => setSearchOpen(true)}
        >
          <Search className="h-3.5 w-3.5" />
          <span className="hidden sm:inline">Search</span>
          <kbd className="hidden md:inline rounded border border-border bg-secondary px-1 text-[10px] font-mono">
            Ctrl+K
          </kbd>
        </Button>

        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button variant="ghost" size="icon" className="relative h-8 w-8 text-muted-foreground" aria-label="Notifications">
              <Bell className="h-4 w-4" />
              {unackAlerts.length > 0 && (
                <span className="absolute right-1 top-1 flex h-3.5 min-w-[14px] items-center justify-center rounded-full bg-[#EF4444] px-1 text-[9px] font-bold text-white">
                  {unackAlerts.length}
                </span>
              )}
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end" className="w-80 max-w-[calc(100vw-1rem)] p-3">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-semibold">Active Alerts ({unackAlerts.length})</span>
              <Link href="/incidents" className="text-[11px] text-primary hover:underline">
                View incidents
              </Link>
            </div>
            {unackAlerts.length === 0 ? (
              <p className="text-xs text-muted-foreground py-4 text-center">No unacknowledged alerts.</p>
            ) : (
              <div className="space-y-2 max-h-64 overflow-y-auto">
                {unackAlerts.map((a) => (
                  <div key={String(a.id)} className="rounded border border-border bg-secondary/50 p-2 text-xs space-y-1">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-medium truncate flex items-center gap-1">
                        <AlertTriangle className="h-3 w-3 text-[#EF4444] shrink-0" />
                        {String(a.title ?? "Alert")}
                      </span>
                      <Badge variant={a.severity === "critical" ? "critical" : "warning"} className="text-[9px]">
                        {String(a.severity)}
                      </Badge>
                    </div>
                    {typeof a.message === "string" && (
                      <p className="text-[11px] text-muted-foreground line-clamp-2">{a.message}</p>
                    )}
                    <div className="flex justify-end">
                      <Button
                        variant="ghost"
                        size="sm"
                        className="h-6 px-2 text-[10px]"
                        onClick={() => handleAck(String(a.id))}
                      >
                        <Check className="h-3 w-3 mr-1" /> Acknowledge
                      </Button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </DropdownMenuContent>
        </DropdownMenu>

        <Button
          variant="ghost" size="icon"
          className="h-8 w-8 text-muted-foreground"
          aria-label="Toggle theme"
          onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
        >
          <Sun className="hidden h-4 w-4 dark:block" />
          <Moon className="h-4 w-4 dark:hidden" />
        </Button>
      </div>

      <Dialog open={searchOpen} onOpenChange={setSearchOpen}>
        <DialogContent className="sm:max-w-lg">
          <DialogHeader>
            <DialogTitle className="text-sm">Search Infrastructure & Readings</DialogTitle>
          </DialogHeader>
          <Input
            autoFocus
            placeholder="Search devices, pipelines, incidents, or recording IDs…"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            className="text-xs"
          />
          <div className="max-h-72 overflow-y-auto space-y-1">
            {searching && <p className="text-xs text-muted-foreground py-3 text-center">Searching…</p>}
            {!searching && query && results.length === 0 && (
              <p className="text-xs text-muted-foreground py-3 text-center">No matching items found.</p>
            )}
            {results.map((r) => (
              <button
                key={`${r.kind}-${r.id}`}
                onClick={() => {
                  setSearchOpen(false);
                  setQuery("");
                  router.push(r.href);
                }}
                className="w-full flex items-center justify-between rounded-md px-3 py-2 text-left text-xs hover:bg-secondary transition-colors"
              >
                <div className="min-w-0">
                  <p className="font-medium truncate">{r.title}</p>
                  <p className="text-[11px] text-muted-foreground truncate">{r.subtitle}</p>
                </div>
                <Badge variant="outline" className="text-[10px] capitalize shrink-0 ml-2">{r.kind}</Badge>
              </button>
            ))}
          </div>
        </DialogContent>
      </Dialog>
    </header>
  );
}
