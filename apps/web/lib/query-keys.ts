/**
 * Centralized TanStack Query key factory.
 * Ensures consistent cache keys across the entire application.
 */

export const qk = {
  // System
  health:          () => ["system", "health"] as const,
  metrics:         () => ["system", "metrics"] as const,
  systemInfo:      () => ["system", "info"] as const,
  researchArtifacts: () => ["system", "research", "artifacts"] as const,
  benchmarks:      () => ["system", "benchmarks"] as const,
  search:          (q: string) => ["system", "search", q] as const,

  // Auth
  me:              () => ["auth", "me"] as const,

  // Readings & Severity
  readings:        (params?: Record<string, unknown>) =>
    ["readings", params ?? {}] as const,
  reading:         (id: string) => ["readings", id] as const,

  // Models
  models:          () => ["models"] as const,
  modelComparison: () => ["models", "comparison"] as const,
  modelCV:         () => ["models", "cv"] as const,
  modelAblation:   () => ["models", "ablation"] as const,
  modelCrossDomain:() => ["models", "cross-domain"] as const,
  modelFeatureImportance: () => ["models", "feature-importance"] as const,
  modelShap:       () => ["models", "shap"] as const,
  modelHyperparams:() => ["models", "hyperparameters"] as const,
  modelConfusion:  () => ["models", "confusion-matrices"] as const,
  modelInfo:       (algo: string) => ["models", algo] as const,

  // Datasets
  datasetStats:    () => ["datasets", "stats"] as const,
  datasetInventory:() => ["datasets", "inventory"] as const,
  datasetSplits:   () => ["datasets", "splits"] as const,
  datasetQuality:  () => ["datasets", "quality"] as const,
  datasetRecordings: (key: string, params?: Record<string, unknown>) =>
    ["datasets", key, "recordings", params ?? {}] as const,

  // Recordings
  recordings:      (params?: Record<string, unknown>) =>
    ["recordings", params ?? {}] as const,
  recording:       (id: string) => ["recordings", id] as const,
  recordingFeatures: (id: string) => ["recordings", id, "features"] as const,
  recordingQuality:  (id: string) => ["recordings", id, "quality"] as const,

  // DSP (in-memory, session-scoped)
  dspWaveform:     (rid: string) => ["dsp", rid, "waveform"] as const,
  dspSpectrum:     (rid: string) => ["dsp", rid, "spectrum"] as const,
  dspPsd:          (rid: string) => ["dsp", rid, "psd"] as const,
  dspSpectrogram:  (rid: string) => ["dsp", rid, "spectrogram"] as const,
  dspAcf:          (rid: string) => ["dsp", rid, "autocorrelation"] as const,
  dspFeatures:     (rid: string) => ["dsp", rid, "features"] as const,

  // Incidents
  incidents:       (params?: Record<string, unknown>) =>
    ["incidents", params ?? {}] as const,
  incident:        (id: string) => ["incidents", id] as const,

  // Alerts
  alerts:          (params?: Record<string, unknown>) =>
    ["alerts", params ?? {}] as const,

  // Devices
  devices:         (params?: Record<string, unknown>) =>
    ["devices", params ?? {}] as const,
  device:          (id: string) => ["devices", id] as const,

  // Pipelines
  pipelines:       () => ["pipelines"] as const,
  pipeline:        (id: string) => ["pipelines", id] as const,

  // MQTT / IoT
  mqttHealth:      () => ["mqtt", "health"] as const,
  mqttTopics:      () => ["mqtt", "topics"] as const,
  mqttReplayStatus: () => ["mqtt", "replay", "status"] as const,

  // Acoustic memory
  acousticMemoryStatus: () => ["acoustic-memory", "status"] as const,
  acousticMemorySearch: (vec: number[], k: number, ds?: string, sensor?: string) =>
    ["acoustic-memory", "search", { vec: vec.slice(0, 5), k, ds, sensor }] as const,
}
