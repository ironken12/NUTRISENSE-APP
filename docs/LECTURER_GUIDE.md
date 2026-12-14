# NutriSense: a 15-minute guide for lecturers and examiners

**Open the app:** <https://nutrisense-app-kennethkurniawan12-4193.vercel.app>

It runs in any browser, on a phone or a computer. Nothing to install. The first visit after a quiet period can take
a few seconds while the server wakes up. On a computer, the mother and Kader accounts open inside a phone frame in the
middle of the screen, as they look on a phone; the health office and doctor accounts use the full width of the screen
like a website. No need to resize the browser window.

## Getting started

1. Open the link. You land on the login screen.
2. Choose **English** or **Bahasa Indonesia** at the top. You can switch later in **Profile → Settings**. Every
   screen follows the language you pick, including AI results, notifications and the weekly nutrition plan.
3. Tap **First time here? A 15-minute tour of every feature**. The tour lists what to try for each role, and a
   **Log in as …** button signs you in to that role's demo account.

All demo accounts use the password **`Demo1234!`**.

| Role | Account | Who it is |
|---|---|---|
| Mother | `ibu.maria@nutrisense.id` | Ibu Maria: Budi (2 y 6 m, high risk), Adel, and 24 weeks pregnant |
| Kader | `kader.oesapa@nutrisense.id` | Martha Lay, community health volunteer in Oesapa |
| Health office | `officer@nutrisense.id` | dr. Agnes Tallo, Dinas Kesehatan |
| Doctor | `doctor@nutrisense.id` | dr. Yohanes Benu, Sp.A, paediatrician |

Try the roles in this order. They all share one record of each child, so what the mother does at home reaches the
Kader, the health office and the doctor, and their answers come back to her phone. To change role, use
**Profile → Log out**.

## 1. Mother (about 6 minutes)

| Where | What you see |
|---|---|
| Home → Budi (at the top) → tap his card | His growth status in plain words, the WHO growth chart and what to do next. **Analysis details** shows the AI stunting risk and its reasons. |
| Home → Record growth (4 steps) | Enter a weight and height. The result opens with **"Apakah anak saya stunting?"**: not stunted, at risk, stunting or severe stunting, from the WHO height-for-age score, with a coloured scale (try 75 cm for Adel to see "Stunting (pendek)"). Impossible numbers are blocked. |
| Home → Check symptoms | Tap **Convulsions**: an urgent red alert with buttons for the Puskesmas, 119 and the Kader. Type "no fever, just a cold" and the advice stays calm. |
| Adel's page → Buku KIA | Her vaccines came in by themselves from Puskesmas Baumata: each shows **"dari Puskesmas Baumata · otomatis"**, and the Puskesmas card is one calm line, **"✓ Vaksin masuk otomatis"**. **Kode keluarga** shows Maria's one code, `NS-7KQ2MP`, the same as for her pregnancy. |
| Budi's page → Buku KIA | Vaccines already recorded show **"dicatat Kader Martha Lay"**. The missed ones can be marked together with **"Ya, tandai semua"** (each on its scheduled date). In **Perkembangan**, "Anak saya sudah bisa semua" answers the checklist in one tap. |
| Scan (middle tab) → No photo | Pick egg, spinach and rice. You get the best dish for Budi's age, the recipe and a shopping list with prices, and you can log it as a meal. |
| Nuri tab | Tap a suggested question for a short answer. A question that mentions a danger sign is answered with "go to the Puskesmas now". |
| Packages tab | A nutrition package with its QR code and 6-digit code for the smart locker. |
| Home → Mom (at the top) | The pregnancy: mother check (MUAC and Hb), antenatal visits K1–K6, danger signs (report one, then see it as the Kader), birth plan, and the code for the midwife. |
| Budi's page → Data & privacy | Export his record as HL7 FHIR, with a privacy switch for each permission. |

## 2. Kader (about 4 minutes)

| Where | What you see |
|---|---|
| Home | Danger reports from pregnant mothers pinned at the top, area counts (red, orange, green) and visit priorities with search and filters. |
| Tap a child → Record growth | Measuring at the posyandu, recorded as "measured by the Kader". **Send to SATUSEHAT (FHIR)** sends the record to the national platform (simulated). |
| Cases tab → Budi | Change the case status and write a note. Turn on **Share this note with the family** and Ibu Maria sees it on Budi's page. |
| Home → Pregnant mothers → See all | Filter at-risk or unchecked mothers, and add a new pregnant mother in 4 steps. |
| A red danger report on Home | Appears when a mother reports a danger sign. Open it, tap **I have contacted her**, then record the outcome. The alert stays until an outcome is recorded. |
| Home → Locker pickup | Type a mother's 6-digit code to open the locker and hand over the package. |

## 3. Health office (about 4 minutes)

| Where | What you see |
|---|---|
| Dashboard | Children, stunting rate, urgent cases, the village map, the stunting forecast and pregnant-mother indicators. |
| Dashboard → Technical details | The risk model (`ifls5-lr-2`): AUC and recall with 95% confidence intervals, a comparison with the earlier model and with a simple rule, and its limits. |
| Cases tab | AI results waiting for review: set the correct risk level and add a note. |
| Logistics → Supply requests | Open a request to see every way to deliver it (locker stock or a supply hub), with the reason each is or isn't possible. Approving it creates a pickup code. |
| Logistics → Lockers | Stock for each locker and hub, restocking, and a delivery simulation. |
| Profile → Facility portal (demo) | Play the Puskesmas: enter a mother's code and her check-up results. They appear on her phone, and high blood pressure is flagged. |

## 4. Doctor (about 1 minute)

| Where | What you see |
|---|---|
| Cases tab → Budi | Check the AI result, write a clinical note and refer. Only a doctor or officer can lower a high-risk result. |
| Logistics → Supply requests | Approve items that need a prescription. |
| Home | Danger reports from pregnant mothers, with the follow-up on the pregnancy page. |
| Profile → Portal Puskesmas (demo) → **Imunisasi anak** | Send a vaccine to a child's Buku KIA as the Puskesmas system would. Type Maria's family code `NS-7KQ2MP`: the portal lists **Budi** and **Adel** with their birth dates. Pick Budi, then **PCV 3**, and send: his missed 12-month visit is ticked "dari Puskesmas · otomatis" on the mother's phone. (To see the consent card, log in as `ibu.sarah@nutrisense.id` and open baby Kristo's Buku KIA.) |

## Good to know

- All names, children and numbers are demo data.
- AI results are decision support for health workers, not a diagnosis. Every AI result is labelled, and a doctor can
  check and change it.
- Without a signal, measurements, meals and danger reports are saved on the phone and sent later.
- On this demo, recognising food in a photo is turned off because it needs a paid AI key. In NutriScan, tap
  **No photo** and pick the foods yourself. Nuri answers from its built-in health guide rather than free-form AI.
- Every one of the 40 recipes has a dish picture in NutriScan and the recipes. 34 are example photos of similar dishes
  from Wikimedia Commons, under free licences (the author and licence are shown on each recipe page); 6 are realistic
  AI-generated pictures, labelled "Gambar AI / AI image". All are listed in
  [FOOD_PHOTO_CREDITS.md](FOOD_PHOTO_CREDITS.md).
- SATUSEHAT, the smart lockers and the deliveries are simulated, as set out in the thesis scope.
- The demo server may go back to the original demo data from time to time, so changes you make might not stay.

A longer guide with screenshots is in [USER_GUIDE.md](USER_GUIDE.md).
