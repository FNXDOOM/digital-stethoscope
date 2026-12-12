import Link from "next/link";
import { Waves } from "lucide-react";
import { SignalPreview } from "@/components/signal-preview";

export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="grid min-h-dvh gap-8 p-4 sm:p-6 lg:grid-cols-2">
      <aside className="signal-instrument flex flex-col justify-between gap-6 rounded-lg p-5 sm:p-8 lg:p-10">
        <Link href="/overview" className="flex w-fit items-center gap-3 font-semibold">
          <Waves className="h-6 w-6 text-[var(--signal)]" aria-hidden="true" />
          Digital Stethoscope
        </Link>
        <div className="hidden space-y-5 lg:block">
          <p className="instrument-eyebrow text-[var(--signal)]">Acoustic monitoring</p>
          <p className="font-[family-name:var(--display-font)] text-6xl leading-none">Listen to the pipeline.</p>
          <p className="max-w-sm text-sm leading-relaxed text-[var(--instrument-muted)]">
            Analyze acoustic recordings and investigate suspected leaks in water distribution networks.
          </p>
          <SignalPreview />
        </div>
        <p className="instrument-eyebrow text-[var(--instrument-muted)]">Digital Stethoscope 2.0</p>
      </aside>
      <main className="signal-enter flex items-center justify-center px-2 pb-8 sm:px-6 lg:pb-0">{children}</main>
    </div>
  );
}
