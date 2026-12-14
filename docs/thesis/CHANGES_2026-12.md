# App changes, December 2026

Six changes, one commit each, on branch `claude/sharp-bohr-t1b7pz`. The risk model `ifls5-lr-2`, its inputs and
thresholds, and the triage rules of thesis Table 4.9 are unchanged; every new behaviour sits behind a setting whose
default is the current behaviour. After the last step the backend passes 443 tests (440 before; three were added) and
the three browser suites pass on a fresh demo database (48 of 48 end-to-end steps, 83 of 83 features, 37 of 37
quality checks).

## Step 1. Thesis scripts (`73823cf`)

Added `ml/thesis_extras.py`, `ml/anthro_grid.py`, `ml/anthro_check.R`, `ml/anthro_compare.py`, `ml/price_check.py`,
`ml/tkpi_compare.py`, `ml/results/app_vs_tkpi.csv`, `sim/sensitivity.py`, `sim/results/sensitivity.json`,
`sim/results/sensitivity.md`, `sim/results/figure_sensitivity.png` and `THESIS_RUN_ME.md`, and the
`MEDIUM_HOME_VISIT` switch in `sim/posyandu_sim.py` (default `True`). Rerunning `python sim/posyandu_sim.py` gives the
Table 4.16 medians unchanged: Scenario A 17.1 high, 15.8 medium and 8.9 low children a month (Scenario B 25.2, 12.6
and 4.1). Backend: 440 passed.

## Step 2. Six foods use TKPI 2017 values (`59a11ad`)

In `backend/app/ai/nutrition.py`, tempe (CP077), tahu (CP061), daun kelor (DR038), bayam (DR008), wortel (DR166) and
labu kuning (DR122) now use the nutrient values of Tabel Komposisi Pangan Indonesia 2017, with vitamin A as retinol
activity equivalents; keys, names, groups and portions are unchanged and each row carries its TKPI code.
`ml/results/app_vs_tkpi_after.csv` is the comparison after the change. No test hard-coded these values; backend: 440
passed. The recipe ranking and the daily-need bars still work (their tests pass).

Top foods returned by `_foods_for()` (the ranking does not depend on age, so the lists for a child of 9 months and one
of 18 months are the same; age changes only the daily need):

| Nutrient | Before | After |
|---|---|---|
| Iron | Hati ayam, Daun kelor, Tempe, Bayam | Hati ayam, Daun kelor, Tahu, Tempe |
| Calcium | Susu sapi / UHT, Tahu, Ikan teri, Daun singkong | Daun kelor, Susu sapi / UHT, Tahu, Ikan teri |
| Vitamin A | Hati ayam, Ubi jalar oranye, Wortel, Labu kuning | Hati ayam, Ubi jalar oranye, Daun singkong, Wortel |
| Protein | Tempe, Daging ayam, Ikan (tongkol/kembung), Tahu | Tempe, Tahu, Daging ayam, Ikan (tongkol/kembung) |

Share of the daily need (AKG 2019) from one ordinary 30 g portion of moringa, after the change:

| Age | Energy | Protein | Iron | Zinc | Vitamin A | Calcium |
|---|---|---|---|---|---|---|
| 9 months | 3% | 10% | 16% | 6% | 20% | **120%** |
| 18 months | 2% | 8% | 26% | 6% | 20% | 50% |

The check that no bar exceeds 100 percent for one portion of moringa **fails for calcium at 6 to 11 months**: TKPI gives
1,077 mg per 100 g, so 30 g gives 323 mg against an AKG need of 270 mg. Before the change the figure was 21 percent.
The portion was left unchanged, as instructed. Options: a smaller moringa portion for infants (for example 10 g), or a
note that calcium from leaves is poorly absorbed.

## Step 3. District benchmarks from SSGI 2024 (`e43327f`)

`backend/app/seed.py` gains `DISTRICT_SSGI_2024` (Kota Kupang 26.9, Kabupaten Kupang 39.5, Timor Tengah Selatan 56.8,
Rote Ndao 32.4 percent, from `data/ntt_districts_ssgi2024.csv`, now in the repository) and gives each region its
district's figure, falling back to the province figure of 37.0, which stays the dashboard reference. The heat map
source in `backend/app/routers/dashboard.py` reads "SSGI 2024, kabupaten/kota (Kemenkes RI)". `test_api.py` checks
the district values. Seeding runs only on an empty database, so the demo database must be reset to show the new
values. Backend: 440 passed.

