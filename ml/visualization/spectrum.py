"""
Publication-quality spectrum and PSD visualization.
Generates SVG, PDF, and PNG from actual recordings.
Never fabricates signal data.
"""
from __future__ import annotations
from pathlib import Path
import numpy as np

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.ticker as ticker
    _MPL = True
except ImportError:
    _MPL = False

from ml.features.frequency_domain import compute_fft
from ml.features.power_spectral_density import compute_welch_psd


def plot_spectrum_comparison(
    signals: list,          # list of (label, np.ndarray, sr)
    out_path: str | Path,
    *,
    title: str = "FFT Spectrum Comparison",
    n_fft: int | None = None,
    ylog: bool = False,
) -> None:
    if not _MPL:
        raise ImportError("matplotlib is required for visualization.")

    fig, ax = plt.subplots(figsize=(10, 4))
    colors = ["#22D3EE", "#EF4444", "#10B981", "#F59E0B"]

    for i, (label, x, sr) in enumerate(signals):
        freqs, mags = compute_fft(x, sr, n_fft=n_fft)
        ax.plot(freqs, mags, color=colors[i % len(colors)],
                linewidth=1.0, label=label, alpha=0.85)

    ax.set_xlabel("Frequency (Hz)", fontsize=11)
    ax.set_ylabel("Amplitude (linear)", fontsize=11)
    ax.set_title(title, fontsize=12)
    ax.legend(fontsize=9)
    ax.grid(True, alpha=0.3, linestyle="--")
    if ylog:
        ax.set_yscale("log")

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    for fmt in ("svg", "pdf", "png"):
        fig.savefig(out_path.with_suffix(f".{fmt}"),
                    dpi=300, bbox_inches="tight")
    plt.close(fig)


def plot_psd_comparison(
    signals: list,
    out_path: str | Path,
    *,
    title: str = "Welch PSD Comparison",
    nperseg: int = 256,
) -> None:
    if not _MPL:
        raise ImportError("matplotlib required.")

    fig, ax = plt.subplots(figsize=(10, 4))
    colors = ["#22D3EE", "#EF4444", "#10B981", "#F59E0B"]

    for i, (label, x, sr) in enumerate(signals):
        freqs, psd = compute_welch_psd(x, sr, nperseg=nperseg)
        ax.semilogy(freqs, psd, color=colors[i % len(colors)],
                    linewidth=1.0, label=label, alpha=0.85)

    ax.set_xlabel("Frequency (Hz)", fontsize=11)
    ax.set_ylabel("PSD (units²/Hz)", fontsize=11)
    ax.set_title(title, fontsize=12)
    ax.legend(fontsize=9)
    ax.grid(True, alpha=0.3, linestyle="--", which="both")

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    for fmt in ("svg", "pdf", "png"):
        fig.savefig(out_path.with_suffix(f".{fmt}"),
                    dpi=300, bbox_inches="tight")
    plt.close(fig)
