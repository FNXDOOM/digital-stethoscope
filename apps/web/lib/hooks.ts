/**
 * Reusable TanStack Query hooks — typed wrappers over the API client.
 * All hooks distinguish demo / replay / live mode where relevant.
 */
"use client"

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query"
import { api } from "@/lib/api"
import { qk } from "@/lib/query-keys"

// ── System ──────────────────────────────────────────────────────────────────

export function useSystemHealth() {
  return useQuery({
    queryKey: qk.health(),
    queryFn: () => api.health(),
    refetchInterval: 30_000,
    retry: 2,
  })
}

export function useSystemMetrics() {
  return useQuery({
    queryKey: qk.metrics(),
    queryFn: () => api.metrics(),
    refetchInterval: 15_000,
  })
}

// ── Models ───────────────────────────────────────────────────────────────────

export function useModels() {
  return useQuery({
    queryKey: qk.models(),
    queryFn: () => api.models(),
    staleTime: 5 * 60_000,
  })
}

export function useModelComparison() {
  return useQuery({
    queryKey: qk.modelComparison(),
    queryFn: () => api.modelComparison(),
    staleTime: 10 * 60_000,
  })
}

export function useCrossValidation() {
  return useQuery({
    queryKey: qk.modelCV(),
    queryFn: () => api.crossValidation(),
    staleTime: 10 * 60_000,
  })
}

export function useAblation() {
  return useQuery({
    queryKey: qk.modelAblation(),
    queryFn: () => api.ablation(),
    staleTime: 10 * 60_000,
  })
}

export function useCrossDomain() {
  return useQuery({
    queryKey: qk.modelCrossDomain(),
    queryFn: () => api.crossDomain(),
    staleTime: 10 * 60_000,
  })
}

export function useFeatureImportance() {
  return useQuery({
    queryKey: qk.modelFeatureImportance(),
    queryFn: () => api.featureImportance(),
    staleTime: 10 * 60_000,
  })
}

export function useShap() {
  return useQuery({
    queryKey: qk.modelShap(),
    queryFn: () => api.shapImportance(),
    staleTime: 10 * 60_000,
  })
}

export function useConfusionMatrices() {
  return useQuery({
    queryKey: qk.modelConfusion(),
    queryFn: () => api.confusionMatrices(),
    staleTime: 10 * 60_000,
  })
}

export function useHyperparameters() {
  return useQuery({
    queryKey: qk.modelHyperparams(),
    queryFn: () => api.hyperparameters(),
    staleTime: 10 * 60_000,
  })
}

// ── Datasets ─────────────────────────────────────────────────────────────────

export function useDatasetStats() {
  return useQuery({
    queryKey: qk.datasetStats(),
    queryFn: () => api.datasetStats(),
    staleTime: 5 * 60_000,
  })
}

export function useDatasetInventory() {
  return useQuery({
    queryKey: qk.datasetInventory(),
    queryFn: () => api.datasetInventory(),
    staleTime: 10 * 60_000,
  })
}

export function useDatasetSplits() {
  return useQuery({
    queryKey: qk.datasetSplits(),
    queryFn: () => api.datasetSplits(),
    staleTime: 10 * 60_000,
  })
}

// ── Incidents ─────────────────────────────────────────────────────────────────

export function useIncidents(params?: { status?: string; limit?: number }) {
  return useQuery({
    queryKey: qk.incidents(params),
    queryFn: () => api.incidents(params),
    refetchInterval: 30_000,
  })
}

export function useAlerts(params?: { is_acknowledged?: boolean; limit?: number }) {
  return useQuery({
    queryKey: qk.alerts(params),
    queryFn: () => api.alerts(params),
    refetchInterval: 20_000,
  })
}

export function useAcknowledgeAlert() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (id: string) => api.acknowledgeAlert(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["alerts"] })
      qc.invalidateQueries({ queryKey: qk.metrics() })
    },
  })
}

// ── Readings & Severity ───────────────────────────────────────────────────────

