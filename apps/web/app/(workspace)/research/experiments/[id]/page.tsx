"use client";
import { NotAvailable } from "@/components/feedback/not-available";
export default function ExperimentDetailPage() {
  return <NotAvailable
    title="Experiment detail not available"
    description="Experiment run tracking has not been implemented."
    reason="Run experiments via: python scripts/run_full_pipeline.py" />;
}
