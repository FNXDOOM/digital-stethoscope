"use client";
import { ErrorState } from "@/components/feedback/error-state";

export default function OverviewError({ reset }: { reset: () => void }) {
  return <ErrorState title="Failed to load dashboard" retry={reset} className="py-32" />;
}