export function useReadings(params?: {
  severity?: string
  predicted_label?: string
  device_id?: string
  segment_id?: string
  upload_mode?: string
  search?: string
  limit?: number
  offset?: number
}) {
  return useQuery({
    queryKey: qk.readings(params),
    queryFn: () => api.readings(params),
    refetchInterval: 15_000,
  })
}

export function useReadingDetail(recordingId: string | null) {
  return useQuery({
    queryKey: qk.reading(recordingId ?? ""),
    queryFn: () => api.readingDetail(recordingId!),
    enabled: !!recordingId,
  })
}

export function useAnalyzeSignal() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ recordingId, body }: {
      recordingId: string
      body?: { device_serial?: string; segment_id?: string; algorithm?: string; persist?: boolean; auto_escalate?: boolean }
    }) => api.analyzeSignal(recordingId, body),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["readings"] })
      qc.invalidateQueries({ queryKey: qk.metrics() })
      qc.invalidateQueries({ queryKey: ["incidents"] })
      qc.invalidateQueries({ queryKey: ["alerts"] })
      qc.invalidateQueries({ queryKey: qk.pipelines() })
    },
  })
}

// ── Auth ──────────────────────────────────────────────────────────────────────

export function useCurrentUser() {
  return useQuery({
    queryKey: qk.me(),
    queryFn: () => api.me(),
    retry: false,
    staleTime: 60_000,
  })
}

// ── Devices ───────────────────────────────────────────────────────────────────

export function useDevices() {
  return useQuery({
    queryKey: qk.devices(),
    queryFn: () => api.devices(),
    refetchInterval: 30_000,
  })
}

// ── Pipelines ─────────────────────────────────────────────────────────────────

export function usePipelines() {
  return useQuery({
    queryKey: qk.pipelines(),
    queryFn: () => api.pipelines(),
    refetchInterval: 30_000,
  })
}

export function useCreatePipeline() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: Parameters<typeof api.createPipeline>[0]) => api.createPipeline(body),
    onSuccess: () => qc.invalidateQueries({ queryKey: qk.pipelines() }),
  })
}

export function useSavePipelineTopology() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ pipelineId, topology }: { pipelineId: string; topology: { nodes: unknown[]; edges: unknown[] } }) =>
      api.savePipelineTopology(pipelineId, topology),
    onSuccess: () => qc.invalidateQueries({ queryKey: qk.pipelines() }),
  })
}

export function useBootstrapPipeline() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: () => api.bootstrapPipeline(),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: qk.pipelines() })
      qc.invalidateQueries({ queryKey: qk.devices() })
    },
  })
}

export function useRegisterDevice() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: Parameters<typeof api.registerDevice>[0]) => api.registerDevice(body),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: qk.devices() })
      qc.invalidateQueries({ queryKey: qk.pipelines() })
    },
  })
}

export function useUpdateDevice() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ deviceId, body }: { deviceId: string; body: Record<string, unknown> }) =>
      api.updateDevice(deviceId, body),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: qk.devices() })
      qc.invalidateQueries({ queryKey: qk.pipelines() })
    },
  })
}

// ── MQTT ─────────────────────────────────────────────────────────────────────

export function useMqttHealth() {
  return useQuery({
    queryKey: qk.mqttHealth(),
    queryFn: async () => {
      const r = await fetch(
        `${process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000"}/api/v1/mqtt/health`
      )
      if (!r.ok) throw new Error("MQTT health unavailable")
      return r.json()
    },
    refetchInterval: 15_000,
    retry: 1,
  })
}

export function useMqttReplayStatus() {
  return useQuery({
    queryKey: qk.mqttReplayStatus(),
    queryFn: async () => {
      const r = await fetch(
        `${process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000"}/api/v1/mqtt/replay/status`
      )
      if (!r.ok) throw new Error("Replay status unavailable")
      return r.json()
    },
    refetchInterval: 5_000,
  })
}

