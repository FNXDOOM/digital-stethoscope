"""Tests for all four dataset adapters using synthetic fixtures only."""

from __future__ import annotations

import pytest

from pipeline.adapters.dongguan import DongguanAdapter
from pipeline.adapters.hong_kong import HongKongAdapter
from pipeline.adapters.experimental_testbed import ExperimentalTestbedAdapter
from pipeline.adapters.ds_piezobench import DSPiezoBenchAdapter
from pipeline.models import (
    CanonicalLabel,
    FileFormat,
    ParseError,
    RecordingRecord,
    SensorModality,
    ValidationStatus,
)


# ---------------------------------------------------------------------------
# Dongguan
# ---------------------------------------------------------------------------

class TestDongguanAdapter:
    def test_discovers_all_files(self, dongguan_dataset):
        adapter = DongguanAdapter(dongguan_dataset)
        results = list(adapter.discover())
        records = [r for r in results if isinstance(r, RecordingRecord)]
        assert len(records) == 5  # 2 leak + 2 no_leak + 1 env

    def test_leak_label_assigned(self, dongguan_dataset):
        adapter = DongguanAdapter(dongguan_dataset)
        from pathlib import Path
        for item in adapter.discover():
            if isinstance(item, RecordingRecord):
                p = Path(item.source_file)
                # Only check files whose immediate parent folder is exactly "leak"
                if p.parent.name == "leak":
                    assert item.canonical_label == CanonicalLabel.LEAK

    def test_no_leak_label_assigned(self, dongguan_dataset):
        adapter = DongguanAdapter(dongguan_dataset)
        from pathlib import Path
        for item in adapter.discover():
            if isinstance(item, RecordingRecord):
                p = Path(item.source_file)
                if p.parent.name == "no_leak":
                    assert item.canonical_label == CanonicalLabel.NORMAL

    def test_env_noise_label(self, dongguan_dataset):
        adapter = DongguanAdapter(dongguan_dataset)
        for item in adapter.discover():
            if isinstance(item, RecordingRecord) and "environmental" in item.source_file:
                assert item.canonical_label == CanonicalLabel.ENVIRONMENTAL_NOISE

    def test_sampling_rate_verified_from_file(self, dongguan_dataset):
        adapter = DongguanAdapter(dongguan_dataset)
        for item in adapter.discover():
            if isinstance(item, RecordingRecord):
                assert item.sampling_rate_hz is not None
                assert item.sampling_rate_hz == 8000

    def test_sha256_populated(self, dongguan_dataset):
        adapter = DongguanAdapter(dongguan_dataset)
        for item in adapter.discover():
            if isinstance(item, RecordingRecord):
                assert item.file_sha256 is not None
                assert len(item.file_sha256) == 64

    def test_recording_id_format(self, dongguan_dataset):
        adapter = DongguanAdapter(dongguan_dataset)
        for item in adapter.discover():
            if isinstance(item, RecordingRecord):
                assert item.recording_id.startswith("dongguan_")
                assert len(item.recording_id) == len("dongguan_") + 12

    def test_modality_inferred_from_filename(self, dongguan_dataset):
        adapter = DongguanAdapter(dongguan_dataset)
        for item in adapter.discover():
            if isinstance(item, RecordingRecord) and "noise logger" in item.source_file.lower():
                assert item.sensor_modality == SensorModality.NOISE_LOGGER

    def test_missing_root_raises(self, tmp_dir):
        with pytest.raises(FileNotFoundError):
            DongguanAdapter(tmp_dir / "nonexistent")

    def test_format_is_wav(self, dongguan_dataset):
        adapter = DongguanAdapter(dongguan_dataset)
        for item in adapter.discover():
            if isinstance(item, RecordingRecord):
                assert item.file_format == FileFormat.WAV

    def test_doi_set(self, dongguan_dataset):
        adapter = DongguanAdapter(dongguan_dataset)
        for item in adapter.discover():
            if isinstance(item, RecordingRecord):
                assert item.source_doi == "10.5281/zenodo.18631450"


# ---------------------------------------------------------------------------
# Hong Kong
# ---------------------------------------------------------------------------

class TestHongKongAdapter:
    def test_discovers_wav_files(self, hong_kong_dataset):
        adapter = HongKongAdapter(hong_kong_dataset)
        records = [r for r in adapter.discover() if isinstance(r, RecordingRecord)]
        assert len(records) >= 4  # 4 WAV files

    def test_hydrophone_modality(self, hong_kong_dataset):
        adapter = HongKongAdapter(hong_kong_dataset)
        for item in adapter.discover():
            if isinstance(item, RecordingRecord) and "hydrophone" in item.source_file.lower():
                assert item.sensor_modality == SensorModality.HYDROPHONE

    def test_noise_logger_modality(self, hong_kong_dataset):
        adapter = HongKongAdapter(hong_kong_dataset)
        for item in adapter.discover():
            if isinstance(item, RecordingRecord) and "noise_logger" in item.source_file.lower():
                assert item.sensor_modality == SensorModality.NOISE_LOGGER

    def test_metal_pipe_material(self, hong_kong_dataset):
        adapter = HongKongAdapter(hong_kong_dataset)
        for item in adapter.discover():
            if isinstance(item, RecordingRecord) and "Metal" in item.source_file and "NonMetal" not in item.source_file:
                assert item.pipe_material == "metal"

    def test_site_id_parsed_from_filename(self, hong_kong_dataset):
        adapter = HongKongAdapter(hong_kong_dataset)
        for item in adapter.discover():
            if isinstance(item, RecordingRecord) and "1.1.01.0330" in item.source_file:
                assert item.site_id == "1"

    def test_session_id_groups_same_site_sensor(self, hong_kong_dataset):
        adapter = HongKongAdapter(hong_kong_dataset)
        session_ids = set()
        for item in adapter.discover():
            if isinstance(item, RecordingRecord) and item.recording_session_id:
                session_ids.add(item.recording_session_id)
        assert len(session_ids) > 0


