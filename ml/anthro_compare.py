"""Step 3 of the WHO Anthro check: compare the app's z-scores with WHO Anthro's.

    python ml/anthro_compare.py --dir ml/out-anthro

Reports, for HAZ, WAZ and WHZ: correlation, mean and largest absolute difference, share within 0.05 SD, and agreement
on the -2 SD and -3 SD categories. The app interpolates the WHO monthly LMS tables while WHO Anthro uses daily tables,
so differences of a few hundredths of an SD are expected; what matters is category agreement.
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

ap = argparse.ArgumentParser()
ap.add_argument("--dir", type=Path, default=Path("ml/out-anthro"))
a = ap.parse_args()
d = pd.read_csv(a.dir / "grid_who.csv")
lines = ["# App engine vs WHO Anthro (R package anthro), synthetic children", "",
         "| Indicator | n | r | Mean abs. diff (SD) | Max abs. diff (SD) | Within 0.05 SD | Same category (-3/-2 SD) |",
         "|---|---|---|---|---|---|---|"]
for ind in ("haz", "waz", "whz"):
    x = d[[f"app_{ind}", f"who_{ind}"]].dropna()
    x = x[(x[f"who_{ind}"].abs() <= 6)]
    diff = (x[f"app_{ind}"] - x[f"who_{ind}"]).abs()
    cat = lambda v: np.digitize(v, [-3, -2])  # noqa: E731
    same = (cat(x[f"app_{ind}"]) == cat(x[f"who_{ind}"])).mean()
    lines.append(f"| {ind.upper()} | {len(x)} | {np.corrcoef(x.iloc[:, 0], x.iloc[:, 1])[0, 1]:.4f} | {diff.mean():.3f} | "
                 f"{diff.max():.3f} | {100 * (diff <= 0.05).mean():.1f}% | {100 * same:.1f}% |")
(a.dir / "report.md").write_text("\n".join(lines) + "\n")
print("\n".join(lines))
