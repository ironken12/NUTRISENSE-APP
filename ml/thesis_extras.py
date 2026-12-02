"""Extra checks of ifls5-lr-2 for the thesis defence (run on your own IFLS5 child table; nothing is uploaded).

    python ml/thesis_extras.py --data children.csv --weight-col weight --out ml/out-extras

It trains the model exactly as export_app_model.py does (train.logistic: age spline, median/mode imputation, L2 chosen
by household-grouped CV, survey weights), fixes the two thresholds on the TRAINING children (top 30% = high,
top 60% = medium or above) and judges the test children. Three checks:

  1. Who gets a visit. Recall and precision for "high" AND for "medium or high" (everyone who gets a Kader visit),
     on the household-grouped random 80/20 split and with NTB (52) held out.  -> thesis Table 4.13 / Section 4.7.7
  2. Leave-one-province-out. Each of the 13 IFLS5 provinces is held out in turn; the model never sees that province.
     This gives an honest spread of AUC in an unseen province without reusing the NTB test set.  -> Section 4.7.7 Limits
  3. Capacity trade-off. Recall, precision and visits per stunted child found for capacities 20-60%.  -> Section 4.9.4

Writes report.md, extras.json, lopo.csv, capacity.csv and two figures. No IFLS rows are written out.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.metrics import roc_auc_score  # noqa: E402
from sklearn.model_selection import GroupShuffleSplit  # noqa: E402

import common as C  # noqa: E402
import train as T  # noqa: E402

PROVINCE_NAMES = {"12": "North Sumatra", "13": "West Sumatra", "16": "South Sumatra", "18": "Lampung", "31": "DKI Jakarta",
                  "32": "West Java", "33": "Central Java", "34": "DI Yogyakarta", "35": "East Java", "51": "Bali",
                  "52": "NTB", "63": "South Kalimantan", "73": "South Sulawesi"}


def fit_predict(train: pd.DataFrame, test: pd.DataFrame, args):
    cols = sum(T.feature_lists(train), [])
    pipe = T.logistic(train, train["hhid"].to_numpy(), args.seed).fit(
        train[cols], C.make_target(train, None), lr__sample_weight=C.weights(train, args.weight_col))
    return pipe.predict_proba(train[cols])[:, 1], pipe.predict_proba(test[cols])[:, 1]


def judge(p_train, w_train, p_test, y, w, capacities):
    out = {"n": int(len(y)), "prevalence": float(np.average(y, weights=w)),
           "auc": float(roc_auc_score(y, p_test, sample_weight=w)) if len(np.unique(y)) == 2 else float("nan")}
    for cap in capacities:
        thr = C.threshold_for_capacity(p_train, w_train, cap)
        out[f"cap{int(round(cap * 100))}"] = {"threshold": thr, **C.at_threshold(p_test, y, w, thr)}
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True, type=Path)
    ap.add_argument("--weight-col", default="weight")
    ap.add_argument("--holdout-province", default="52")
    ap.add_argument("--out", type=Path, default=Path("ml/out-extras"))
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(args.data, dtype={"district": str, "province": str, "hhid": str})
    df = df[df["haz"].notna()].reset_index(drop=True)
    caps = [0.20, 0.30, 0.40, 0.50, 0.60]

    def setting(train, test):
        ptr, pte = fit_predict(train, test, args)
        return judge(ptr, C.weights(train, args.weight_col), pte, C.make_target(test, None),
                     C.weights(test, args.weight_col), caps)

    res = {}
    tr, te = next(GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=args.seed).split(df, groups=df["hhid"]))
    res["Random 80/20 split (by household)"] = setting(df.iloc[tr], df.iloc[te])
    m = df["province"] == str(args.holdout_province)
    res[f"Province {args.holdout_province} held out"] = setting(df[~m], df[m])

    lopo = []
    for prov in sorted(df["province"].unique()):
        m = df["province"] == prov
        if m.sum() < 50 or df.loc[m, "haz"].lt(-2).nunique() < 2:
            continue
        r = setting(df[~m], df[m])
        lopo.append({"province": prov, "name": PROVINCE_NAMES.get(prov, prov), "n": r["n"], "prevalence": r["prevalence"],
                     "auc": r["auc"], "recall_high": r["cap30"]["recall"], "precision_high": r["cap30"]["precision"],
                     "recall_medium_or_high": r["cap60"]["recall"], "flagged_high": r["cap30"]["flagged"]})
        print(f"province {prov}: n={r['n']}, AUC {r['auc']:.3f}")
    lopo = pd.DataFrame(lopo)
    lopo.to_csv(args.out / "lopo.csv", index=False)

    cap_rows = []
    for name, r in res.items():
        for cap in caps:
            k = r[f"cap{int(round(cap * 100))}"]
            cap_rows.append({"setting": name, "capacity": cap, "flagged": k["flagged"], "recall": k["recall"],
                             "precision": k["precision"], "visits_per_stunted_child_found": k["visits_per_case"]})
    cap_df = pd.DataFrame(cap_rows)
    cap_df.to_csv(args.out / "capacity.csv", index=False)
    (args.out / "extras.json").write_text(json.dumps({"settings": res, "lopo": lopo.to_dict("records")}, indent=1, default=float))

    pct = lambda v: f"{100 * v:.1f}%"  # noqa: E731
    L = ["# ifls5-lr-2: extra checks for the thesis", "", f"Data: `{args.data.name}` · {len(df)} children · thresholds fixed on the training children", "",
         "## 1. Who gets a visit (Table 4.13 addition)", "",
         "| Setting | Test n | Stunted | AUC | High: flagged / recall / precision | Medium or high: flagged / recall / precision |",
         "|---|---|---|---|---|---|"]
    for name, r in res.items():
        h, mh = r["cap30"], r["cap60"]
        L.append(f"| {name} | {r['n']} | {pct(r['prevalence'])} | {r['auc']:.3f} | {pct(h['flagged'])} / {pct(h['recall'])} / {pct(h['precision'])} | "
                 f"{pct(mh['flagged'])} / {pct(mh['recall'])} / {pct(mh['precision'])} |")
    if len(lopo):
        w = lopo["n"] / lopo["n"].sum()
        L += ["", "## 2. Leave-one-province-out", "",
              f"Provinces: {len(lopo)} · AUC median {lopo['auc'].median():.3f} (range {lopo['auc'].min():.3f}–{lopo['auc'].max():.3f}) · "
              f"weighted by children {np.sum(w * lopo['auc']):.3f} · recall for medium or high: median {pct(lopo['recall_medium_or_high'].median())}", "",
              "| Province held out | Test n | Stunted | AUC | Recall, high | Precision, high | Recall, medium or high |", "|---|---|---|---|---|---|---|"]
        for _, r in lopo.sort_values("auc").iterrows():
            L.append(f"| {r['name']} ({r['province']}) | {r['n']} | {pct(r['prevalence'])} | {r['auc']:.3f} | {pct(r['recall_high'])} | "
                     f"{pct(r['precision_high'])} | {pct(r['recall_medium_or_high'])} |")
    L += ["", "## 3. Capacity trade-off", "", "| Setting | Capacity | Flagged | Recall | Precision | Visits per stunted child found |",
          "|---|---|---|---|---|---|"]
    for _, r in cap_df.iterrows():
        L.append(f"| {r['setting']} | top {int(r['capacity'] * 100)}% | {pct(r['flagged'])} | {pct(r['recall'])} | {pct(r['precision'])} | "
                 f"{r['visits_per_stunted_child_found']:.1f} |")
    L += ["", "Province AUCs from small provinces are noisy; report the median and range, not one province.",
          "Thresholds come from the training children, so 'flagged' differs from the capacity where stunting is more or less common."]
    (args.out / "report.md").write_text("\n".join(L) + "\n")

    fig, ax = plt.subplots(1, 2, figsize=(11, 4))
    for name, g in cap_df.groupby("setting", sort=False):
        ax[0].plot(g["capacity"] * 100, g["recall"] * 100, "o-", label=f"Recall, {name}")
        ax[0].plot(g["capacity"] * 100, g["precision"] * 100, "s--", label=f"Precision, {name}")
    ax[0].set(xlabel="Capacity: share of training children flagged (%)", ylabel="%", title="Capacity trade-off")
    ax[0].legend(fontsize=7)
    if len(lopo):
        s = lopo.sort_values("auc")
        ax[1].barh(s["name"], s["auc"], color="#4c78a8")
        ax[1].axvline(0.5, color="grey", ls=":")
        ax[1].set(xlim=(0.4, 0.9), xlabel="AUC with the province held out", title="Leave-one-province-out")
    fig.tight_layout(); fig.savefig(args.out / "figure_extras.png", dpi=200); plt.close(fig)
    print((args.out / "report.md").read_text())


if __name__ == "__main__":
    main()