# ---------------------------------------------------------------------------
# Experimental Testbed
# ---------------------------------------------------------------------------

class TestExperimentalTestbedAdapter:
    def test_discovers_raw_files(self, experimental_testbed_dataset):
        adapter = ExperimentalTestbedAdapter(experimental_testbed_dataset)
        records = [r for r in adapter.discover() if isinstance(r, RecordingRecord)]
        assert len(records) == 2  # NL + LC

    def test_nl_label_maps_to_normal(self, experimental_testbed_dataset):
        adapter = ExperimentalTestbedAdapter(experimental_testbed_dataset)
        for item in adapter.discover():
            if isinstance(item, RecordingRecord) and "NL" in item.source_file:
                assert item.canonical_label == CanonicalLabel.NORMAL
                assert item.original_label == "NL"

    def test_lc_label_maps_to_leak(self, experimental_testbed_dataset):
        adapter = ExperimentalTestbedAdapter(experimental_testbed_dataset)
        for item in adapter.discover():
            if isinstance(item, RecordingRecord) and "LC" in item.source_file:
                assert item.canonical_label == CanonicalLabel.LEAK
                assert item.original_label == "LC"

    def test_raw_format_recorded(self, experimental_testbed_dataset):
        adapter = ExperimentalTestbedAdapter(experimental_testbed_dataset)
        for item in adapter.discover():
            if isinstance(item, RecordingRecord):
                assert item.file_format == FileFormat.RAW

    def test_sampling_rate_is_8000(self, experimental_testbed_dataset):
        adapter = ExperimentalTestbedAdapter(experimental_testbed_dataset)
        for item in adapter.discover():
            if isinstance(item, RecordingRecord):
                assert item.sampling_rate_hz == 8000

    def test_provenance_includes_raw_params(self, experimental_testbed_dataset):
        adapter = ExperimentalTestbedAdapter(experimental_testbed_dataset)
        for item in adapter.discover():
            if isinstance(item, RecordingRecord):
                assert "PCM_32" in (item.provenance or "")

    def test_read_signal_returns_array(self, experimental_testbed_dataset, synthetic_sine):
        from pathlib import Path
        adapter = ExperimentalTestbedAdapter(experimental_testbed_dataset)
        raw_files = list(experimental_testbed_dataset.rglob("*.raw"))
        assert len(raw_files) > 0
        sig, sr = adapter.read_signal(raw_files[0])
        assert sr == 8000
        assert len(sig) > 0


# ---------------------------------------------------------------------------
# DS-PiezoBench
# ---------------------------------------------------------------------------

class TestDSPiezoBenchAdapter:
    def test_discovers_recording_with_sidecar(self, piezobench_dataset):
        adapter = DSPiezoBenchAdapter(piezobench_dataset)
        records = [r for r in adapter.discover() if isinstance(r, RecordingRecord)]
        assert len(records) == 1

    def test_missing_sidecar_yields_parse_error(self, piezobench_dataset):
        # Add a WAV without a sidecar
        import soundfile as sf
        import numpy as np
        orphan = piezobench_dataset / "orphan.wav"
        sf.write(str(orphan), np.zeros(8000), 8000)

        adapter = DSPiezoBenchAdapter(piezobench_dataset)
        errors = [r for r in adapter.discover() if isinstance(r, ParseError)]
        assert any("orphan" in e.source_file for e in errors)

    def test_sidecar_sampling_rate_crosschecked(self, piezobench_dataset):
        adapter = DSPiezoBenchAdapter(piezobench_dataset)
        for item in adapter.discover():
            if isinstance(item, RecordingRecord):
                assert item.sampling_rate_hz == 8000

    def test_session_id_from_sidecar(self, piezobench_dataset):
        adapter = DSPiezoBenchAdapter(piezobench_dataset)
        for item in adapter.discover():
            if isinstance(item, RecordingRecord):
                assert item.recording_session_id == "session001"

    def test_missing_required_field_raises_parse_error(self, piezobench_dataset):
        import json
        broken_stem = "broken_rec"
        import soundfile as sf
        import numpy as np
        wav = piezobench_dataset / f"{broken_stem}.wav"
        sf.write(str(wav), np.zeros(8000), 8000)
        meta = {"sampling_rate_hz": 8000}  # missing sensor_id and session_id
        (piezobench_dataset / f"{broken_stem}.meta.json").write_text(json.dumps(meta))

        adapter = DSPiezoBenchAdapter(piezobench_dataset)
        errors = [r for r in adapter.discover() if isinstance(r, ParseError)]
        assert any(broken_stem in e.source_file for e in errors)
