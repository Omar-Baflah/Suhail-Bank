"""Profile the raw values and require validation before publishing statistics."""

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "plugin"))
from bank.data import COLUMNS, DATE, MONEY, NUMERIC, categories, load


def report():
    audit = {}
    for name, columns in COLUMNS.items():
        validated = load(name)
        frame = pd.read_csv(
            ROOT / "data" / (name + ".csv"),
            dtype=str,
            keep_default_na=False,
            encoding="utf-8-sig",
        )
        fields = {}
        for col in columns:
            s = frame[col]
            kind = (
                "decimal"
                if col in MONEY
                else "integer"
                if col in NUMERIC
                else "date"
                if "_date" in col
                else "text"
            )
            stats = {
                "type": kind,
                "empty": int(s.eq("").sum()),
                "distinct": int(s.nunique()),
            }
            if col in categories(name):
                stats["counts"] = s.value_counts().to_dict()
            if kind != "text":
                vals = s[s != ""]
                if col in NUMERIC:
                    vals = pd.to_numeric(vals)
                stats.update(min=str(vals.min()), max=str(vals.max()))
            fields[col] = stats
        audit[name] = {
            "rows": len(frame),
            "duplicates": int(frame[columns[0]].duplicated().sum()),
            "coverage": fields[DATE[name]],
            "regions": validated.region.value_counts().to_dict(),
            "columns": fields,
        }
        if name == "financing":
            audit[name]["outstanding_above_principal"] = int(
                (validated.outstanding_sar > validated.principal_sar).sum()
            )
        if name == "complaints":
            audit[name]["missing_closed_date_by_status"] = (
                frame.loc[frame.closed_date == "", "status"].value_counts().to_dict()
            )
        if name == "transactions":
            audit[name]["declined_with_fraud_flag"] = int(
                ((frame.is_fraud == "1") & (frame.status == "DECLINED")).sum()
            )
    return audit


if __name__ == "__main__":
    out = ROOT / "docs" / "data.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(report(), ensure_ascii=False, indent=2) + "\n", "utf8")
