"""Growth engine check on the Jeneponto posyandu records (thesis Section 4.7 and Appendix C, Table C.1).

Recomputes every child's height-for-age z-score (HAZ) with the app's WHO engine (backend/app/ai/growth.py: the WHO 2006
LMS values, interpolated between months) and compares it with the HAZ the posyandu software stored in the file.
The file gives age only in completed months, so it is scored twice: with the whole months as given, and with the
mid-month age (months + 0.5), the average true age of a child recorded at that month count. The z-scores are not
rounded, as in the thesis (the app rounds them to 2 decimals for display).

Data: "Overall Data.xlsx" from "Dataset Stunting and Nutritional Status of Toddler" (Jeneponto Regency, version 4,
CC BY 4.0). It is not in this repository; download it and pass its path.

Usage: python ml/engine_check.py "Overall Data.xlsx" [--json out.json]
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.ai.growth import _lms  # noqa: E402  (the app's WHO tables and interpolation)


def haz(sex: str, age_months: float, height_cm: float) -> float:
    """WHO HAZ without rounding. Length tables below 24 months, height tables from 24; no lying/standing correction,
    because the file does not say how the child was measured."""
    a = min(age_months, 60.0)
    l, m, s = _lms("lfa" if a < 24 else "hfa", sex, a)
    return math.log(height_cm / m) / s if l == 0 else ((height_cm / m) ** l - 1) / (l * s)


def category(z):  # Table 4.6: severely stunted, stunted, normal, tall
    return np.select([z < -3, z < -2, z <= 3], [0, 1, 2], 3)


def level(z):  # Section 4.5.3: high below -2, medium -2 to below -1, low from -1
    return np.select([z < -2, z < -1], [2, 1], 0)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("xlsx")
    ap.add_argument("--json", help="also write the summary and per-record z-scores to this file")
    a = ap.parse_args()

    df = pd.read_excel(a.xlsx)
    df["ref"] = pd.to_numeric(df["Z-Score H/A"], errors="coerce")
    df["age"] = pd.to_numeric(df["Age (Month)"], errors="coerce")
    d = df.dropna(subset=["age", "ref", "Height"])
    print(f"Records: {len(df):,}; scored: {len(d):,} ({df['age'].isna().sum()} without age, "
          f"{df['ref'].isna().sum()} without a recorded HAZ)")
    sex = d["Gender"].map({"M": "male", "F": "female"}).to_numpy()
    ref, age, height = d["ref"].to_numpy(), d["age"].to_numpy(), d["Height"].to_numpy(float)

    out = {"records": len(df), "scored": len(d)}
    rows = [("Correlation with the recorded HAZ (r)", "r", "{:.3f}"), ("Mean difference, engine minus recorded (SD)", "mean_diff", "{:+.2f}"),
            ("Mean absolute difference (SD)", "mad", "{:.2f}"), ("Within +/-0.1 SD", "w01", "{:.1%}"), ("Within +/-0.2 SD", "w02", "{:.1%}"),
            ("Within +/-0.5 SD", "w05", "{:.1%}"), ("Same height-for-age category (Table 4.6)", "same_cat", "{:.1%}"),
            ("Same risk level (Section 4.5.3)", "same_level", "{:.1%}"), (f"Stunting prevalence (recorded: {(ref < -2).mean():.1%})", "prev", "{:.1%}"),
            ("Mean absolute difference, age 0-11 months (SD)", "mad_0_11", "{:.2f}"), ("Mean absolute difference, age 48-60 months (SD)", "mad_48_60", "{:.2f}")]
    for name, offset in (("whole_months", 0.0), ("mid_month", 0.5)):
        e = np.array([haz(s, x + offset, h) for s, x, h in zip(sex, age, height)])
        diff = e - ref
        out[name] = {"r": float(np.corrcoef(e, ref)[0, 1]), "mean_diff": float(diff.mean()), "mad": float(np.abs(diff).mean()),
                     "w01": float((np.abs(diff) <= 0.1).mean()), "w02": float((np.abs(diff) <= 0.2).mean()),
                     "w05": float((np.abs(diff) <= 0.5).mean()), "same_cat": float((category(e) == category(ref)).mean()),
                     "same_level": float((level(e) == level(ref)).mean()), "prev": float((e < -2).mean()),
                     "mad_0_11": float(np.abs(diff[age < 12]).mean()), "mad_48_60": float(np.abs(diff[age >= 48]).mean())}
        out[name + "_haz"] = e.round(4).tolist()
    print(f"\n| Measure | Whole months as given | Mid-month age |\n|---|---|---|")
    for label, k, fmt in rows:
        print(f"| {label} | {fmt.format(out['whole_months'][k])} | {fmt.format(out['mid_month'][k])} |")
    if a.json:
        out.update(recorded_haz=ref.tolist(), age_months=age.tolist())
        Path(a.json).write_text(json.dumps(out))


if __name__ == "__main__":
    main()