export function useMqttReplayMutation() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: async (config: {
      action: "start" | "stop"
      n_devices?: number
      speed?: number
      seed?: number
      per_device_recordings?: number
    }) => {
      const base = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000"
      if (config.action === "start") {
        const r = await fetch(`${base}/api/v1/mqtt/replay/start`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            n_devices: config.n_devices ?? 1,
            speed: config.speed ?? 10.0,
            seed: config.seed ?? 42,
            per_device_recordings: config.per_device_recordings ?? 3,
          }),
        })
        if (!r.ok) {
          const err = await r.json().catch(() => ({ detail: r.statusText }))
          throw new Error(err.detail ?? "Failed to start replay")
        }
        return r.json()
      } else {
        const r = await fetch(`${base}/api/v1/mqtt/replay/stop`, { method: "POST" })
        if (!r.ok) throw new Error("Failed to stop replay")
        return r.json()
      }
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: qk.mqttReplayStatus() })
      qc.invalidateQueries({ queryKey: qk.mqttHealth() })
    },
  })
}

// ── Acoustic memory ───────────────────────────────────────────────────────────

export function useAcousticMemoryStatus() {
  return useQuery({
    queryKey: qk.acousticMemoryStatus(),
    queryFn: async () => {
      const r = await fetch(
        `${process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000"}/api/v1/acoustic-memory/status`
      )
      if (!r.ok) throw new Error("Acoustic memory unavailable")
      return r.json()
    },
    retry: 1,
    staleTime: 60_000,
  })
}

export function useAcousticMemorySearch(
  featureVector: number[] | null,
  topK: number = 10,
  datasetFilter?: string,
  sensorFilter?: string,
) {
  return useQuery({
    queryKey: qk.acousticMemorySearch(featureVector ?? [], topK, datasetFilter, sensorFilter),
    queryFn: async () => {
      const base = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000"
      const r = await fetch(`${base}/api/v1/acoustic-memory/search`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          feature_vector: featureVector,
          top_k: topK,
          dataset_filter: datasetFilter ?? null,
          sensor_filter: sensorFilter ?? null,
        }),
      })
      if (!r.ok) throw new Error("Search failed")
      return r.json()
    },
    enabled: featureVector !== null && featureVector.length === 78,
    staleTime: 60_000,
  })
}

// ── DSP ───────────────────────────────────────────────────────────────────────

export function useDspWaveform(recordingId: string | null) {
  return useQuery({
    queryKey: qk.dspWaveform(recordingId ?? ""),
    queryFn: () => api.waveform(recordingId!),
    enabled: !!recordingId,
    staleTime: 5 * 60_000,
  })
}

export function useDspSpectrum(recordingId: string | null) {
  return useQuery({
    queryKey: qk.dspSpectrum(recordingId ?? ""),
    queryFn: () => api.spectrum(recordingId!),
    enabled: !!recordingId,
    staleTime: 5 * 60_000,
  })
}

export function useDspPsd(recordingId: string | null) {
  return useQuery({
    queryKey: qk.dspPsd(recordingId ?? ""),
    queryFn: () => api.psd(recordingId!),
    enabled: !!recordingId,
    staleTime: 5 * 60_000,
  })
}

export function useDspSpectrogram(recordingId: string | null) {
  return useQuery({
    queryKey: qk.dspSpectrogram(recordingId ?? ""),
    queryFn: () => api.spectrogram(recordingId!),
    enabled: !!recordingId,
    staleTime: 5 * 60_000,
  })
}

export function useDspFeatures(recordingId: string | null) {
  return useQuery({
    queryKey: qk.dspFeatures(recordingId ?? ""),
    queryFn: () => api.features(recordingId!),
    enabled: !!recordingId,
    staleTime: 5 * 60_000,
  })
}

// ── Upload mutation ───────────────────────────────────────────────────────────

export function useUploadSignal() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (file: File) => api.uploadSignal(file),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["recordings"] })
    },
  })
}

// ── Predict mutation ──────────────────────────────────────────────────────────

export function usePredict() {
  return useMutation({
    mutationFn: ({ features, algorithm }: { features: number[]; algorithm?: string }) =>
      api.predict(features, algorithm),
  })
}
