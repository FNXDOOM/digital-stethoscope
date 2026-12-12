/**
 * Typed API client for the Digital Stethoscope 2.0 backend.
 * Connects the frontend to the live FastAPI service.
 */

const API_URL = (() => {
  const url = process.env.NEXT_PUBLIC_API_URL
  if (!url) {
    // Development fallback only — log a warning so it's visible
    if (process.env.NODE_ENV !== 'production') {
      console.warn('[DS2] NEXT_PUBLIC_API_URL not set — falling back to http://127.0.0.1:8000 (dev only)')
      return 'http://127.0.0.1:8000'
    }
    throw new Error('NEXT_PUBLIC_API_URL is required in production')
  }
  return url
})()

// ── Types ─────────────────────────────────────────────────────────────────────

export interface ModelInfo {
  id: string
  name: string
  algorithm: string
  status: string
  artifact_path: string
  feature_count: number
  feature_hash: string
  holdout_metrics: {
    accuracy: number | null
    macro_f1: number | null
    roc_auc: number | null
    balanced_accuracy: number | null
  }
  cv_metrics: {
    f1_mean: number | null
    f1_std: number | null
    roc_auc_mean: number | null
  } | null
}

export interface ModelListResponse {
  models: ModelInfo[]
  primary_algorithm: string | null
  registry_available: boolean
}

export interface ComparisonRow {
  model: string
  accuracy: number | null
  balanced_accuracy: number | null
  macro_f1: number | null
  macro_precision: number | null
  macro_recall: number | null
  roc_auc: number | null
  pr_auc?: number | null
}

export interface CVRow {
  model: string
  f1_mean: number
  f1_std: number
  f1_weighted_mean?: number
  balanced_accuracy_mean: number
  roc_auc_mean: number
  [key: string]: number | string | undefined
}

export interface AblationRow {
  family: string
  n_features: number
  f1_mean: number
  f1_std: number
  bacc_mean: number
  auc_mean: number
}

export interface CrossDomainRow {
  model: string
  train_dataset: string
  test_dataset: string
  train_n: number
  test_n: number | null
  macro_f1: number | null
  accuracy: number | null
  roc_auc: number | null
}

export interface FeatureImportance {
  type: string
  features: string[]
  values: number[]
  source: string
}

export interface ShapImportance extends FeatureImportance {
  note: string
}

export interface DatasetStats {
  source: string
  total_recordings: number
  labels: Record<string, number>
  datasets: Record<string, number>
  sensor_modalities: Record<string, number>
  sampling_rates: Record<string, number>
  duration_stats?: { mean: number; min: number; max: number }
}

export interface SystemHealth {
  status: string
  services: Record<string, string>
  uptime_seconds: number
  version: string
  environment: string
}

export interface SystemMetrics {
  recordings: { total: number; processed: number; processing_rate: number }
  predictions: { total: number }
  incidents: { open: number; resolved: number }
  label_distribution: Record<string, number | null>
  computed_from: string
}

export interface PredictionResponse {
  predicted_label: 'leak' | 'normal'
  confidence: number | null
  probabilities: { leak: number; normal: number } | null
  inference_ms: number
  model_name: string
  model_algorithm: string
  feature_hash: string
  model_unavailable: boolean
}

export interface WaveformResponse {
  recording_id: string
  sampling_rate_hz: number
  duration_seconds: number
  times_s: number[]
  samples: number[]
  downsampled: boolean
  downsample_factor: number
}

export interface SpectrumResponse {
  recording_id: string
  sampling_rate_hz: number
  frequencies_hz: number[]
  magnitudes: number[]
  n_fft: number
  window: string
}

export interface PSDResponse {
  recording_id: string
  sampling_rate_hz: number
  frequencies_hz: number[]
  psd: number[]
  nperseg: number
  total_power: number
  peak_freq_hz: number
}

export interface SpectrogramResponse {
  recording_id: string
  sampling_rate_hz: number
  frequencies_hz: number[]
  times_s: number[]
  values: number[][]
  kind: string
  n_fft: number
  hop_length: number
}

export interface FeaturesResponse {
  recording_id: string
  canonical_label: string
  feature_count: number
  feature_names: string[]
  feature_vector: number[]
  nan_count: number
  processing_seconds: number
  config_hash: string
}

export interface SignalUploadResponse {
  recording_id: string
  sampling_rate_hz: number
  duration_seconds: number
  channel_count: number
  sample_count: number
  source_provenance: string | null
}

export interface QualityResponse {
  recording_id: string
  status: string
  rms: number | null
  peak: number | null
  dc_offset: number | null
  std: number | null
  clip_fraction: number | null
  nan_count: number
  inf_count: number
  issues: Array<{ code: string; severity: string; description: string }>
}