## Step 4. Setting for how medium children are followed up (`77d3120`)

`MEDIUM_FOLLOWUP` in `backend/app/config.py` (environment variable `MEDIUM_FOLLOWUP`, or `NUTRISENSE_MEDIUM_FOLLOWUP`):
`home_visit` (default, Table 4.9: Kader home visit within 7 days) or `next_posyandu`. With `next_posyandu` a medium
child gets the action "Bawa anak ke Posyandu berikutnya untuk diukur ulang dan konseling gizi." and urgency
`routine_followup`, ordered after `kader_7d` in the dashboard and visit lists; the case stays at medium priority and
the Kader alert reads "Cek di Posyandu berikutnya". High, emergency and danger-sign behaviour is the same under both
settings. Files: `config.py`, `ai/triage.py`, `services/assessment.py`, `routers/dashboard.py`, `schemas.py`, and the
urgency label and order in the app (`i18n.ts`, `types.ts`, `home.tsx`). Two new tests; backend: 442 passed.

## Step 5. Clearer labelling of the AI symptom check (`6863d64`)

The app already labelled the result "Nuri — panduan AI" and "Hasil ini bukan diagnosis medis". Added: a
"Panduan awal" / "Preliminary guidance" label at the top of the result with "Berdasarkan tanda yang Bunda laporkan.
Ini bukan diagnosis."; one plain sentence of reason under each suggested action (a new `why` field in the triage
output, `backend/app/ai/triage.py`); a "Kapan ke petugas kesehatan" line (at once for danger signs, otherwise as the
action says: within 48 hours, within 7 days, at the next or the monthly Posyandu); and "Sumber: Buku KIA dan MTBS
(Kemenkes RI)". Which symptoms count as danger signs is unchanged. Files: `triage.py`, `symptoms.tsx`,
`AssessmentView.tsx`, `i18n.ts`, `types.ts`. One new test; backend: 443 passed.

## Step 6. Task timing for usability sessions (`c60982d`)

A "Mode studi (catat waktu tugas)" switch in Settings, shown only to Kader and officers and off by default, with a
participant code (for example K01). When on, the app records start, end, seconds, taps and whether the task was
completed for five tasks: register a child, record a measurement, report symptoms, open a locker pickup and find the
next child to visit. A task starts when its screen opens and ends when its save or confirm succeeds; leaving first
records it as not completed. Records stay on the device, with no child names or IDs, and can be exported as CSV
through the share sheet (a file download on the web) or cleared. Checked in the browser: opening a child from the
visit list was recorded as completed, and leaving "Tambah anak" without saving as not completed. Files:
`mobile/src/lib/study.ts` (new), `settings.tsx`, `_layout.tsx` (tap counter), `child/new.tsx`,
`child/[id]/measure.tsx`, `child/[id]/symptoms.tsx`, `scan.tsx`, `KaderHome.tsx`, `i18n.ts`. Backend: 443 passed;
browser suites 48/48, 83/83, 37/37.

## Step 7. Six more child danger signs (`96de4a9`)

