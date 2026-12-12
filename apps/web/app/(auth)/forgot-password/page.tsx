"use client";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

export default function ForgotPasswordPage() {
  return (
    <div className="w-full max-w-sm space-y-6">
      <div>
        <p className="instrument-eyebrow mb-2 text-primary">Operator access</p>
        <h1>Reset password</h1>
        <p className="mt-2 text-sm text-muted-foreground">We&apos;ll send a reset link to your email.</p>
      </div>
      <form className="space-y-4">
        <div className="space-y-2">
          <label htmlFor="email" className="text-sm font-medium">Email</label>
          <Input id="email" type="email" autoComplete="email" placeholder="you@lab.local" className="bg-card" />
        </div>
        <Button type="submit" className="w-full">Send reset link</Button>
      </form>
      <p className="text-center text-sm">
        <Link href="/sign-in" className="text-primary hover:underline">Back to sign in</Link>
      </p>
    </div>
  );
}
