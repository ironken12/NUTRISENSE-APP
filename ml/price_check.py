"""Check the app's estimated food prices (backend/app/ai/kitchen.py, PRICE_IDR) against real NTT market prices.

    python ml/price_check.py --prices ml/ntt_prices.csv --out ml/out-prices

1. Fill ml/ntt_prices.csv (template written by --template) with the NTT price per kg (or per unit) for each food, from
   PIHPS (bi.go.id/hargapangan, choose Nusa Tenggara Timur) or the Satu Data NTT price datasets (sasando.nttprov.go.id).
   Write the source and date in the last two columns. Leave a row blank if no official price exists (e.g. moringa).
2. Run the script. It converts each price to one child's portion (raw grams per portion in the template) and compares
   it with the app's estimate, and lists which foods would enter or leave the "cheap" list (under Rp 6.000 a portion).
"""
import argparse
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
from app.ai.kitchen import PRICE_IDR  # noqa: E402
from app.ai.nutrition import CHEAP_PORTION_IDR, FOODS  # noqa: E402

# Raw grams bought per child's portion (cooked rice ~0.4 g raw per g cooked; others as eaten). Edit if you know better.
RAW_FACTOR = {"nasi": 0.4, "bubur_beras": 0.15, "jagung": 0.5, "mie": 0.4, "kacang_hijau": 0.4}
SUGGESTED = {"nasi": "Beras medium", "bubur_beras": "Beras medium", "telur": "Telur ayam ras", "ayam": "Daging ayam ras",
             "hati_ayam": "Hati ayam", "daging_sapi": "Daging sapi", "ikan": "Ikan kembung/tongkol", "ikan_teri": "Ikan teri",
             "tempe": "Tempe", "tahu": "Tahu", "jagung": "Jagung pipilan", "kacang_hijau": "Kacang hijau",
             "kacang_tanah": "Kacang tanah", "bayam": "Bayam", "wortel": "Wortel", "pisang": "Pisang", "susu": "Susu"}

ap = argparse.ArgumentParser()
ap.add_argument("--prices", type=Path, default=ROOT / "ml/ntt_prices.csv")
ap.add_argument("--out", type=Path, default=ROOT / "ml/out-prices")
ap.add_argument("--template", action="store_true", help="write an empty price template and stop")
a = ap.parse_args()
if a.template or not a.prices.exists():
    with open(a.prices, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["food_key", "food_name", "portion_g_as_eaten", "raw_g_per_portion", "commodity_to_look_up",
                    "price_per_kg_idr", "source", "date"])
        for k, food in FOODS.items():
            if PRICE_IDR.get(k, 1000) == 0 and k not in ("daun_kelor", "daun_singkong"):
                continue
            raw = round(food["portion_g"] * RAW_FACTOR.get(k, 1.0), 1)
            w.writerow([k, food["name_id"], food["portion_g"], raw, SUGGESTED.get(k, ""), "", "", ""])
    print(f"template written: {a.prices}  (fill price_per_kg_idr, source, date; then run again)")
    raise SystemExit
a.out.mkdir(parents=True, exist_ok=True)
rows = list(csv.DictReader(open(a.prices, encoding="utf-8")))
L = ["# App price estimates vs NTT market prices", "", f"Cheap-list limit: Rp {CHEAP_PORTION_IDR:,} a portion".replace(",", "."), "",
     "| Food | Raw g per portion | Market price/kg | Market price per portion | App estimate | Difference | Cheap list: app → market | Source, date |",
     "|---|---|---|---|---|---|---|---|"]
for r in rows:
    if not r["price_per_kg_idr"].strip():
        continue
    per_portion = float(r["price_per_kg_idr"]) * float(r["raw_g_per_portion"]) / 1000
    app = PRICE_IDR.get(r["food_key"], 1000)
    cheap = lambda v: "yes" if v < CHEAP_PORTION_IDR else "no"  # noqa: E731
    L.append(f"| {r['food_name']} | {r['raw_g_per_portion']} | Rp {float(r['price_per_kg_idr']):,.0f} | Rp {per_portion:,.0f} | Rp {app:,} | "
             f"{per_portion - app:+,.0f} | {cheap(app)} → {cheap(per_portion)} | {r['source']} / {r['date']} |".replace(",", "."))
(a.out / "report.md").write_text("\n".join(L) + "\n")
print("\n".join(L))
