"""Pydantic schemas for the DSP API."""
from __future__ import annotations
from typing import Optional, Any
from pydantic import BaseModel, Field


class SignalUploadResponse(BaseModel):
    recording_id: str
    sampling_rate_hz: int
    duration_seconds: float
    channel_count: int
    sample_count: int
    source_provenance: Optional[str] = None


class QualityResponse(BaseModel):
    recording_id: str
    status: str
    rms: Optional[float] = None
    peak: Optional[float] = None
    dc_offset: Optional[float] = None
    std: Optional[float] = None
    clip_fraction: Optional[float] = None
    nan_count: int = 0
    inf_count: int = 0
    issues: list[dict] = Field(default_factory=list)


class WaveformResponse(BaseModel):
    recording_id: str
    sampling_rate_hz: int
    duration_seconds: float
    times_s: list[float]
    samples: list[float]
    downsampled: bool = False
    downsample_factor: int = 1


class SpectrumResponse(BaseModel):
    recording_id: str
    sampling_rate_hz: int
    frequencies_hz: list[float]
    magnitudes: list[float]
    n_fft: int
    window: str


class PSDResponse(BaseModel):
    recording_id: str
    sampling_rate_hz: int
    frequencies_hz: list[float]
    psd: list[float]
    nperseg: int
    total_power: float
    peak_freq_hz: float


class SpectrogramResponse(BaseModel):
    recording_id: str
    sampling_rate_hz: int
    frequencies_hz: list[float]
    times_s: list[float]
    values: list[list[float]]
    kind: str
    n_fft: int
    hop_length: int


class FeaturesResponse(BaseModel):
    recording_id: str
    canonical_label: str
    feature_count: int
    feature_names: list[str]
    feature_vector: list[float]
    nan_count: int
    processing_seconds: float
    config_hash: str


class FeatureManifestResponse(BaseModel):
    feature_count: int
    feature_families: list[str]
    features: list[dict]


class AutocorrelationResponse(BaseModel):
    recording_id: str
    lags_samples: list[int]
    lags_seconds: list[float]
    acf_values: list[float]
    sampling_rate_hz: int


class WaveletResponse(BaseModel):
    recording_id: str
    wavelet: str
    level: int
    feature_names: list[str]
    feature_values: list[float]


class DSPJobRequest(BaseModel):
    recording_id: str
    operations: list[str] = Field(
        default=["validate", "features"],
        description="Operations to perform: validate, waveform, spectrum, psd, spectrogram, features, autocorrelation, wavelets",
    )
    preprocessing: dict[str, Any] = Field(default_factory=dict)
    feature_config: dict[str, Any] = Field(default_factory=dict)


class DSPJobResponse(BaseModel):
    job_id: str
    status: str
    recording_id: str
    results: dict[str, Any] = Field(default_factory=dict)
    error: Optional[str] = None
