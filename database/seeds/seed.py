"""
Seed the database with reference data:
  - Roles (admin, operator, researcher, viewer)
  - Datasets (from the four known public sources)
  - A default organization

Run:  python -m database.seeds.seed
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from database.engine import SessionLocal
from database.models import Dataset, Organization, Role

ROLES = [
    ("admin", "Full system access, user management, model deployment"),
    ("operator", "Operational monitoring, incident management, acknowledgements"),
    ("researcher", "Dataset access, experiments, research artifacts"),
    ("viewer", "Read-only dashboards and reports"),
]

DATASETS = [
    {
        "dataset_key": "dongguan",
        "name": "Dongguan Acoustic Leakage Detection",
        "doi": "10.5281/zenodo.18631450",
        "license": "Creative Commons (see Zenodo record)",
        "publisher_recording_count": 1000,
        "local_recording_count": 1000,
        "source_url": "https://zenodo.org/record/18631450",
        "citation": "Dongguan Water Supply Network acoustic leakage dataset, Zenodo.",
        "description": "WAV recordings from noise loggers; labels: leak, no_leak, environmental_noise.",
    },
    {
        "dataset_key": "hong_kong",
        "name": "HK Water Distribution Networks",
        "doi": "10.17632/hkn8mxcjyz.1",
        "license": "CC BY 4.0 (see Mendeley Data)",
        "publisher_recording_count": 160,
        "local_recording_count": 140,
        "source_url": "https://data.mendeley.com/datasets/hkn8mxcjyz/1",
        "citation": "Hong Kong water distribution network acoustic dataset, Mendeley Data.",
        "description": "Hydrophone and noise-logger WAVs; metal/non-metal pipe; leak/no-leak.",
    },
    {
        "dataset_key": "experimental_testbed",
        "name": "Experimental Testbed Water Network",
        "doi": "10.17632/xw44wv2g88.2",
        "license": "CC BY 4.0 (see Mendeley Data)",
        "publisher_recording_count": 122,
        "local_recording_count": 0,
        "source_url": "https://data.mendeley.com/datasets/xw44wv2g88/2",
        "citation": "Leak simulations in an experimental testbed water network, Mendeley Data.",
        "description": "RAW PCM_32 8000 Hz mono; labels: CC, GL, LC, OL, NL.",
    },
]


def seed():
    db = SessionLocal()
    try:
        # Roles
        for name, desc in ROLES:
            if not db.query(Role).filter(Role.name == name).first():
                db.add(Role(name=name, description=desc))
                print(f"  + role: {name}")

        # Default org
        if not db.query(Organization).filter(Organization.slug == "ds2-primary").first():
            db.add(Organization(name="Digital Stethoscope Primary", slug="ds2-primary"))
            print("  + organization: ds2-primary")

        # Datasets
        for d in DATASETS:
            if not db.query(Dataset).filter(Dataset.dataset_key == d["dataset_key"]).first():
                db.add(Dataset(**d))
                print(f"  + dataset: {d['dataset_key']}")

        db.commit()

        # Register ML models from local artifacts
        try:
            from services.inference.severity import ensure_models_registered
            model_map = ensure_models_registered(db)
            print(f"  + registered ML models: {list(model_map.keys())}")
        except Exception as exc:
            print(f"  ! skipped ML model registration: {exc}")

        # Bootstrap starter pipeline network if none exists
        from database.models import Pipeline
        if db.query(Pipeline).count() == 0:
            from services.api.routers.devices_router import bootstrap_default_network
            res = bootstrap_default_network(db)
            print(f"  + bootstrapped pipeline network: {res}")

        print("\nSeed complete.")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
