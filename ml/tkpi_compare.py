"""Compare the app's nutrient values (backend/app/ai/nutrition.py) with TKPI 2017 (thesis Section 4.8.3, Appendix E).

    python ml/tkpi_compare.py --out ml/out-tkpi

The TKPI values below were read from Tabel Komposisi Pangan Indonesia 2017 (Kemenkes RI, 2018), per 100 g edible portion.
Fields: TKPI code, TKPI name, energy kcal, protein g, iron mg, zinc mg, vitamin A mcg RAE, calcium mg, note.
"""
T = {
 "nasi":         ("AP001", "Nasi", 180, 3.0, 0.4, 0.6, 0, 25, "cooked"),
 "jagung":       ("AP010", "Jagung muda, rebus", 142, 5.0, 0.8, 0.9, 145/12, 5, "boiled"),
 "singkong":     ("BP008", "Ketela pohon/singkong kukus", 153, 1.2, 0.4, 0.1, 0, 56, "steamed"),
 "roti":         ("AP024", "Roti putih", 248, 8.0, 1.5, 0.9, 0, 10, ""),
 "mie":          ("AP021", "Mi basah", 88, 0.6, 6.8, 0.4, 0, 14, "wet noodles, not instant"),
 "ubi_jalar":    ("BR028", "Ubi jalar, kuning, segar", 119, 0.5, 0.4, 0.2, 794/12, 30, "raw, yellow variety"),
 "telur":        ("HR002", "Telur ayam ras, segar", 154, 12.4, 3.0, 1.0, 61 + 22/12, 86, "raw"),
 "ikan":         ("GR070", "Ikan tongkol, segar", 100, 13.7, 1.7, 1.6, 181, 92, "raw"),
 "ikan_teri":    ("GP042", "Ikan teri, kering, mentah", 170, 33.4, 3.6, None, 64, 1200, "dried; zinc not given"),
 "ayam":         ("FR005", "Ayam, daging, segar", 298, 18.2, 1.5, 0.6, 245, 14, "raw"),
 "hati_ayam":    ("FR007", "Ayam, hati, segar", 261, 27.4, 15.8, None, 4957 + 169/12, 118, "raw; zinc shown as 0.0"),
 "daging_sapi":  ("FR025", "Sapi, daging, kurus, segar", 174, 19.6, 2.9, 4.9, 6 + 181/12, 11, "raw, lean"),
 "daging_babi":  ("FR009", "Babi, daging, kurus, segar", 371, 14.1, 2.1, 0.4, 0, 8, "raw"),
 "tempe":        ("CP077", "Tempe kedelai murni, mentah", 201, 20.8, 4.0, 1.7, 0, 155, "raw"),
 "tahu":         ("CP061", "Tahu, mentah", 80, 10.9, 3.4, 0.8, 118/12, 223, ""),
 "kacang_hijau": ("CP005", "Kacang hijau, rebus", 109, 8.7, 1.5, 2.8, 18/12, 95, "boiled"),
 "kacang_tanah": ("CR032", "Kacang tanah, kering", 525, 27.9, 5.7, 1.9, 0, 316, "dry"),
 "daun_kelor":   ("DR038", "Daun kelor, segar", 92, 5.1, 6.0, 0.6, 3266/12, 1077, "raw"),
 "bayam":        ("DR008", "Bayam, segar", 16, 0.9, 3.5, 0.4, 2699/12, 166, "raw"),
 "daun_singkong":("DR071", "Daun singkong, segar", 50, 6.2, 1.3, 2.0, 3204/12, 166, "raw"),
 "wortel":       ("DR166", "Wortel, segar", 36, 1.0, 1.0, 0.3, 3784/12, 45, "raw"),
 "labu":         ("DR122", "Labu kuning, segar", 51, 1.7, 0.7, 1.5, 1569/12, 40, "raw"),
 "pepaya":       ("ER073", "Pepaya, segar", 46, 0.5, 1.7, 0.3, 1038/12, 23, ""),
 "mangga":       ("ER054", "Mangga, segar", 52, 0.7, 1.0, 0.0, 316/12, 20, ""),
 "pisang":       ("ER074", "Pisang ambon, segar", 108, 1.0, 0.2, 0.2, 37/12, 20, ""),
 "jeruk":        ("ER039", "Jeruk manis, segar", 45, 0.9, 0.4, 0.2, 190/12, 33, "zinc and carotene columns uncertain in the PDF"),
 "susu":         ("JR006", "Susu sapi, segar", 61, 3.2, 1.7, 0.3, 39 + 12/12, 143, ""),
 "asi":          ("JR002", "Susu ibu - ASI", 62, 1.5, 0.2, 0.4, None, 34, "vitamin A column unclear"),
}

if __name__ == "__main__":
    import argparse, csv, sys
    from pathlib import Path
    ROOT = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(ROOT / "backend"))
    from app.ai.nutrition import FOODS
    ap = argparse.ArgumentParser(); ap.add_argument("--out", type=Path, default=ROOT / "ml/out-tkpi"); a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    N = ["energy_kcal", "protein_g", "iron_mg", "zinc_mg", "vitamin_a_mcg", "calcium_mg"]
    LAB = ["Energy", "Protein", "Iron", "Zinc", "Vit A", "Calcium"]
    TOL = {"energy_kcal": 20, "protein_g": 1.0, "iron_mg": 0.5, "zinc_mg": 0.3, "vitamin_a_mcg": 20, "calcium_mg": 15}
    rows, agree = [], {n: [0, 0] for n in N}
    for k, v in T.items():
        app, tk = FOODS[k]["per100"], dict(zip(N, v[2:8]))
        r = {"key": k, "app_name": FOODS[k]["name_id"], "tkpi_code": v[0], "tkpi_name": v[1], "note": v[8]}
        diff = []
        for n, l in zip(N, LAB):
            r["app_" + n], r["tkpi_" + n] = app[n], None if tk[n] is None else round(tk[n], 1)
            if tk[n] is None:
                continue
            ok = abs(app[n] - tk[n]) <= max(0.25 * tk[n], TOL[n])
            agree[n][0] += ok; agree[n][1] += 1
            if not ok:
                diff.append(l)
        r["differs"] = ", ".join(diff); rows.append(r)
    with open(a.out / "app_vs_tkpi.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    for n, l in zip(N, LAB):
        print(f"{l}: {agree[n][0]}/{agree[n][1]} within 25% (or the small margin)")
    print("wrote", a.out / "app_vs_tkpi.csv")
