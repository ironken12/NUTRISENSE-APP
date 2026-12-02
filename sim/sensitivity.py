"""Sensitivity of the rule simulation (thesis Section 4.9.4) to three design choices.

Each row changes ONE setting of posyandu_sim.py and keeps everything else as in Table 4.16 (current rules, real inputs,
1,000 runs per scenario, seed 42):
  * the two capacity cut-offs of ifls5-lr-2 (top 20/50, 30/60 as deployed, 40/70 percent of training children);
  * the discrimination of the model stand-in (AUC 0.65, 0.70 as in Table 4.16, 0.75);
  * how medium children are followed up (Kader home visit within 7 days, as deployed, or at the next posyandu session).

Usage: python sim/sensitivity.py [--runs 1000] [--out sim/results]
Writes sensitivity.md, sensitivity.json and figure_sensitivity.png. Planning numbers, not predictions.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from scipy.stats import norm

import posyandu_sim as ps

BASE = {"top_high": 0.30, "top_medium": 0.60, "auc": 0.70, "medium_home_visit": True}
CONFIGS = [
    ("As deployed (top 30/60, AUC 0.70, medium: home visit)", {}),
    ("Cut-offs top 20/50", {"top_high": 0.20, "top_medium": 0.50}),
    ("Cut-offs top 40/70", {"top_high": 0.40, "top_medium": 0.70}),
    ("Model stand-in AUC 0.65", {"auc": 0.65}),
    ("Model stand-in AUC 0.75", {"auc": 0.75}),
    ("Medium children seen at the next posyandu session", {"medium_home_visit": False}),
]


def configure(c: dict) -> None:
    ps.CFG = ps.INPUTS["data"]
    ps.MODEL_AUC = c["auc"]
    ps.D = np.sqrt(2) * norm.ppf(c["auc"])
    ps.TOP_HIGH, ps.TOP_MEDIUM = c["top_high"], c["top_medium"]
    ps.T_HIGH, ps.T_MEDIUM = ps._threshold(c["top_high"]), ps._threshold(c["top_medium"])
    ps.MEDIUM_HOME_VISIT = c["medium_home_visit"]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--runs", type=int, default=1000)
    ap.add_argument("--out", default=str(Path(__file__).parent / "results"))
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    results = []
    for label, change in CONFIGS:
        c = {**BASE, **change}
        configure(c)
        res = ps.simulate("current", a.runs)
        row = {"label": label, "settings": c}
        for s in ("A", "B"):
            row[s] = {k: res[s][k]["median"] for k in ("high", "medium", "low", "model_only", "visits", "packages")}
            row[s]["visits_per_kader"] = res[s]["visits"]["median"] / ps.N_KADERS
            row[s]["visits_p5_p95"] = (res[s]["visits"]["p5"], res[s]["visits"]["p95"])
        results.append(row)
        print(f"{label}: visits/Kader A {row['A']['visits_per_kader']:.1f}, B {row['B']['visits_per_kader']:.1f}")
    (out / "sensitivity.json").write_text(json.dumps(results, indent=1))
    lines = ["| Setting changed | Children at high, A / B | Above low only through the model, A / B | Visits per Kader, A / B | Supply packages, A / B |",
             "|---|---|---|---|---|"]
    for r in results:
        A, B = r["A"], r["B"]
        lines.append(f"| {r['label']} | {A['high']:.1f} / {B['high']:.1f} | {A['model_only']:.1f} / {B['model_only']:.1f} | "
                     f"{A['visits_per_kader']:.1f} / {B['visits_per_kader']:.1f} | {A['packages']:.1f} / {B['packages']:.1f} |")
    (out / "sensitivity.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(8, 3.8))
    y = np.arange(len(results))[::-1]
    for s, mk, col in (("A", "o", "#2c3e50"), ("B", "s", "#c0392b")):
        v = [r[s]["visits_per_kader"] for r in results]
        lo = [r[s]["visits_p5_p95"][0] / ps.N_KADERS for r in results]
        hi = [r[s]["visits_p5_p95"][1] / ps.N_KADERS for r in results]
        off = 0.12 if s == "A" else -0.12
        ax.errorbar(v, y + off, xerr=[np.subtract(v, lo), np.subtract(hi, v)], fmt=mk, color=col, capsize=3,
                    label=ps.SCENARIOS[s]["label"])
    ax.set_yticks(y); ax.set_yticklabels([r["label"] for r in results], fontsize=8)
    ax.set_xlabel("Kader home visits per Kader per month (median, 5th–95th percentile)")
    ax.axvline(results[0]["A"]["visits_per_kader"], color="grey", lw=0.6, ls=":")
    ax.spines[["top", "right"]].set_visible(False); ax.legend(frameon=False, fontsize=8, loc="lower right")
    fig.tight_layout(); fig.savefig(out / "figure_sensitivity.png", dpi=200); plt.close(fig)


if __name__ == "__main__":
    main()
