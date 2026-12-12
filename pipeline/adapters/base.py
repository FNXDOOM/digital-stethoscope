"""Abstract base class for all dataset adapters."""

from __future__ import annotations

import hashlib
import logging
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Iterator, Tuple

import numpy as np

from pipeline.models import ParseError, RecordingRecord

logger = logging.getLogger(__name__)

# Formats this pipeline supports
SUPPORTED_EXTENSIONS = {".wav", ".flac", ".csv", ".xlsx", ".txt", ".raw"}


class BaseAdapter(ABC):
    """
    Every dataset adapter implements this interface.

    - `discover` yields RecordingRecord objects by walking the dataset root.
    - Files that cannot be parsed yield a ParseError instead (never silently skipped).
    - `read_signal` returns (samples: np.ndarray, sampling_rate_hz: int).
    """

    dataset_id: str
    dataset_version: str
    source_doi: str
    license: str

    def __init__(self, root: Path):
        self.root = Path(root)
        if not self.root.exists():
            raise FileNotFoundError(f"Dataset root not found: {self.root}")

    @abstractmethod
    def discover(self) -> Iterator[RecordingRecord | ParseError]:
        """
        Walk the dataset root and yield one RecordingRecord per file.
        Yield ParseError for files that cannot be parsed or decoded.
        Never raise unhandled exceptions from this method.
        """
        ...

    @abstractmethod
    def read_signal(self, path: Path) -> Tuple[np.ndarray, int]:
        """
        Decode the audio/signal file at `path`.
        Returns (signal_array, sampling_rate_hz).
        Raises ValueError for unsupported formats.
        """
        ...

    def iter_files(self, extensions: set[str] | None = None) -> Iterator[Path]:
        """Walk self.root and yield all files with matching extensions."""
        exts = extensions or SUPPORTED_EXTENSIONS
        for p in sorted(self.root.rglob("*")):
            if p.is_file():
                if p.suffix.lower() in exts:
                    yield p
                elif p.suffix.lower() not in SUPPORTED_EXTENSIONS:
                    logger.warning("Unsupported format skipped: %s", p)

    @staticmethod
    def sha256(path: Path) -> str:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                h.update(chunk)
        return h.hexdigest()

    @staticmethod
    def make_recording_id(dataset_id: str, sha256_hex: str) -> str:
        return f"{dataset_id}_{sha256_hex[:12]}"
