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

export default function SignUpPage() {
  const router = useRouter();
  const qc = useQueryClient();
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const displayName = [firstName.trim(), lastName.trim()].filter(Boolean).join(" ") || undefined;
      const res = await api.register(email, password, displayName);
      api.setToken(res.access_token);
      qc.invalidateQueries({ queryKey: qk.me() });
      router.push("/overview");
    } catch (err) {
      setError(err instanceof Error ? err.message.replace(/^API \d+:\s*/, "") : "Registration failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="w-full max-w-sm space-y-6">
      <div>
        <p className="instrument-eyebrow mb-2 text-primary">Operator access</p>
        <h1>Create account</h1>
        <p className="mt-2 text-sm text-muted-foreground">Register as a platform operator or researcher.</p>
      </div>
      {error && (
        <div role="alert" className="flex items-center gap-2 rounded border border-destructive/40 bg-destructive/10 px-3 py-2 text-xs text-destructive">
          <AlertCircle className="h-3.5 w-3.5 shrink-0" />
          <span>{error}</span>
        </div>
      )}
      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="grid grid-cols-2 gap-3">
          <div className="space-y-2">
            <label htmlFor="first-name" className="text-sm font-medium">First name</label>
            <Input
              placeholder="Ada" value={firstName} onChange={(e) => setFirstName(e.target.value)}
                id="first-name" autoComplete="given-name" className="bg-card"
            />
          </div>
          <div className="space-y-2">
            <label htmlFor="last-name" className="text-sm font-medium">Last name</label>
            <Input
              placeholder="Lovelace" value={lastName} onChange={(e) => setLastName(e.target.value)}
                id="last-name" autoComplete="family-name" className="bg-card"
            />
          </div>
        </div>
        <div className="space-y-2">
          <label htmlFor="email" className="text-sm font-medium">Email</label>
          <Input
            type="email" placeholder="operator@watergrid.org" required
            value={email} onChange={(e) => setEmail(e.target.value)}
            id="email" autoComplete="email" className="bg-card"
          />
        </div>
        <div className="space-y-2">
          <label htmlFor="password" className="text-sm font-medium">Password</label>
          <Input
            type="password" placeholder="Minimum 6 characters" required minLength={6}
            value={password} onChange={(e) => setPassword(e.target.value)}
            id="password" autoComplete="new-password" className="bg-card"
          />
        </div>
        <Button type="submit" className="w-full" disabled={loading}>
          {loading ? <><Loader2 className="h-4 w-4 animate-spin mr-1" /> Creating account…</> : "Create account"}
        </Button>
      </form>
      <p className="text-center text-sm text-muted-foreground">
        Already have an account?{" "}
        <Link href="/sign-in" className="text-primary hover:underline">Sign in</Link>
      </p>
    </div>
  );
}
