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
        <h2 className="text-xl font-semibold text-white">Create account</h2>
        <p className="text-sm text-[#94A3B8] mt-1">Register as a platform operator or researcher</p>
      </div>
      {error && (
        <div className="rounded border border-[#EF4444]/40 bg-[#EF4444]/10 px-3 py-2 text-xs text-[#EF4444] flex items-center gap-2">
          <AlertCircle className="h-3.5 w-3.5 shrink-0" />
          <span>{error}</span>
        </div>
      )}
      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="grid grid-cols-2 gap-3">
          <div className="space-y-2">
            <label className="text-xs font-medium text-[#94A3B8]">First name</label>
            <Input
              placeholder="Ada" value={firstName} onChange={(e) => setFirstName(e.target.value)}
              className="bg-[#101827] border-[#243247] text-white placeholder:text-[#64748B]"
            />
          </div>
          <div className="space-y-2">
            <label className="text-xs font-medium text-[#94A3B8]">Last name</label>
            <Input
              placeholder="Lovelace" value={lastName} onChange={(e) => setLastName(e.target.value)}
              className="bg-[#101827] border-[#243247] text-white placeholder:text-[#64748B]"
            />
          </div>
        </div>
        <div className="space-y-2">
          <label className="text-xs font-medium text-[#94A3B8]">Email</label>
          <Input
            type="email" placeholder="operator@watergrid.org" required
            value={email} onChange={(e) => setEmail(e.target.value)}
            className="bg-[#101827] border-[#243247] text-white placeholder:text-[#64748B]"
          />
        </div>
        <div className="space-y-2">
          <label className="text-xs font-medium text-[#94A3B8]">Password</label>
          <Input
            type="password" placeholder="Minimum 6 characters" required minLength={6}
            value={password} onChange={(e) => setPassword(e.target.value)}
            className="bg-[#101827] border-[#243247] text-white placeholder:text-[#64748B]"
          />
        </div>
        <Button type="submit" className="w-full" disabled={loading}>
          {loading ? <><Loader2 className="h-4 w-4 animate-spin mr-1" /> Creating account…</> : "Create account"}
        </Button>
      </form>
      <p className="text-xs text-center text-[#64748B]">
        Already have an account?{" "}
        <Link href="/sign-in" className="text-[#22D3EE] hover:underline">Sign in</Link>
      </p>
    </div>
  );
}
