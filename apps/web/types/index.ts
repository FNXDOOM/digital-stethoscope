// ─── Data Source Mode ────────────────────────────────────────────────────────
export type DataSourceMode = "demo" | "replay" | "live";

// ─── Dataset / Recording ──────────────────────────────────────────────────────
export interface DatasetSummary {
  dataset_id: string;
  display_name: string;
  source_doi: string | null;
  license: string | null;
  record_count: number;
  canonical_label_distribution: Record<string, number>;
  sensor_modalities: Record<string, number>;
  sampling_rates_hz: number[];
  audit_status: "pending" | "audited" | "partial";
}

export interface DatasetDetail extends DatasetSummary {
  dataset_version: string | null;
  provenance: string | null;
  missing_metadata_fields: Array<{ field: string; missing_count: number; missing_pct: number }>;
  quarantined_count: number;
  exact_duplicates: number;
  near_duplicates: number;
  duration_distribution: Array<{ duration_bin: string; count: number }>;
  pipe_material_distribution: Array<{ pipe_material: string; count: number }>;
}

export interface RecordingMetadata {
  recording_id: string;
  dataset_id: string;
  source_file: string;
  file_sha256: string | null;
  file_format: string;
  file_size: number | null;
  original_label: string | null;
  canonical_label: "leak" | "normal" | "environmental_noise" | "unknown";
  sensor_modality: string;
  sampling_rate_hz: number | null;
  sample_count: number | null;
  channel_count: number | null;
  duration_seconds: number | null;
  pipe_material: string | null;
  group_id: string | null;
  validation_status: "valid" | "quarantined" | "pending" | "parse_error";
  metadata_quality: "complete" | "partial" | "minimal";
  provenance: string | null;
}

// ─── Quality ──────────────────────────────────────────────────────────────────
export interface QualityIssue {
  recording_id: string;
  issue_type: string;
  severity: "warning" | "critical";
  description: string;
  value: string | null;
}

export interface QualityReport {
  recording_id: string;
  quality_score: number;
  quarantine: boolean;
  quarantine_reason: string | null;
  issues: QualityIssue[];
}

// ─── Splits ───────────────────────────────────────────────────────────────────
export interface SplitIntegrityReport {
  split_strategy: "group_aware" | "stratified_recording_level";
  random_seed: number;
  total_valid_records: number;
  train_count: number;
  validation_count: number;
  test_count: number;
  train_label_distribution: Record<string, number>;
  validation_label_distribution: Record<string, number>;
  test_label_distribution: Record<string, number>;
  group_leakage_detected: boolean;
  limitations: string[];
  leakage_prevention_note: string;
}

// ─── Devices ──────────────────────────────────────────────────────────────────
export type DeviceStatus = "online" | "offline" | "degraded" | "unknown";

export interface Device {
  id: string;
  name: string;
  status: DeviceStatus;
  sensor_modality: string;
  location: string | null;
  pipeline_segment: string | null;
  last_seen: string | null;
  signal_quality: number | null;
  firmware_version: string | null;
  battery_pct: number | null;
}

// ─── Incidents ────────────────────────────────────────────────────────────────
export type IncidentSeverity = "critical" | "high" | "medium" | "low";
export type IncidentStatus = "open" | "acknowledged" | "investigating" | "resolved" | "dismissed";

export interface Incident {
  id: string;
  title: string;
  severity: IncidentSeverity;
  status: IncidentStatus;
  device_id: string | null;
  pipeline_segment: string | null;
  detected_at: string;
  acknowledged_at: string | null;
  resolved_at: string | null;
  model_version: string | null;
  anomaly_score: number | null;
  confirmed_leak: boolean;
  operator_notes: string | null;
}

// ─── Model / Experiment ───────────────────────────────────────────────────────
export interface ModelSummary {
  model_id: string;
  name: string;
  architecture: string;
  version: string;
  status: "deployed" | "staging" | "archived" | "training";
  accuracy: number | null;
  macro_f1: number | null;
  dataset_version: string | null;
  trained_at: string | null;
}

export interface ExperimentRun {
  run_id: string;
  model_id: string;
  status: "running" | "completed" | "failed";
  started_at: string;
  ended_at: string | null;
  config: Record<string, unknown>;
  metrics: Record<string, number>;
  dataset_version: string | null;
  random_seed: number | null;
}

// ─── System Health ────────────────────────────────────────────────────────────
export type ServiceStatus = "healthy" | "degraded" | "down" | "unknown";

export interface ServiceHealth {
  name: string;
  status: ServiceStatus;
  latency_ms: number | null;
  last_checked: string;
  details: string | null;
}

// ─── API Responses ────────────────────────────────────────────────────────────
export interface PagedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface ApiError {
  error: string;
  message: string;
}
