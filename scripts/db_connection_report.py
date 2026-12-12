"""Generate database_connection_report.json — credentials-free."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, ".")

from sqlalchemy import inspect
from database.engine import check_connectivity, engine


def main():
    ok = check_connectivity()
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "connected": ok,
        "provider": "Supabase PostgreSQL (session pooler, ap-northeast-1)",
        "credentials": "REDACTED — see .env (never committed)",
        "tables": {},
    }
    if ok:
        insp = inspect(engine)
        names = sorted(insp.get_table_names())
        for t in names:
            cols = [c["name"] for c in insp.get_columns(t)]
            idx = [i["name"] for i in insp.get_indexes(t)]
            fks = list({c["name"] for c in insp.get_foreign_key_columns(t)}) if hasattr(insp, "get_foreign_key_columns") else []
            report["tables"][t] = {"columns": len(cols), "indexes": idx}
        report["table_count"] = len([t for t in names if t != "alembic_version"])
        report["expected_32_tables_present"] = report["table_count"] >= 32

    out = Path("research/publication_evidence/database_connection_report.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print(f"connected={ok} tables={report.get('table_count')}")
    print(f"Saved: {out}")


if __name__ == "__main__":
    main()