After a paediatric review, six signs were added to the child danger signs in `backend/app/ai/symptoms.py`: lower chest
indrawing, noisy breathing (grunting or stridor), bluish, very pale or mottled skin, signs of dehydration, a child who
cannot be comforted, and fever in a baby under 3 months (`infant_fever`, under 91 days of age: fever or high fever at
that age becomes this sign; for an older child a tapped `infant_fever` counts as plain fever). Each behaves like the
existing danger signs: tapped or typed, with or without AI consent, it opens an emergency case and sends the Kader a
"DARURAT" alert; Nuri's chat flags them too. The free-text lexicon covers Indonesian and English phrasings and ignores
look-alikes and negations ("baju biru", "agak pucat", "anak rewel", "tidak ngorok", "matanya tidak cekung", "sudah
pipis"). The lethargy key is unchanged; its label now reads "Sangat lemah, sulit dibangunkan, atau tidak merespons".
In the app the new signs are on the symptom check (long labels as full-width rows) and in the guide's danger list.
Files: `symptoms.py`, `routers/children.py`, `symptoms.tsx`, `SymptomTiles.tsx`, `i18n.ts`, `fun.ts`, `guide.tsx`;
tests `test_paeds_danger_signs.py` (new, 51 tests) and `test_young_infant.py` (updated for the new sign). Existing
defaults (risk model, Table 4.9 triage) are unchanged; the four workflow cases give the same results. Backend: 494
passed; browser suites 48/48, 83/83, 37/37 (feature B20 now taps the renamed under-3-months fever tile).

## Step 8. Head circumference, for health workers (`2653f22`)

An optional "Lingkar kepala (cm)" field in step 3 of recording a measurement, with the hint "Opsional. Ukur melingkar
bagian kepala yang paling lebar, di atas alis dan telinga." and a check that the number lies between 25 and 60 cm.
The backend computes the WHO head circumference-for-age z-score (WHO Child Growth Standards, 0 to 60 months, LMS
table `zhcage` added to `who_lms.json` as `hcfa`). Only health workers (Kader, officers, doctors) see it, on the child
profile and after saving; mothers do not. Below -2 SD the card reads "Lingkar kepala kecil untuk usianya, perlu dicek
tenaga kesehatan dan cek perkembangan anak" with a link to the development checklist. It is not a risk-model input and
does not change triage (tested: the same child with and without a small head gets the same risk level, probabilities,
urgency and actions). Files: `growth.py`, `who_lms.json`, `models.py`, `database.py` (new column), `schemas.py`,
`serializers.py`, `routers/children.py`, `measure.tsx`, `child/[id]/index.tsx`, `HeadCircumference.tsx` (new),
`i18n.ts`, `types.ts`; test `test_head_circumference.py` (new, 11 tests: WHO medians, -2 and +3 SD at months 0, 24 and
60 for both sexes, the published -2/+2 SD lines at birth, empty field, out of range, no effect on the model or
triage). Also on the child profile the staff z-score tiles now use the Indonesian decimal comma, like the rest of the
screen. Backend: 505 passed; browser suites 48/48, 83/83, 37/37 on a fresh demo database.

## Step 9. Ready for a first-time visitor: demo tour and results in the reader's language

**Demo tour.** The login screen has a new button, "First time here? A 15-minute tour of every feature" ("Baru pertama
kali? Tur 15 menit semua fitur"). It opens a public page (`/tour`, no login needed) that lists what to try for each
role (mother, Kader, health office, doctor), where to find it in the app and what you should see, with a "Log in as …"
button for each demo account. It also notes that the data is demo data, that AI output is decision support, how to
switch language, offline saving, and that recognising food in a photo is off on the free demo. The same content is in
`docs/LECTURER_GUIDE.md`. Files: `tour.tsx` (new), `login.tsx`, `_layout.tsx`, `i18n.ts`.

**Results follow the reader's language.** Before, an AI result, a notification or a weekly nutrition plan stayed in
the language of the account that created it (the demo data is created in Indonesian), so a reader who switched the app
to English still saw Indonesian reasons, advice, notifications and plans. Now each is stored in both languages when it
is made, and the server returns the reader's language. The decisions are the same in both languages (same reason codes,
urgency and actions; tested); the second-language nutrition plan is always the rule-based one (never a Claude call).
The risk model, its inputs and thresholds, and the triage rules of Table 4.9 are unchanged. Files:
`services/assessment.py`, `services/common.py`, `ai/nutrition.py`, `serializers.py`, `routers/children.py`,
`routers/cases.py`, `routers/dashboard.py`, `routers/governance.py`, `routers/nutrition.py`; test
`test_language_of_results.py` (new, 3 tests). An English sweep of every screen for all four roles finds no Indonesian
text. Backend: 510 passed; browser suites 48/48, 83/83, 37/37 on a fresh demo database.

## Step 10. Example food photos in NutriScan and the recipes

NutriScan's best dish, its other dishes, the recipe page and the local recipes list now show a photo of the dish,
where before they showed only food emojis. All 28 recipes have one (25 in the first commit, the last 3,
`bubur_tahu_wortel`, `pepaya_lumat` and `bubur_teri_kelor`, in a follow-up after a wider search).

The photos are **example photos of similar dishes** from Wikimedia Commons, not photos of the app's exact recipes,
and are used under free licences (CC0, public domain, CC BY, CC BY-SA). They were cropped to 4:3 and resized to
800 x 600 px; nothing else was changed. The recipe page shows "Contoh foto / Example photo", the author and the licence
under each photo, and every photo is listed with a link to its source page in `docs/FOOD_PHOTO_CREDITS.md`. The photos
ship inside the app (about 2.2 MB in total), so they also show offline. No AI image generation was used.

Recipe choice, nutrients, prices and the NutriScan rules are unchanged; this is a display change only. Files:
`components/FoodPhoto.tsx` (new), `lib/foodPhotos.ts` (new), `assets/food/*.jpg` (new, 28), `components/Cook.tsx`,
`components/Recipes.tsx`, `lib/i18n.ts`; `docs/FOOD_PHOTO_CREDITS.md` (new). Browser suites 48/48, 83/83, 37/37.

## Step 11. Twelve more easy recipes and AI dish pictures

**Twelve more easy, nutritious recipes (40 in all, was 28).** Each uses only everyday foods already in the app's food
list (with TKPI nutrient values and NTT prices), takes at most 20 minutes and 3 steps, and adds no salt or sugar for
babies under 12 months, the same rules as before (tested). They give more choice for babies from 6 months and for
family meals:

| Recipe | From age | Minutes | Main foods |
|---|---|---|---|
| Mangga lumat (mashed mango) | 6 months | 3 | mango |
| Puree labu kuning (pumpkin puree) | 6 months | 15 | pumpkin, breast milk |
| Pisang kepok kukus (steamed plantain) | 8 months | 10 | banana |
| Bubur ikan wortel (fish and carrot porridge) | 8 months | 20 | rice, fish, carrot |
| Telur tim wortel (steamed egg with carrot) | 8 months | 15 | egg, carrot |
| Sayur bening bayam jagung (clear spinach and corn soup) | 9 months | 10 | spinach, corn, rice |
| Orak-arik tempe wortel (crumbled tempeh with carrot) | 12 months | 15 | tempeh, carrot, rice |
| Sup ayam sayur (chicken and vegetable soup) | 12 months | 20 | chicken, vegetables, carrot, rice |
| Ikan kuah asam (fish in sour broth) | 12 months | 20 | fish, rice |
| Perkedel jagung wortel (corn and carrot fritters) | 12 months | 20 | corn, egg, carrot |
| Rumpu rampe (NTT stir-fried greens) | 12 months | 15 | cassava leaves, moringa, rice |
| Susu pisang (banana milk) | 12 months | 5 | milk, banana |

NutriScan and the menu suggester pick from all 40 with the same ranking (nutrients the child needs, what the family
has at home, price); the ranking itself is unchanged. The thesis text that says "28 recipes" (Table B.10 and the
"Few dishes typical of NTT" row) should now say 40.

**Every recipe has a picture.** The 12 new recipes have example photos from Wikimedia Commons under free licences, as
in Step 10 (34 Wikimedia photos in all). Six dishes now show a **realistic AI-generated picture** of the dish instead
of a photo of a similar dish: `puree_ubi`, `pisang_kerok`, `pepaya_lumat`, `bubur_jagung_kelor`, `bubur_tempe_bayam`
and `telur_orak_bayam`. They were made with Canva's AI image generator from a short description of each dish (a small
home-cooked portion in Nusa Tenggara Timur) and are labelled "Gambar AI / AI image" in the app. More AI pictures were
planned, but the AI image quota of the tools available (Canva, Figma) ran out; the remaining dishes keep their
Wikimedia photos. AI pictures show what a dish can look like; they are not photos of real food. All 40 are listed in
`docs/FOOD_PHOTO_CREDITS.md`. Pictures in the app: about 3 MB.

