"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Loader2, AlertCircle } from "lucide-react";
import { api } from "@/lib/api";
import { useQueryClient } from "@tanstack/react-query";
import { qk } from "@/lib/query-keys";

export default function SignInPage() {
  const router = useRouter();
  const qc = useQueryClient();
  const [loading, setLoading] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res = await api.login(email, password);
      api.setToken(res.access_token);
      qc.invalidateQueries({ queryKey: qk.me() });
      router.push("/overview");
    } catch (err) {
      setError(err instanceof Error ? err.message.replace(/^API \d+:\s*/, "") : "Sign in failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="w-full max-w-sm space-y-6">
      <div>
        <p className="instrument-eyebrow mb-2 text-primary">Operator access</p>
        <h1>Sign in</h1>
        <p className="mt-2 text-sm text-muted-foreground">Sign in to manage readings, devices and incidents.</p>
      </div>
      {error && (
        <div role="alert" className="flex items-center gap-2 rounded border border-destructive/40 bg-destructive/10 px-3 py-2 text-xs text-destructive">
          <AlertCircle className="h-3.5 w-3.5 shrink-0" />
          <span>{error}</span>
        </div>
      )}
      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="space-y-2">
          <label htmlFor="email" className="text-sm font-medium">Email</label>
          <Input
            id="email" type="email" placeholder="operator@watergrid.org" required
            value={email} onChange={(e) => setEmail(e.target.value)}
            autoComplete="email" className="bg-card"
          />
        </div>
        <div className="space-y-2">
          <label htmlFor="password" className="text-sm font-medium">Password</label>
          <Input
            id="password" type="password" placeholder="••••••••" required
            value={password} onChange={(e) => setPassword(e.target.value)}
            autoComplete="current-password" className="bg-card"
          />
        </div>
        <Button type="submit" className="w-full" disabled={loading}>
          {loading ? <><Loader2 className="h-4 w-4 animate-spin mr-1" /> Signing in…</> : "Sign in"}
        </Button>
      </form>
      <div className="flex flex-wrap items-center justify-between gap-3 text-sm text-primary">
        <Link href="/forgot-password" className="hover:underline">Forgot password?</Link>
        <Link href="/sign-up" className="hover:underline">Create account</Link>
      </div>
    </div>
  );
}