export interface SeverityInfo {
  severity_level: 'critical' | 'high' | 'medium' | 'low' | 'normal'
  severity_score: number
  leak_probability: number | null
  confidence: number | null
  predicted_label: string | null
  quality_status: string | null
  factors: string[]
  recommended_action: string
}

export interface ReadingItem {
  recording_id: string
  source_provenance: string | null
  sensor_modality: string | null
  sampling_rate_hz: number | null
  duration_seconds: number | null
  channel_count: number | null
  sample_count: number | null
  canonical_label: string | null
  processing_status: string
  quality_status: string | null
  upload_mode: string
  acquired_at: string | null
  processed_at: string | null
  created_at: string
  rms: number | null
  peak: number | null
  dc_offset: number | null
  clip_fraction: number | null
  issues: Array<{ code: string; severity: string; description: string }>
  prediction_id: string | null
  predicted_label: string | null
  confidence: number | null
  probabilities: { leak: number; normal: number } | null
  leak_probability: number | null
  model_name: string | null
  model_algorithm: string | null
  inference_ms: number | null
  severity_level: 'critical' | 'high' | 'medium' | 'low' | 'normal'
  severity_score: number
  severity_factors: string[]
  recommended_action: string
  device_id: string | null
  device_serial: string | null
  device_name: string | null
  segment_id: string | null
  segment_name: string | null
  pipeline_id: string | null
  pipeline_name: string | null
}

export interface ReadingsResponse {
  items: ReadingItem[]
  total: number
  limit: number
  offset: number
  summary: {
    total: number
    critical: number
    high: number
    medium: number
    low: number
    normal: number
    leaks_detected: number
    avg_severity_score: number
  }
}

export interface AnalyzeSignalResponse {
  recording_id: string
  quality: Omit<QualityResponse, 'recording_id' | 'nan_count' | 'inf_count'>
  features: {
    feature_count: number
    feature_names: string[]
    feature_vector: number[]
    nan_count: number
    config_hash: string
  }
  primary_prediction: PredictionResponse
  model_consensus: PredictionResponse[]
  severity: SeverityInfo
  persisted: boolean
  incident_id: string | null
}

export interface AuthResponse {
  access_token: string
  token_type: string
  user: {
    id: string
    email: string
    display_name: string | null
  }
}

// ── Client ───────────────────────────────────────────────────────────────────

export class ApiClient {
  private baseUrl: string
  private token: string | null = null

  constructor(baseUrl: string = API_URL) {
    this.baseUrl = baseUrl
    if (typeof window !== 'undefined') {
      // Restore session token
      this.token = localStorage.getItem('ds2_access_token')
    }
  }

  setToken(token: string | null) {
    this.token = token
    if (typeof window !== 'undefined') {
      if (token) localStorage.setItem('ds2_access_token', token)
      else localStorage.removeItem('ds2_access_token')
    }
  }

  private async request<T>(path: string, init?: RequestInit): Promise<T> {
    const headers = new Headers(init?.headers)
    if (this.token) headers.set('Authorization', `Bearer ${this.token}`)
    if (init?.body && !(init.body instanceof FormData)) {
      headers.set('Content-Type', 'application/json')
    }
    const res = await fetch(`${this.baseUrl}${path}`, { ...init, headers })
    if (!res.ok) {
      const detail = await res.text().catch(() => res.statusText)
      throw new Error(`API ${res.status}: ${detail}`)
    }
    return res.json() as Promise<T>
  }

  // ── System ────────────────────────────────────────────────────────────
  async health(): Promise<SystemHealth> {
    return this.request<SystemHealth>('/api/v1/system/health')
  }
  async metrics(): Promise<SystemMetrics> {
    return this.request<SystemMetrics>('/api/v1/system/metrics')
  }
  async globalSearch(q: string): Promise<{
    query: string
    results: Array<{ kind: string; id: string; title: string; subtitle: string; href: string }>
  }> {
    return this.request(`/api/v1/system/search?q=${encodeURIComponent(q)}`)
  }