Files: `backend/app/ai/recipes.py`, `backend/tests/test_ai.py` (new test: every recipe has a picture),
`mobile/assets/food/*.jpg` (12 new, 6 replaced), `mobile/src/lib/foodPhotos.ts`, `mobile/src/components/FoodPhoto.tsx`,
`mobile/src/lib/i18n.ts`, `docs/FOOD_PHOTO_CREDITS.md`, `docs/LECTURER_GUIDE.md`.

## Step 12. Phone frame on a computer for mothers and Kader

On a computer browser (window at least 700 px wide), the app of a **mother or Kader** account now opens inside a
phone-shaped frame (390 x 844 px, smaller on short screens) in the middle of the screen, so it looks as it does on
their phone without making the browser window smaller. **Health office, doctor and admin** accounts keep the
full-width website layout for the dashboard, cases and logistics. The login, sign-up and tour pages are unchanged
(before login the role is not known). On a phone, in a narrow window and in the native app nothing changes. The
frame switches on at login and off at logout without reloading the app or losing the screen it is on.

The full-screen QR code sheet that a mother shows the midwife now opens inside the frame on the web (before, it
covered the whole browser window); Escape closes it. This is a display change only: no screen, rule or data changed.
Files: `components/DeviceFrame.tsx` (new), `components/SheetModal.tsx` and `SheetModal.web.tsx` (new),
`types/react-dom.d.ts` (new), `app/_layout.tsx`, `components/FacilityLink.tsx`; `docs/LECTURER_GUIDE.md`.

