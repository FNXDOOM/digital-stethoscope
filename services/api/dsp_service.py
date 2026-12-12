"""
FastAPI DSP service for Digital Stethoscope 2.0.

Endpoints:
  POST /api/v1/signals/upload
  GET  /api/v1/signals/{recording_id}
  POST /api/v1/signals/{recording_id}/validate
  POST /api/v1/signals/{recording_id}/process
  GET  /api/v1/signals/{recording_id}/waveform
  GET  /api/v1/signals/{recording_id}/spectrum
  GET  /api/v1/signals/{recording_id}/psd
  GET  /api/v1/signals/{recording_id}/spectrogram
  GET  /api/v1/signals/{recording_id}/features
  GET  /api/v1/signals/{recording_id}/quality
  GET  /api/v1/signals/{recording_id}/autocorrelation
  GET  /api/v1/signals/{recording_id}/wavelets
  POST /api/v1/dsp/jobs
  GET  /api/v1/dsp/jobs/{job_id}
  GET  /api/v1/features/manifest
"""
from __future__ import annotations

import logging
import tempfile
import uuid
from pathlib import Path
from typing import Any

import numpy as np

try:
    from fastapi import FastAPI, File, HTTPException, UploadFile, BackgroundTasks
    from fastapi.middleware.cors import CORSMiddleware
    _FASTAPI_AVAILABLE = True
except ImportError:
    _FASTAPI_AVAILABLE = False

from ml.preprocessing.signal_loader import load_signal
from ml.preprocessing.signal_validator import validate_signal
from ml.preprocessing.pipeline import PreprocessingConfig, run_preprocessing
from ml.features.feature_extractor import FeatureExtractor, FeatureConfig
from ml.features.feature_registry import ALL_FEATURES, FEATURE_COUNT, FEATURE_FAMILIES, save_manifest
from ml.features.frequency_domain import compute_fft
from ml.features.power_spectral_density import compute_welch_psd, total_spectral_power
from ml.features.time_frequency import compute_stft, log_power_spectrogram, spectrogram_to_dict
from ml.features.autocorrelation import compute_autocorrelation
from ml.features.wavelet import extract_wavelet_features
from ml.signal_model import AcousticSignal, CanonicalLabel, SensorModality
from services.api.schemas import (
    AutocorrelationResponse, DSPJobRequest, DSPJobResponse,
    FeatureManifestResponse, FeaturesResponse, PSDResponse,
    QualityResponse, SignalUploadResponse, SpectrumResponse,
    SpectrogramResponse, WaveletResponse, WaveformResponse,
)

logger = logging.getLogger(__name__)

# In-memory signal store (replace with Redis/DB in production)
_signal_store: dict[str, AcousticSignal] = {}
_job_store: dict[str, dict] = {}

MAX_UPLOAD_MB = 50
MAX_WAVEFORM_POINTS = 8000  # downsample for frontend


def _get_signal(recording_id: str) -> AcousticSignal:
    if recording_id not in _signal_store:
        raise HTTPException(status_code=404, detail=f"Recording '{recording_id}' not found.")
    return _signal_store[recording_id]


def _downsample_waveform(samples: np.ndarray, max_points: int) -> tuple[np.ndarray, int]:
    n = len(samples)
    if n <= max_points:
        return samples, 1
    factor = n // max_points
    return samples[::factor], factor


