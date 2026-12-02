"""Step 1 of the WHO Anthro check (thesis Section 4.7, "the planned comparison with WHO Anthro still stands").

    python ml/anthro_grid.py --out ml/out-anthro

Makes 5,000 SYNTHETIC children (random sex, age in days 0-1856, height and weight between -4 and +4 SD) and scores
them with the app's engine (backend/app/ai/growth.py). Then run ml/anthro_check.R, which scores the same children with
WHO's own R package `anthro`, and ml/anthro_compare.py to compare. No real child data are used.
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
from app.ai.growth import DAYS_PER_MONTH, _lms, _value_at, compute_z_scores  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--out", type=Path, default=ROOT / "ml/out-anthro")
ap.add_argument("--n", type=int, default=5000)
a = ap.parse_args()
a.out.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(42)
rows = []
for _ in range(a.n):
    sex = rng.choice(["male", "female"])
    days = int(rng.integers(0, 1857))
    months = days / DAYS_PER_MONTH
    key = "lfa" if months < 24 else "hfa"
    h = round(_value_at(*_lms(key, sex, min(months, 60)), rng.uniform(-4, 4)), 1)
    w = round(_value_at(*_lms("wfa", sex, min(months, 60)), rng.uniform(-4, 4)), 2)
    pos = "lying" if months < 24 else "standing"
    z = compute_z_scores(sex, months, w, h, pos)
    rows.append({"sex": sex, "age_days": days, "age_months": round(months, 4), "height_cm": h, "weight_kg": w,
                 "measure": "l" if pos == "lying" else "h", "app_haz": z.haz, "app_waz": z.waz, "app_whz": z.whz})
pd.DataFrame(rows).to_csv(a.out / "grid.csv", index=False)
print(f"wrote {a.out / 'grid.csv'} ({len(rows)} synthetic children)")
