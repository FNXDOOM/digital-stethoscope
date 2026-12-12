"use client";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

export default function ForgotPasswordPage() {
  return (
    <div className="w-full max-w-sm space-y-6">
      <div>
        <h2 className="text-xl font-semibold text-white">Reset password</h2>
        <p className="text-sm text-[#94A3B8] mt-1">We&apos;ll send a reset link to your email</p>
      </div>
      <form className="space-y-4">
        <div className="space-y-2">
          <label className="text-xs font-medium text-[#94A3B8]">Email</label>
          <Input type="email" placeholder="you@lab.local" className="bg-[#101827] border-[#243247] text-white placeholder:text-[#64748B]" />
        </div>
        <Button type="submit" className="w-full">Send reset link</Button>
      </form>
      <p className="text-xs text-center text-[#64748B]">
        <Link href="/sign-in" className="text-[#22D3EE] hover:underline">Back to sign in</Link>
      </p>
    </div>
  );
}
