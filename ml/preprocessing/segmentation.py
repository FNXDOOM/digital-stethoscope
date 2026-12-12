"""
Signal segmentation into fixed-length windows.

Every segment retains full provenance so dataset splitting
can be performed safely at the group level.
"""
from __future__ import annotations
import uuid
from typing import Iterator, Literal
import numpy as np
from scipy.signal.windows import hann, hamming
from ml.signal_model import AcousticSignal, CanonicalLabel, SignalSegment

WindowType = Literal["rectangular", "hann", "hamming"]


def segment_signal(
    signal: AcousticSignal,
    *,
    window_duration_s: float,
    overlap_fraction: float = 0.0,
    window_function: WindowType = "hann",
    drop_last_incomplete: bool = True,
) -> list[SignalSegment]:
    """
    Segment a signal into overlapping windows.

    Parameters
    ----------
    window_duration_s : float   Window length in seconds.
    overlap_fraction : float    Overlap in [0, 1). 0 = no overlap.
    window_function : str       Windowing function applied to samples.
    drop_last_incomplete : bool If True, discard the final short window.

    Returns
    -------
    list[SignalSegment]
        All segments share the source recording's group_id and
        recording_session_id for safe dataset splitting.
    """
    if not (0.0 <= overlap_fraction < 1.0):
        raise ValueError(f"overlap_fraction must be in [0, 1), got {overlap_fraction}")

    sr = signal.sampling_rate_hz
    win_samples = int(round(window_duration_s * sr))
    if win_samples <= 0:
        raise ValueError(
            f"window_duration_s={window_duration_s}s gives {win_samples} samples "
            f"at {sr} Hz — too short."
        )

    hop_samples = max(1, int(round(win_samples * (1.0 - overlap_fraction))))
    mono = signal.mono if signal.samples.ndim == 2 else signal.samples
    n = len(mono)

    # Build window weights
    if window_function == "rectangular":
        win_weights = np.ones(win_samples, dtype=np.float64)
    elif window_function == "hann":
        win_weights = hann(win_samples, sym=False).astype(np.float64)
    elif window_function == "hamming":
        win_weights = hamming(win_samples, sym=False).astype(np.float64)
    else:
        raise ValueError(f"Unknown window_function: {window_function!r}")

    segments: list[SignalSegment] = []
    start = 0
    while start + win_samples <= n:
        end = start + win_samples
        chunk = (mono[start:end] * win_weights).astype(np.float64)
        seg_id = f"{signal.recording_id}_seg{len(segments):05d}"
        seg = SignalSegment(
            segment_id=seg_id,
            original_recording_id=signal.recording_id,
            recording_session_id=signal.recording_session_id,
            group_id=signal.group_id or signal.recording_id,
            samples=chunk,
            sampling_rate_hz=sr,
            start_sample=start,
            end_sample=end,
            start_time_seconds=start / sr,
            end_time_seconds=end / sr,
            window_function=window_function,
            canonical_label=signal.canonical_label,
            source_provenance=signal.source_provenance,
        )
        segments.append(seg)
        start += hop_samples

    # Handle tail
    if not drop_last_incomplete and start < n:
        tail = mono[start:]
        padded = np.zeros(win_samples, dtype=np.float64)
        padded[:len(tail)] = tail * win_weights[:len(tail)]
        seg = SignalSegment(
            segment_id=f"{signal.recording_id}_seg{len(segments):05d}_padded",
            original_recording_id=signal.recording_id,
            recording_session_id=signal.recording_session_id,
            group_id=signal.group_id or signal.recording_id,
            samples=padded,
            sampling_rate_hz=sr,
            start_sample=start,
            end_sample=n,
            start_time_seconds=start / sr,
            end_time_seconds=n / sr,
            window_function=window_function,
            canonical_label=signal.canonical_label,
            source_provenance=(signal.source_provenance or "") + "|zero-padded",
        )
        segments.append(seg)

    return segments