if _FASTAPI_AVAILABLE:
    app = FastAPI(
        title="Digital Stethoscope 2.0 — DSP API",
        version="2.0.0",
        description="Acoustic signal processing and feature extraction API",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Upload ──────────────────────────────────────────────────────────────
    @app.post("/api/v1/signals/upload", response_model=SignalUploadResponse)
    async def upload_signal(file: UploadFile = File(...)):
        if file.size and file.size > MAX_UPLOAD_MB * 1024 * 1024:
            raise HTTPException(413, f"File too large. Max {MAX_UPLOAD_MB} MB.")
        suffix = Path(file.filename).suffix.lower()
        if suffix not in {".wav", ".flac", ".raw"}:
            raise HTTPException(415, f"Unsupported format '{suffix}'.")

        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
            tmp.write(await file.read())
            tmp_path = Path(tmp.name)

        try:
            signal = load_signal(
                tmp_path,
                dataset_id="upload",
                source_provenance=f"upload:{file.filename}",
            )
        except Exception as e:
            raise HTTPException(422, f"Failed to load signal: {e}")
        finally:
            tmp_path.unlink(missing_ok=True)

        _signal_store[signal.recording_id] = signal
        return SignalUploadResponse(
            recording_id=signal.recording_id,
            sampling_rate_hz=signal.sampling_rate_hz,
            duration_seconds=signal.duration_seconds,
            channel_count=signal.channel_count,
            sample_count=signal.sample_count,
            source_provenance=signal.source_provenance,
        )

    # ── Quality ─────────────────────────────────────────────────────────────
    @app.post("/api/v1/signals/{recording_id}/validate", response_model=QualityResponse)
    async def validate(recording_id: str):
        signal = _get_signal(recording_id)
        report = validate_signal(signal)
        return QualityResponse(
            recording_id=recording_id,
            status=report.status.value,
            rms=report.rms, peak=report.peak,
            dc_offset=report.dc_offset, std=report.std,
            clip_fraction=report.clip_fraction,
            nan_count=report.nan_count, inf_count=report.inf_count,
            issues=[{"code": i.code, "severity": i.severity,
                     "description": i.description} for i in report.issues],
        )

    @app.get("/api/v1/signals/{recording_id}/quality", response_model=QualityResponse)
    async def quality(recording_id: str):
        return await validate(recording_id)

    # ── Waveform ─────────────────────────────────────────────────────────────
    @app.get("/api/v1/signals/{recording_id}/waveform", response_model=WaveformResponse)
    async def waveform(recording_id: str):
        signal = _get_signal(recording_id)
        x = signal.mono
        ds, factor = _downsample_waveform(x, MAX_WAVEFORM_POINTS)
        sr = signal.sampling_rate_hz
        times = (np.arange(len(ds)) * factor / sr).tolist()
        return WaveformResponse(
            recording_id=recording_id,
            sampling_rate_hz=sr,
            duration_seconds=signal.duration_seconds,
            times_s=times,
            samples=ds.tolist(),
            downsampled=(factor > 1),
            downsample_factor=factor,
        )

    # ── Spectrum ──────────────────────────────────────────────────────────────
    @app.get("/api/v1/signals/{recording_id}/spectrum", response_model=SpectrumResponse)
    async def spectrum(recording_id: str, n_fft: int = 1024, window: str = "hann"):
        signal = _get_signal(recording_id)
        x = signal.mono
        freqs, mags = compute_fft(x, signal.sampling_rate_hz, n_fft=n_fft, window=window)
        return SpectrumResponse(
            recording_id=recording_id,
            sampling_rate_hz=signal.sampling_rate_hz,
            frequencies_hz=freqs.tolist(),
            magnitudes=mags.tolist(),
            n_fft=n_fft, window=window,
        )

    # ── PSD ───────────────────────────────────────────────────────────────────
    @app.get("/api/v1/signals/{recording_id}/psd", response_model=PSDResponse)
    async def psd(recording_id: str, nperseg: int = 256):
        signal = _get_signal(recording_id)
        x = signal.mono
        freqs, psd_vals = compute_welch_psd(x, signal.sampling_rate_hz, nperseg=nperseg)
        total = total_spectral_power(freqs, psd_vals)
        peak_idx = int(np.argmax(psd_vals))
        return PSDResponse(
            recording_id=recording_id,
            sampling_rate_hz=signal.sampling_rate_hz,
            frequencies_hz=freqs.tolist(),
            psd=psd_vals.tolist(),
            nperseg=nperseg,
            total_power=total,
            peak_freq_hz=float(freqs[peak_idx]),
        )

    # ── Spectrogram ───────────────────────────────────────────────────────────
    @app.get("/api/v1/signals/{recording_id}/spectrogram", response_model=SpectrogramResponse)
    async def spectrogram(recording_id: str, n_fft: int = 512, hop_length: int = 128):
        signal = _get_signal(recording_id)
        x = signal.mono
        freqs, times, Zxx = compute_stft(x, signal.sampling_rate_hz,
                                          n_fft=n_fft, hop_length=hop_length)
        logspec = log_power_spectrogram(Zxx)
        d = spectrogram_to_dict(freqs, times, logspec, kind="log_power")
        return SpectrogramResponse(
            recording_id=recording_id,
            sampling_rate_hz=signal.sampling_rate_hz,
            frequencies_hz=d["frequencies_hz"],
            times_s=d["times_s"],
            values=d["values"],
            kind=d["kind"],
            n_fft=n_fft, hop_length=hop_length,
        )

    # ── Features ──────────────────────────────────────────────────────────────
    @app.get("/api/v1/signals/{recording_id}/features", response_model=FeaturesResponse)
    async def features(recording_id: str):
        signal = _get_signal(recording_id)
        extractor = FeatureExtractor()
        result = extractor.extract(signal)
        return FeaturesResponse(**{k: result[k] for k in FeaturesResponse.model_fields})

    # ── Autocorrelation ───────────────────────────────────────────────────────
    @app.get("/api/v1/signals/{recording_id}/autocorrelation", response_model=AutocorrelationResponse)
    async def autocorrelation(recording_id: str, max_lag_ms: float = 100.0):
        signal = _get_signal(recording_id)
        sr = signal.sampling_rate_hz
        x = signal.mono
        max_lag = int(max_lag_ms * sr / 1000)
        acf = compute_autocorrelation(x, max_lag=max_lag)
        lags = list(range(len(acf)))
        return AutocorrelationResponse(
            recording_id=recording_id,
            lags_samples=lags,
            lags_seconds=[l / sr for l in lags],
            acf_values=acf.tolist(),
            sampling_rate_hz=sr,
        )

    # ── Wavelets ──────────────────────────────────────────────────────────────
    @app.get("/api/v1/signals/{recording_id}/wavelets", response_model=WaveletResponse)
    async def wavelets(recording_id: str, wavelet: str = "db4", level: int = 5):
        signal = _get_signal(recording_id)
        result = extract_wavelet_features(signal.mono, wavelet=wavelet, level=level)
        return WaveletResponse(
            recording_id=recording_id,
            wavelet=wavelet,
            level=level,
            feature_names=list(result.keys()),
            feature_values=list(result.values()),
        )

    # ── Feature manifest ──────────────────────────────────────────────────────
    @app.get("/api/v1/features/manifest", response_model=FeatureManifestResponse)
    async def feature_manifest():
        return FeatureManifestResponse(
            feature_count=FEATURE_COUNT,
            feature_families=sorted(FEATURE_FAMILIES),
            features=[{
                "name": f.name, "family": f.family,
                "description": f.description, "unit": f.unit,
                "definition_latex": f.definition_latex,
            } for f in ALL_FEATURES],
        )

    # ── DSP Jobs ──────────────────────────────────────────────────────────────
    @app.post("/api/v1/dsp/jobs", response_model=DSPJobResponse)
    async def create_job(req: DSPJobRequest, background_tasks: BackgroundTasks):
        job_id = str(uuid.uuid4())[:8]
        _job_store[job_id] = {"status": "queued", "recording_id": req.recording_id,
                               "results": {}, "error": None}
        background_tasks.add_task(_run_job, job_id, req)
        return DSPJobResponse(job_id=job_id, status="queued",
                               recording_id=req.recording_id)

    @app.get("/api/v1/dsp/jobs/{job_id}", response_model=DSPJobResponse)
    async def get_job(job_id: str):
        if job_id not in _job_store:
            raise HTTPException(404, f"Job '{job_id}' not found.")
        j = _job_store[job_id]
        return DSPJobResponse(job_id=job_id, **j)

    def _run_job(job_id: str, req: DSPJobRequest):
        try:
            _job_store[job_id]["status"] = "running"
            signal = _signal_store.get(req.recording_id)
            if signal is None:
                raise ValueError(f"Recording '{req.recording_id}' not found.")
            results: dict[str, Any] = {}
            if "validate" in req.operations:
                r = validate_signal(signal)
                results["quality"] = {"status": r.status.value,
                                      "rms": r.rms, "peak": r.peak}
            if "features" in req.operations:
                extractor = FeatureExtractor()
                res = extractor.extract(signal)
                results["features"] = {
                    "feature_count": res["feature_count"],
                    "nan_count": res["nan_count"],
                }
            _job_store[job_id].update({"status": "completed", "results": results})
        except Exception as e:
            _job_store[job_id].update({"status": "failed", "error": str(e)})