## Step 13. A clear "Is my child stunted?" answer after each measurement

After a mother (or Kader) enters the child's height and weight, the result screen now opens with a **stunting check
card** that answers the question directly. Before, the result only said "Growth needs attention · Height below the
normal range" and never used the word stunting. The card is also shown on the child's profile, under the latest
assessment, for every role.

The answer comes from the WHO height-for-age z-score (HAZ) that the app already computes from the measurement:

| HAZ | Answer shown | Colour |
|---|---|---|
| below -3 | Stunting berat (sangat pendek) / Severe stunting | red |
| -3 to below -2 | Stunting (pendek) / Stunting (short for age) | orange |
| -2 to below -1 | Berisiko stunting / At risk of stunting (height close to the line) | yellow |
| -1 or above, but height gain is slowing (trend `projected_stunting`) or the model's risk is high | Berisiko stunting / At risk of stunting | yellow |
| -1 or above otherwise | Tidak stunting / Not stunted | green |

The -2 and -3 cut-offs are the WHO and Kemenkes definitions (pendek, sangat pendek). The -1 "at risk" band is the
app's existing "a little below average" band, not an official category. Under the answer is a coloured scale with a
marker at the child's HAZ, the score itself and the line "stunting is below -2". The wording asks a health worker to
confirm the result, and the "this is not a medical diagnosis" note stays on the screen. No rule, model or data
changed: the card only puts the existing z-score into words.

Checked on a local build at phone size with Adel (1 year 8 months) at 71, 75, 79.5 and 84 cm: the card showed severe
stunting (HAZ -3.9), stunting (-2.5), at risk (-1.1) and not stunted (+0.4), with no page errors; the Kader view shows
the same card with the question "Is this child stunted?".
Files: `mobile/src/lib/status.ts` (`stuntingVerdict`), `mobile/src/components/AssessmentView.tsx` (`StuntingCheck`),
`mobile/src/lib/i18n.ts`.

## Step 14. Buku KIA filled in one tap, or by the Kader

Before, a mother had to tick every vaccine, vitamin A capsule, deworming dose and development milestone one by one.
Now:

- **One tap for everything due.** When two or more KIA items are due or missed, the Buku KIA screen shows "Tidak
  perlu isi satu per satu", the list of those items and **"Ya, tandai semua"**. Each item is recorded on its
  scheduled date (not today), and any one that turns out not to have been given can still be undone on its own. The
  mother is asked to check the list against her paper Buku KIA. Items not yet due are never marked.
- **Someone she knows can fill it in.** The Kader (and the health office or doctor) could already open a child's Buku
  KIA; the same one-tap button works for them, worded "Apakah semua ini sudah diberikan, sesuai Buku KIA anak ini?".
  Each recorded item now shows who recorded it ("dicatat Kader Martha Lay"), so the mother sees what was filled in
  for her. A note on her screen says the Kader or midwife can record these at the posyandu. The demo data's past
  immunisations are now recorded by the child's Kader.
- **Development checklist.** "Anak saya sudah bisa semua" answers every unanswered milestone for the child's age
  as "Ya, sudah bisa"; she then changes only the ones the child cannot do yet. A note says the Kader can fill it in
  with her at the posyandu.

Not done: immunisations are not yet received automatically from the Puskesmas or SATUSEHAT (FHIR `Immunization`).
The facility link already receives antenatal visits this way, so it is the natural next step.

API: `POST /api/children/{id}/kia/bulk` with `{"item_keys": [...]}`; the KIA schedule rows gain `recorded_by`
(`{id, name, role}` or null). New backend test `test_kia_filled_by_kader_and_marked_in_one_tap`.
Files: `backend/app/routers/child_care.py`, `backend/app/schemas.py`, `backend/app/seed.py`, `backend/tests/test_ntt.py`,
`mobile/src/app/child/[id]/kia.tsx`, `mobile/src/app/child/[id]/development.tsx`, `mobile/src/lib/types.ts`,
`mobile/src/lib/i18n.ts`, `docs/LECTURER_GUIDE.md`.

The guided tour (separate repository) got the same one-tap KIA and milestone buttons, and its triage, growth and
pregnancy screens now explain z-scores, LiLA, Hb, blood pressure, 1T/2T and K1–K6 in plain words for parents.
