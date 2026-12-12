"""Waveform comparison visualization."""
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


def plot_waveform_comparison(
    signals: list,   # list of (label, np.ndarray, sr)
    out_path: str | Path,
    *,
    title: str = "Waveform Comparison",
) -> None:
    if not _MPL:
        raise ImportError("matplotlib required.")

    n = len(signals)
    fig, axes = plt.subplots(n, 1, figsize=(12, 2.5 * n), sharex=False)
    if n == 1:
        axes = [axes]

    colors = ["#22D3EE", "#EF4444", "#10B981", "#F59E0B"]
    for i, (label, x, sr) in enumerate(signals):
        t = np.arange(len(x)) / sr
        axes[i].plot(t, x, color=colors[i % len(colors)], linewidth=0.6, alpha=0.9)
        axes[i].set_ylabel(label, fontsize=9)
        axes[i].grid(True, alpha=0.25, linestyle="--")
        axes[i].set_xlim([t[0], t[-1]])

    axes[-1].set_xlabel("Time (s)", fontsize=11)
    fig.suptitle(title, fontsize=12)
    fig.tight_layout()

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    for fmt in ("svg", "pdf", "png"):
        fig.savefig(out_path.with_suffix(f".{fmt}"),
                    dpi=300, bbox_inches="tight")
    plt.close(fig)
