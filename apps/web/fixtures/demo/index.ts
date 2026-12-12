/**
 * DEMO MODE FIXTURES
 * These are deterministic fictional data for demonstration only.
 * They are NEVER presented as measured research results.
 * All demo values are clearly labeled in the UI.
 */

import type { Device, Incident, ModelSummary, ServiceHealth, DatasetSummary, RecordingMetadata } from "@/types";

export const DEMO_DATASETS: DatasetSummary[] = [
  {
    dataset_id: "dongguan",
    display_name: "Dongguan Acoustic Leakage",
    source_doi: "10.5281/zenodo.18631450",
    license: "CC BY 4.0",
    record_count: 0,
    canonical_label_distribution: {},
    sensor_modalities: {},
    sampling_rates_hz: [],
    audit_status: "pending",
  },
  {
    dataset_id: "hong_kong",
    display_name: "HK Water Distribution",
    source_doi: "10.17632/hkn8mxcjyz.1",
    license: "CC BY 4.0",
    record_count: 0,
    canonical_label_distribution: {},
    sensor_modalities: {},
    sampling_rates_hz: [],
    audit_status: "pending",
  },
  {
    dataset_id: "experimental_testbed",
    display_name: "Experimental Testbed Network",
    source_doi: "10.17632/xw44wv2g88.2",
    license: "CC BY 4.0",
    record_count: 0,
    canonical_label_distribution: {},
    sensor_modalities: {},
    sampling_rates_hz: [],
    audit_status: "pending",
  },
  {
    dataset_id: "ds_piezobench",
    display_name: "DS-PiezoBench",
    source_doi: null,
    license: "Proprietary",
    record_count: 0,
    canonical_label_distribution: {},
    sensor_modalities: {},
    sampling_rates_hz: [],
    audit_status: "pending",
  },
];

export const DEMO_DEVICES: Device[] = [
  { id: "dev-001", name: "Sensor Node A1", status: "online", sensor_modality: "hydrophone", location: "Zone 1 — Junction A", pipeline_segment: "PS-101", last_seen: new Date().toISOString(), signal_quality: 0.92, firmware_version: "1.4.2", battery_pct: 87 },
  { id: "dev-002", name: "Sensor Node B2", status: "degraded", sensor_modality: "noise_logger", location: "Zone 2 — Lateral B", pipeline_segment: "PS-204", last_seen: new Date(Date.now() - 120000).toISOString(), signal_quality: 0.61, firmware_version: "1.4.1", battery_pct: 42 },
  { id: "dev-003", name: "Sensor Node C3", status: "offline", sensor_modality: "accelerometer", location: "Zone 3 — Main Trunk", pipeline_segment: "PS-301", last_seen: new Date(Date.now() - 3600000).toISOString(), signal_quality: null, firmware_version: "1.3.9", battery_pct: 5 },
  { id: "dev-004", name: "Sensor Node D4", status: "online", sensor_modality: "hydrophone", location: "Zone 1 — Junction D", pipeline_segment: "PS-105", last_seen: new Date().toISOString(), signal_quality: 0.98, firmware_version: "1.4.2", battery_pct: 94 },
];

export const DEMO_INCIDENTS: Incident[] = [
  { id: "INC-0042", title: "Suspected leak — Zone 2 Lateral B", severity: "high", status: "investigating", device_id: "dev-002", pipeline_segment: "PS-204", detected_at: new Date(Date.now() - 7200000).toISOString(), acknowledged_at: new Date(Date.now() - 6900000).toISOString(), resolved_at: null, model_version: "v1.2.0", anomaly_score: 0.87, confirmed_leak: false, operator_notes: "Dispatched technician for physical inspection." },
  { id: "INC-0041", title: "Signal quality degraded — B2", severity: "medium", status: "acknowledged", device_id: "dev-002", pipeline_segment: null, detected_at: new Date(Date.now() - 86400000).toISOString(), acknowledged_at: new Date(Date.now() - 85000000).toISOString(), resolved_at: null, model_version: null, anomaly_score: null, confirmed_leak: false, operator_notes: null },
  { id: "INC-0040", title: "Device offline — C3", severity: "low", status: "open", device_id: "dev-003", pipeline_segment: "PS-301", detected_at: new Date(Date.now() - 3600000).toISOString(), acknowledged_at: null, resolved_at: null, model_version: null, anomaly_score: null, confirmed_leak: false, operator_notes: null },
];

export const DEMO_MODELS: ModelSummary[] = [
  { model_id: "mdl-001", name: "LeakNet v1", architecture: "CNN-1D", version: "1.2.0", status: "deployed", accuracy: null, macro_f1: null, dataset_version: "pending audit", trained_at: null },
];

export const DEMO_SERVICES: ServiceHealth[] = [
  { name: "API Server",        status: "healthy",  latency_ms: 12,   last_checked: new Date().toISOString(), details: null },
  { name: "Database",          status: "healthy",  latency_ms: 4,    last_checked: new Date().toISOString(), details: null },
  { name: "MQTT Broker",       status: "unknown",  latency_ms: null, last_checked: new Date().toISOString(), details: "Not configured in demo mode" },
  { name: "Object Storage",    status: "unknown",  latency_ms: null, last_checked: new Date().toISOString(), details: "Not configured in demo mode" },
  { name: "Inference Service", status: "unknown",  latency_ms: null, last_checked: new Date().toISOString(), details: "No model deployed" },
];
