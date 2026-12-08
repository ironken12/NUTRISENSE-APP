# NutriSense demo tour

A guided, clickable tour of every NutriSense & N.E.X.U.S. feature, built for the thesis presentation. The phone in the middle is a working copy of the app screens, with demo data only.

It runs the same logic as the app:

- the WHO growth engine, using the LMS tables from `backend/app/ai/data/who_lms.json`;
- the ifls5-lr-2 risk model, using `nutrisense_risk_model.json` and `nutrisenseRisk.js` from `backend/app/ai/riskModel/`;
- the Table 4.9 triage rules.

## Open it

Open `demo-tour/index.html` in a browser. It works offline, apart from the web fonts. To serve it instead:

```bash
cd demo-tour
python3 -m http.server 8000
# open http://localhost:8000
```

## Modes

| Mode | What it does |
| --- | --- |
| Home | One-line pitch and the four users |
| Demo | All 18 features in 54 steps, each with a spotlight in the phone and one thing to try |
| Quick | The 10 steps that matter most for judges, about 5 minutes |
| Explore | Use any feature freely, with its details beside the phone |
| All steps | Jump to any step, grouped by chapter |

Left and right arrow keys move between steps, so a presentation clicker works. Esc switches from the guided tour to explore mode. The button at the top right enters full screen.

## Files

| File | Contents |
| --- | --- |
| `index.html` | Page layout and styles |
| `tour.js` | The app screens, their logic and the tour engine |
| `data.js` | WHO LMS tables, the risk model, foods, recipes and SSGI 2024 district figures |
| `nutrisenseRisk.js` | The app's risk model scorer |
| `shots.js` and `shots/` | Real app screenshots and their thesis figure captions |

What is simplified compared with the full app: Nuri's answers are fixed examples, NutriScan has no camera, the free-text symptom check uses the keyword rules only, and the K1–K6 schedule is simplified. Each simplification is stated on its stop.
