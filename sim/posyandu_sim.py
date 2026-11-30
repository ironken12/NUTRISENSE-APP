"""Rule simulation of one NTT posyandu for 12 months (thesis Section 4.9.4, Table 4.16, Figure 4.19).

Applies the triage rules of thesis Table 4.9 to the synthetic posyandu of Table 4.3 (42 children, 11 pregnant women,
5 Kaders), 1,000 runs per scenario. It does not run the app, so it gives no times, and because it generates its own
children it says nothing about whether the risk model is right.

Two rule sets:
  earlier  Table 4.9 up to thesis v18: the model can only set medium, and only for a child not measured in the last
           3 months; every medium case gets one package a month and every high case two.
  current  Table 4.9 from v19, as the app runs it (backend/app/ai/risk_model.py, triage.py): the model scores every
           child (medium at P >= 0.2837, high at P >= 0.4218); measured criteria only raise the level; medium and high
           children get a Kader visit within 7 days; a medium child gets a package only with a growth problem;
           pregnant women get PMT ibu hamil for KEK and iron tablets for anaemia.

Usage: python sim/posyandu_sim.py [--rules current|earlier|both] [--runs 1000] [--out DIR]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from scipy.stats import norm

# ---- Table 4.3 and the settings listed in Section 4.9.4 ----
N_CHILDREN, N_INFANTS = 42, 5          # 37 aged 6-59 months + 5 aged 0-5 months
N_PREGNANT, N_KADERS, MONTHS = 11, 5, 12
SCENARIOS = {"A": {"label": "Scenario A (15.2% stunted)", "stunted": 6},
             "B": {"label": "Scenario B (37.0% stunted)", "stunted": 16}}
P_ATTEND = 0.67                        # NTT growth-monitoring coverage 2024 (Table 4.2)
P_WASTED0 = 0.093                      # 28,571 / 307,560 (Table 4.2)
HAZ_DRIFT_U24, HAZ_SD = -0.03, 0.10    # monthly HAZ change, faltering concentrated under 24 months
WHZ_SD = 0.10                          # monthly WHZ change (assumption, as for HAZ, no drift)
P_NO_GAIN = 0.15                       # a weighed child gains no weight (T)
MODEL_AUC = 0.70                       # stand-in for ifls5-lr-2 (Section 4.7.7)
TRAIN_PREVALENCE = 0.35                # stunting in the IFLS5 training children
TOP_HIGH, TOP_MEDIUM = 0.30, 0.60      # app levels: top 30% / top 60% of training children
PREG = {"kek": 2, "anaemia": 3, "anc_ok": 6}  # of 11 (Table 4.3)
SEED = 42

# Model stand-in: score = d * stunted + e, e ~ N(0, 1) fixed per child, so that AUC = Phi(d / sqrt(2)) = 0.70.
D = np.sqrt(2) * norm.ppf(MODEL_AUC)


def _threshold(top: float) -> float:
    """Score above which the share `top` of a population with the training prevalence lies (fixed, as in the app)."""
    lo, hi = -6.0, 8.0
    for _ in range(80):
        t = (lo + hi) / 2
        share = TRAIN_PREVALENCE * norm.sf(t - D) + (1 - TRAIN_PREVALENCE) * norm.sf(t)
        lo, hi = (t, hi) if share > top else (lo, t)
    return (lo + hi) / 2


T_HIGH, T_MEDIUM = _threshold(TOP_HIGH), _threshold(TOP_MEDIUM)


def _cohort(rng, n_stunted):
    ages = np.concatenate([rng.uniform(0, 6, N_INFANTS), rng.uniform(6, 60, N_CHILDREN - N_INFANTS)])
    mu = -2 - norm.ppf(n_stunted / N_CHILDREN)  # about -0.97 (A) and -1.67 (B)
    while True:
        haz = rng.normal(mu, 1.0, N_CHILDREN)
        if (haz < -2).sum() == n_stunted:
            break
    whz = rng.normal(-2 - norm.ppf(P_WASTED0), 1.0, N_CHILDREN)
    return ages, haz, whz


def _pregnant(rng):
    idx = np.arange(N_PREGNANT)
    kek = np.isin(idx, rng.choice(idx, PREG["kek"], replace=False))
    anaemia = np.isin(idx, rng.choice(idx, PREG["anaemia"], replace=False))
    low_anc = ~np.isin(idx, rng.choice(idx, PREG["anc_ok"], replace=False))
    return kek, anaemia, low_anc


def run_once(rng, n_stunted, rules):
    ages, haz, whz = _cohort(rng, n_stunted)
    model_noise = rng.normal(0, 1, N_CHILDREN)
    seen_haz, seen_whz = haz.copy(), whz.copy()      # month 0: every child registered and measured
    since_measured = np.zeros(N_CHILDREN, int)
    t_prev = np.zeros(N_CHILDREN, bool)               # T at the previous month's weighing (False if not weighed)
    kek, anaemia, low_anc = _pregnant(rng)
    preg_high = kek & anaemia
    preg_medium = ~preg_high & (kek | anaemia | low_anc)

    rows = []
    for _ in range(MONTHS):
        ages += 1
        haz += np.where(ages < 24, HAZ_DRIFT_U24, 0.0) + rng.normal(0, HAZ_SD, N_CHILDREN)
        whz += rng.normal(0, WHZ_SD, N_CHILDREN)
        came = rng.random(N_CHILDREN) < P_ATTEND
        t_now = came & (rng.random(N_CHILDREN) < P_NO_GAIN)
        seen_haz = np.where(came, haz, seen_haz)
        seen_whz = np.where(came, whz, seen_whz)
        since_measured = np.where(came, 0, since_measured + 1)
        two_t = t_now & t_prev
        one_t = t_now & ~t_prev

        rule_high = (seen_haz < -2) | (seen_whz < -2) | two_t
        rule_medium = ((seen_haz >= -2) & (seen_haz < -1)) | one_t
        score = D * (haz < -2) + model_noise       # the model reads the family background, not the measurements
        if rules == "earlier":
            model_only = (score >= T_MEDIUM) & (since_measured >= 3) & ~rule_high & ~rule_medium
            high = rule_high
            medium = ~high & (rule_medium | model_only)
            visits = high.sum() + preg_high.sum()
            packages = medium.sum() + 2 * high.sum() + preg_medium.sum() + 2 * preg_high.sum()
        else:
            model_high, model_medium = score >= T_HIGH, (score >= T_MEDIUM) & (score < T_HIGH)
            high = rule_high | model_high
            medium = ~high & (rule_medium | model_medium)
            model_only = (medium & ~rule_medium) | (high & ~rule_high)  # level set by the model alone
            growth_problem = t_now                  # 1T; stunting, wasting and 2T are already high
            visits = high.sum() + medium.sum() + preg_high.sum()
            packages = (2 * high.sum() + (medium & growth_problem).sum()
                        + kek.sum() + anaemia.sum())  # PMT ibu hamil for KEK, iron tablets for anaemia
        rows.append({"high": int(high.sum()), "medium": int(medium.sum()), "low": int((~high & ~medium).sum()),
                     "model_only": int(model_only.sum()), "visits": int(visits), "packages": int(packages),
                     "preg_medium": int(preg_medium.sum()), "preg_high": int(preg_high.sum()),
                     "stunted": int((haz < -2).sum())})
        t_prev = t_now
    return rows


def simulate(rules, runs):
    out = {}
    for key, sc in SCENARIOS.items():
        rng = np.random.default_rng(SEED)
        per_run = [run_once(rng, sc["stunted"], rules) for _ in range(runs)]
        months = {k: np.array([[m[k] for m in r] for r in per_run]) for k in per_run[0][0]}
        means = {k: v.mean(axis=1) for k, v in months.items()}
        summ = {k: {"median": float(np.median(v)), "p5": float(np.percentile(v, 5)), "p95": float(np.percentile(v, 95))}
                for k, v in means.items()}
        summ["busiest_month_packages_p95"] = float(np.percentile(months["packages"], 95))
        summ["visits_per_kader"] = summ["visits"]["median"] / N_KADERS
        summ["by_month_mean"] = {k: [float(x) for x in months[k].mean(axis=0)] for k in ("high", "medium", "low", "packages")}
        out[key] = summ
    return out


def table(res, rules):
    f = lambda s: f"{s['median']:.1f} ({s['p5']:.1f}–{s['p95']:.1f})"
    lines = [f"Rules: {rules}", "| Average per month | " + " | ".join(SCENARIOS[k]["label"] for k in res) + " |", "|---|---|---|"]
    rows = [("Children at the high level", "high"), ("Children at the medium level", "medium"), ("Children at the low level", "low"),
            ("Children above low only through the model", "model_only"), ("Kader home visits (5 Kaders)", "visits"),
            ("Supply packages", "packages")]
    for label, k in rows:
        lines.append(f"| {label} | " + " | ".join(f(res[s][k]) for s in res) + " |")
    lines.append("| Pregnant women at medium / high | " + " | ".join(
        f"{res[s]['preg_medium']['median']:.0f} / {res[s]['preg_high']['median']:.0f}" for s in res) + " |")
    lines.append("| Supply packages in the busiest month (95th percentile) | " + " | ".join(
        f"{res[s]['busiest_month_packages_p95']:.0f}" for s in res) + " |")
    lines.append("| Kader visits per Kader | " + " | ".join(f"{res[s]['visits_per_kader']:.1f}" for s in res) + " |")
    return "\n".join(lines)


def figure(res, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.6), gridspec_kw={"width_ratios": [1, 1, 1.1]})
    colours = {"high": "#c0392b", "medium": "#e6a23c", "low": "#4c9a6a"}
    m = np.arange(1, MONTHS + 1)
    for ax, key in zip(axes[:2], ("A", "B")):
        bottom = np.zeros(MONTHS)
        for lvl in ("high", "medium", "low"):
            v = np.array(res[key]["by_month_mean"][lvl])
            ax.bar(m, v, bottom=bottom, color=colours[lvl], label=lvl.capitalize(), width=0.75)
            bottom += v
        ax.set_title(SCENARIOS[key]["label"], fontsize=10)
        ax.set_xlabel("Month"); ax.set_ylabel("Children (mean of runs)"); ax.set_xticks(m); ax.set_ylim(0, 48)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].legend(frameon=False, fontsize=8, ncol=3, loc="upper center", bbox_to_anchor=(0.5, 1.0))
    axes[1].set_ylim(0, 48)
    for key, ls in (("A", "-"), ("B", "--")):
        axes[2].plot(m, res[key]["by_month_mean"]["packages"], ls, color="#2c3e50", label=SCENARIOS[key]["label"])
    axes[2].set_title("Supply packages needed", fontsize=10); axes[2].set_xlabel("Month"); axes[2].set_xticks(m)
    axes[2].set_ylabel("Packages (mean of runs)"); axes[2].set_ylim(0, 80); axes[2].legend(frameon=False, fontsize=8, loc="lower right")
    axes[2].spines[["top", "right"]].set_visible(False)
    fig.tight_layout(); fig.savefig(path, dpi=200); plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--rules", choices=["current", "earlier", "both"], default="both")
    ap.add_argument("--runs", type=int, default=1000)
    ap.add_argument("--out", default=str(Path(__file__).parent / "results"))
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    print(f"Model stand-in: d = {D:.3f}, thresholds medium {T_MEDIUM:.3f}, high {T_HIGH:.3f}")
    for rules in (["earlier", "current"] if a.rules == "both" else [a.rules]):
        res = simulate(rules, a.runs)
        (out / f"table_4_16_{rules}.json").write_text(json.dumps(res, indent=1))
        (out / f"table_4_16_{rules}.md").write_text(table(res, rules) + "\n")
        figure(res, out / f"figure_4_19_{rules}.png")
        print(table(res, rules), "\n")


if __name__ == "__main__":
    main()
