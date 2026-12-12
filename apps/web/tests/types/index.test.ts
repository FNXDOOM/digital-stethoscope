import { describe, it, expectTypeOf } from "vitest";
import type {
  DataSourceMode, DatasetSummary, RecordingMetadata,
  Device, Incident, ModelSummary, ServiceHealth,
  SplitIntegrityReport,
} from "@/types";

describe("TypeScript contract tests", () => {
  it("DataSourceMode is string union", () => {
    const m: DataSourceMode = "demo";
    expectTypeOf(m).toMatchTypeOf<"demo" | "replay" | "live">();
  });

  it("DatasetSummary has required fields", () => {
    expectTypeOf<DatasetSummary>().toHaveProperty("dataset_id");
    expectTypeOf<DatasetSummary>().toHaveProperty("record_count");
    expectTypeOf<DatasetSummary>().toHaveProperty("audit_status");
  });

  it("RecordingMetadata canonical_label is typed union", () => {
    type Label = RecordingMetadata["canonical_label"];
    const l: Label = "leak";
    expectTypeOf(l).toMatchTypeOf<"leak" | "normal" | "environmental_noise" | "unknown">();
  });

  it("Device status is typed union", () => {
    type Status = Device["status"];
    const s: Status = "online";
    expectTypeOf(s).toMatchTypeOf<"online" | "offline" | "degraded" | "unknown">();
  });

  it("SplitIntegrityReport has leakage field", () => {
    expectTypeOf<SplitIntegrityReport>().toHaveProperty("group_leakage_detected");
    expectTypeOf<SplitIntegrityReport>().toHaveProperty("limitations");
    expectTypeOf<SplitIntegrityReport>().toHaveProperty("leakage_prevention_note");
  });
});
