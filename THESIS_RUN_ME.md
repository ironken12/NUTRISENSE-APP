# Extra checks for the thesis defence

Copy these files into your `NUTRISENSE-APP` folder (same paths), or apply `thesis_extras.patch` from the repo root with
`git apply thesis_extras.patch`. Everything runs on your own laptop; nothing is uploaded.

```bash
pip install -r ml/requirements.txt          # once
```

## 1. Rule-simulation sensitivity (already run, results included)

```bash
python sim/sensitivity.py --runs 1000
```

Writes `sim/results/sensitivity.md`, `sensitivity.json` and `figure_sensitivity.png`. These numbers are already in the
thesis (Section 4.9.4, "Sensitivity analysis"). Rerun only to check them. `sim/posyandu_sim.py` has one new switch,
`MEDIUM_HOME_VISIT` (default `True`, so Table 4.16 is unchanged).

## 2. Model checks on IFLS5 (needs your `children.csv`)

```bash
python ml/thesis_extras.py --data children.csv --weight-col weight --out ml/out-extras
```

`children.csv` is the file you built with `ml/build_ifls5.py` from your RAND download. The script gives:

- **Recall for "medium or high"**: everyone who gets a Kader visit. Put this next to Table 4.13; it answers the
  "your model finds only 44% of stunted children" question.
- **Leave-one-province-out**: each of the 13 provinces held out in turn. Report the median AUC and its range in
  Section 4.7.7 (Limits). This is a clean test, because no test set is reused.
- **Capacity trade-off**: recall, precision and visits per stunted child found for capacities from 20% to 60%.

Paste `ml/out-extras/report.md` into the thesis and add `figure_extras.png` as a figure in Appendix D.

## 3. App engine vs WHO Anthro (needs R, which is free)

```bash
python ml/anthro_grid.py                 # 5,000 synthetic children, scored by the app
Rscript ml/anthro_check.R                # installs WHO's `anthro` package from CRAN, scores the same children
python ml/anthro_compare.py              # agreement table -> ml/out-anthro/report.md
```

This is the "planned comparison with WHO Anthro" in Section 4.7 (Key takeaway). Add the table to Appendix C.
Get R from https://cran.r-project.org; no account is needed.

## 4. Food prices vs real NTT prices

```bash
python ml/price_check.py --template      # writes ml/ntt_prices.csv
# fill price_per_kg_idr, source and date from PIHPS (Nusa Tenggara Timur) or Satu Data NTT
python ml/price_check.py                 # -> ml/out-prices/report.md
```

This replaces "rough estimates" in Section 4.8.9 and Table 4.14 with sourced prices. Foods without an official price
(moringa, cassava leaves) stay as estimates, and the report says so.

## 5. Nutrient values vs TKPI 2017 (already run, results included)

```bash
python ml/tkpi_compare.py                # -> ml/out-tkpi/app_vs_tkpi.csv (also in ml/results/)
```

This is Section 4.8.3 ("Check of the nutrient values") and Appendix E. It does not change the app. If you decide to switch
foods to TKPI values, edit `FOODS` in `backend/app/ai/nutrition.py`, start with moringa, tempe, tofu, carrot, pumpkin and
spinach, check the doubtful TKPI entries listed in Appendix E first, and rerun `cd backend && python -m pytest -q`.

## 6. Count the tests (already done: 440 pass on c29f25f)

```bash
cd backend && python -m pytest -q
```