  // ── Auth ──────────────────────────────────────────────────────────────
  async login(email: string, password: string): Promise<AuthResponse> {
    return this.request<AuthResponse>('/api/v1/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    })
  }
  async register(email: string, password: string, displayName?: string): Promise<AuthResponse> {
    return this.request<AuthResponse>('/api/v1/auth/register', {
      method: 'POST',
      body: JSON.stringify({ email, password, display_name: displayName }),
    })
  }
  async me(): Promise<{ id: string; email: string; display_name: string | null; is_active: boolean }> {
    return this.request('/api/v1/auth/me')
  }

  // ── Readings & Severity ───────────────────────────────────────────────
  async readings(params?: {
    severity?: string
    predicted_label?: string
    device_id?: string
    segment_id?: string
    upload_mode?: string
    search?: string
    limit?: number
    offset?: number
  }): Promise<ReadingsResponse> {
    const q = new URLSearchParams()
    if (params?.severity) q.set('severity', params.severity)
    if (params?.predicted_label) q.set('predicted_label', params.predicted_label)
    if (params?.device_id) q.set('device_id', params.device_id)
    if (params?.segment_id) q.set('segment_id', params.segment_id)
    if (params?.upload_mode) q.set('upload_mode', params.upload_mode)
    if (params?.search) q.set('search', params.search)
    if (params?.limit) q.set('limit', String(params.limit))
    if (params?.offset) q.set('offset', String(params.offset))
    return this.request<ReadingsResponse>(`/api/v1/readings?${q}`)
  }
  async readingDetail(recordingId: string): Promise<ReadingItem & {
    features: { feature_count: number; feature_names: string[]; feature_vector: number[]; nan_count: number; config_hash: string | null } | null
    predictions: Array<Record<string, unknown>>
    incidents: Array<Record<string, unknown>>
  }> {
    return this.request(`/api/v1/readings/${recordingId}`)
  }
  async analyzeSignal(recordingId: string, body?: {
    device_serial?: string
    segment_id?: string
    algorithm?: string
    persist?: boolean
    auto_escalate?: boolean
  }): Promise<AnalyzeSignalResponse> {
    return this.request<AnalyzeSignalResponse>(`/api/v1/signals/${recordingId}/analyze`, {
      method: 'POST',
      body: JSON.stringify(body ?? { persist: true, auto_escalate: true }),
    })
  }
  async escalateReading(recordingId: string): Promise<{ incident_id: string; status: string; priority: string }> {
    return this.request(`/api/v1/readings/${recordingId}/escalate`, { method: 'POST' })
  }

  // ── Models ─────────────────────────────────────────────────────────────
  async models(): Promise<ModelListResponse> {
    return this.request<ModelListResponse>('/api/v1/models')
  }
  async modelComparison(): Promise<{ data: ComparisonRow[] }> {
    return this.request('/api/v1/models/comparison')
  }
  async crossValidation(): Promise<{ data: CVRow[] }> {
    return this.request('/api/v1/models/cross-validation')
  }
  async confusionMatrices(): Promise<{ label_names: string[]; matrices: Record<string, number[][]> }> {
    return this.request('/api/v1/models/confusion-matrices')
  }
  async featureImportance(): Promise<FeatureImportance> {
    return this.request('/api/v1/models/feature-importance')
  }
  async shapImportance(): Promise<ShapImportance> {
    return this.request('/api/v1/models/shap')
  }
  async ablation(): Promise<{ data: AblationRow[] }> {
    return this.request('/api/v1/models/ablation')
  }
  async crossDomain(): Promise<{ data: CrossDomainRow[] }> {
    return this.request('/api/v1/models/cross-domain')
  }
  async hyperparameters(): Promise<Record<string, unknown>> {
    return this.request('/api/v1/models/hyperparameters')
  }
  async predict(featureVector: number[], algorithm?: string): Promise<PredictionResponse> {
    return this.request('/api/v1/models/predict', {
      method: 'POST',
      body: JSON.stringify({ feature_vector: featureVector, algorithm }),
    })
  }

  // ── Datasets ────────────────────────────────────────────────────────────
  async datasetStats(): Promise<DatasetStats> {
    return this.request('/api/v1/datasets/statistics')
  }
  async datasetInventory(): Promise<Record<string, unknown>> {
    return this.request('/api/v1/datasets/inventory')
  }
  async datasetSplits(): Promise<Record<string, unknown>> {
    return this.request('/api/v1/datasets/splits')
  }

  // ── DSP (Live Acoustic Lab) ─────────────────────────────────────────────
  async uploadSignal(file: File): Promise<SignalUploadResponse> {
    const form = new FormData()
    form.append('file', file)
    return this.request('/api/v1/signals/upload', { method: 'POST', body: form })
  }
  async waveform(recordingId: string): Promise<WaveformResponse> {
    return this.request(`/api/v1/signals/${recordingId}/waveform`)
  }
  async spectrum(recordingId: string): Promise<SpectrumResponse> {
    return this.request(`/api/v1/signals/${recordingId}/spectrum`)
  }
  async psd(recordingId: string): Promise<PSDResponse> {
    return this.request(`/api/v1/signals/${recordingId}/psd`)
  }
  async spectrogram(recordingId: string): Promise<SpectrogramResponse> {
    return this.request(`/api/v1/signals/${recordingId}/spectrogram`)
  }
  async features(recordingId: string): Promise<FeaturesResponse> {
    return this.request(`/api/v1/signals/${recordingId}/features`)
  }
  async quality(recordingId: string): Promise<QualityResponse> {
    return this.request(`/api/v1/signals/${recordingId}/quality`)
  }
  async autocorrelation(recordingId: string): Promise<{
    recording_id: string
    lags_seconds: number[]
    acf_values: number[]
    sampling_rate_hz: number
  }> {
    return this.request(`/api/v1/signals/${recordingId}/autocorrelation`)
  }

  // ── Incidents ────────────────────────────────────────────────────────────
  async incidents(params?: { status?: string; limit?: number }): Promise<{
    items: Array<Record<string, unknown>>
    total: number
  }> {
    const q = new URLSearchParams()
    if (params?.status) q.set('status', params.status)
    if (params?.limit) q.set('limit', String(params.limit))
    return this.request(`/api/v1/incidents?${q}`)
  }
  async acknowledgeIncident(id: string): Promise<unknown> {
    return this.request(`/api/v1/incidents/${id}`, {
      method: 'PATCH',
      body: JSON.stringify({ status: 'acknowledged' }),
    })
  }
  async acknowledgeAlert(id: string): Promise<unknown> {
    return this.request(`/api/v1/alerts/${id}/acknowledge`, { method: 'POST' })
  }
  async alerts(params?: { is_acknowledged?: boolean; limit?: number }): Promise<{
    items: Array<Record<string, unknown>>
    total: number
  }> {
    const q = new URLSearchParams()
    if (params?.is_acknowledged !== undefined) q.set('is_acknowledged', String(params.is_acknowledged))
    if (params?.limit) q.set('limit', String(params.limit))
    return this.request(`/api/v1/alerts?${q}`)
  }

  // ── Devices & Pipelines ─────────────────────────────────────────────────
  async devices(): Promise<{
    items: Array<Record<string, unknown>>
    total: number
  }> {
    return this.request('/api/v1/devices')
  }
  async registerDevice(body: {
    device_serial: string
    device_name?: string
    sensor_modality?: string
    hardware_model?: string
    nominal_sampling_rate_hz?: number
    segment_id?: string
  }): Promise<Record<string, unknown>> {
    return this.request('/api/v1/devices', { method: 'POST', body: JSON.stringify(body) })
  }
  async updateDevice(deviceId: string, body: Record<string, unknown>): Promise<Record<string, unknown>> {
    return this.request(`/api/v1/devices/${deviceId}`, { method: 'PATCH', body: JSON.stringify(body) })
  }
  async pipelines(): Promise<{
    items: Array<Record<string, unknown>>
    total: number
  }> {
    return this.request('/api/v1/pipelines')
  }
  async createPipeline(body: {
    name: string
    description?: string
    material?: string
    diameter_mm?: number
    length_m?: number
    operating_pressure_bar?: number
    segments?: Array<{ name: string; material?: string; diameter_mm?: number; length_m?: number }>
  }): Promise<Record<string, unknown>> {
    return this.request('/api/v1/pipelines', { method: 'POST', body: JSON.stringify(body) })
  }
  async addPipelineSegment(pipelineId: string, body: {
    name: string
    material?: string
    diameter_mm?: number
    length_m?: number
  }): Promise<Record<string, unknown>> {
    return this.request(`/api/v1/pipelines/${pipelineId}/segments`, { method: 'POST', body: JSON.stringify(body) })
  }
  async savePipelineTopology(pipelineId: string, topology: { nodes: unknown[]; edges: unknown[] }): Promise<unknown> {
    return this.request(`/api/v1/pipelines/${pipelineId}/topology`, { method: 'PUT', body: JSON.stringify(topology) })
  }
  async deletePipeline(pipelineId: string): Promise<unknown> {
    return this.request(`/api/v1/pipelines/${pipelineId}`, { method: 'DELETE' })
  }
  async bootstrapPipeline(): Promise<Record<string, unknown>> {
    return this.request('/api/v1/pipelines/bootstrap', { method: 'POST' })
  }

  // ── Research ─────────────────────────────────────────────────────────────
  async researchArtifacts(): Promise<{
    items: Array<{ name: string; path: string; type: string; size_bytes: number }>
    total: number
  }> {
    return this.request('/api/v1/system/research/artifacts')
  }
  async benchmarks(): Promise<Record<string, unknown>> {
    return this.request('/api/v1/system/research/benchmarks')
  }
  figureUrl(name: string, format: 'svg' | 'png' | 'pdf' = 'svg'): string {
    return `${this.baseUrl}/api/v1/system/research/figures/${name}.${format}`
  }
}

// Singleton
export const api = new ApiClient()
