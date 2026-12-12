"""
Shared pytest fixtures for pipeline tests.
All fixtures use synthetic data only — never real dataset files.
"""

from __future__ import annotations

import io
import json
import struct
import tempfile
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf


# ---------------------------------------------------------------------------
# Synthetic WAV helpers
# ---------------------------------------------------------------------------

def _make_wav_bytes(
    signal: np.ndarray,
    sr: int,
    subtype: str = "PCM_16",
) -> bytes:
    buf = io.BytesIO()
    sf.write(buf, signal, sr, subtype=subtype, format="WAV")
    buf.seek(0)
    return buf.read()


def _make_pcm32_raw_bytes(signal: np.ndarray) -> bytes:
    """Produce a PCM_32 little-endian raw binary blob (no WAV header)."""
    return struct.pack(f"<{len(signal)}i", *[int(x * (2**31 - 1)) for x in np.clip(signal, -1, 1)])


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def synthetic_sine():
    """1-second 440 Hz sine at 8000 Hz."""
    sr = 8000
    t = np.linspace(0, 1, sr, endpoint=False)
    return np.sin(2 * np.pi * 440 * t), sr


@pytest.fixture
def tmp_dir():
    with tempfile.TemporaryDirectory() as d:
        yield Path(d)


@pytest.fixture
def dongguan_dataset(tmp_dir, synthetic_sine):
    """
    Minimal synthetic Dongguan dataset layout.
    Creates 2 leak + 2 no_leak + 1 env_noise WAV files.
    """
    signal, sr = synthetic_sine
    wav_bytes = _make_wav_bytes(signal, sr)

    root = tmp_dir / "dongguan"
    for label in ("leak", "no_leak"):
        d = root / label
        d.mkdir(parents=True)
        for i in range(2):
            # Pattern: {material}-{region}-{device}_{index}-{window}.wav
            fname = f"ductile iron-NA-noise logger_{i}-0.wav"
            (d / fname).write_bytes(wav_bytes)

    env_dir = root / "environmental_noise"
    env_dir.mkdir(parents=True)
    (env_dir / "dog_1-NA-noise logger_0-1.wav").write_bytes(wav_bytes)

    return root


@pytest.fixture
def hong_kong_dataset(tmp_dir, synthetic_sine):
    signal, sr = synthetic_sine
    wav_bytes = _make_wav_bytes(signal, sr)
    root = tmp_dir / "hong_kong"

    for modality, label_dirs in [
        ("hydrophones", ["Leak", "No-Leak"]),
        ("noise_loggers", ["Leak-Metal", "NoLeak-Metal"]),
    ]:
        for label_dir in label_dirs:
            d = root / modality / label_dir
            d.mkdir(parents=True)
            (d / "1.1.01.0330.wav").write_bytes(wav_bytes)

    return root


@pytest.fixture
def experimental_testbed_dataset(tmp_dir, synthetic_sine):
    signal, sr = synthetic_sine
    raw_bytes = _make_pcm32_raw_bytes(signal)
    root = tmp_dir / "experimental_testbed"

    for modality in ("hydrophones",):
        for label in ("NL", "LC"):
            d = root / modality / label
            d.mkdir(parents=True)
            (d / f"001_{label}.raw").write_bytes(raw_bytes)

    return root


@pytest.fixture
def piezobench_dataset(tmp_dir, synthetic_sine):
    signal, sr = synthetic_sine
    wav_bytes = _make_wav_bytes(signal, sr)
    root = tmp_dir / "ds_piezobench"
    root.mkdir(parents=True)

    fname_stem = "session001_rec01"
    (root / f"{fname_stem}.wav").write_bytes(wav_bytes)
    meta = {
        "sampling_rate_hz": sr,
        "sensor_id": "PIEZO_A1",
        "session_id": "session001",
        "original_label": "no_leak",
        "pipe_material": "ductile_iron",
        "pressure_mpa": 0.3,
    }
    (root / f"{fname_stem}.meta.json").write_text(json.dumps(meta), encoding="utf-8")
    return root
