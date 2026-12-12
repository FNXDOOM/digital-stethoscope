"""Spectrogram visualization — log-power spectrogram heatmap."""
from __future__ import annotations
from pathlib import Path
import numpy as np

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    _MPL = True
except ImportError:
    _MPL = False

from ml.features.time_frequency import compute_stft, log_power_spectrogram


def plot_spectrogram(
    x: np.ndarray,
    sr: int,
    out_path: str | Path,
    *,
    title: str = "Log-Power Spectrogram",
    n_fft: int = 512,
    hop_length: int = 128,
    source_recording_id: str = "unknown",
) -> None:
    if not _MPL:
        raise ImportError("matplotlib required.")

    freqs, times, Zxx = compute_stft(x, sr, n_fft=n_fft, hop_length=hop_length)
    logspec = log_power_spectrogram(Zxx)

    fig, ax = plt.subplots(figsize=(12, 4))
    im = ax.pcolormesh(times, freqs, logspec,
                       shading="auto", cmap="inferno", rasterized=True)
    fig.colorbar(im, ax=ax, label="dB (re 1)")
    ax.set_xlabel("Time (s)", fontsize=11)
    ax.set_ylabel("Frequency (Hz)", fontsize=11)
    ax.set_title(f"{title}\nSource: {source_recording_id}", fontsize=11)

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    for fmt in ("svg", "pdf", "png"):
        fig.savefig(out_path.with_suffix(f".{fmt}"),
                    dpi=300, bbox_inches="tight")
    plt.close(fig)
