"""End-to-end assessment pipeline (process flow, Figure 3.3.2):

measurement / symptoms -> z-scores -> growth trend -> features -> classify() -> guardrails
-> triage -> nutrition recommendation -> case escalation -> supply request -> notifications -> audit.
"""
from __future__ import annotations

import re

from datetime import date, datetime, timedelta, timezone

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..ai import kia, nutrition, risk_model, trend
from ..ai.symptoms import symptom_label
from ..ai.growth import DAYS_PER_MONTH, age_in_months, classify_haz, classify_whz
from ..ai.triage import triage
from ..schemas import HOUSEHOLD_ASSETS
from ..models import (AncExam, AncVisit, BreastfeedingLog, Case, Child, KiaRecord, MaternalMeasurement, MealLog, NutritionRecommendation,
                      Pregnancy, Region, RiskAssessment, SupplyRequest, SymptomReport, User)
from . import model_registry
from .common import audit, notify, notify_roles


MIN_DIET_DAYS = 3  # days of meal logs needed before the diet inputs are used

ILLNESS = {"diarrhea", "fever", "high_fever", "cough", "fast_breathing", "vomiting", "rash", "bloody_stool"}


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _slope(points: list[tuple[float, float]]) -> float:
    pts = [(a, v) for a, v in points if v is not None]
    if len(pts) < 2:
        return 0.0
    recent = [(a, v) for a, v in pts if pts[-1][0] - a <= 12][-6:]
    if len(recent) < 2 or recent[-1][0] - recent[0][0] < 1:
        return 0.0
    return float(np.polyfit([a for a, _ in recent], [v for _, v in recent], 1)[0])


# BPS codes of the kabupaten/kota of Nusa Tenggara Timur (the model's `district` input). The model was trained without NTT, so
# every NTT code is unseen and gives all-zero district columns (scikit-learn handle_unknown="ignore"); passing the code
# keeps the input honest and ready for a model recalibrated on NTT data.
NTT_DISTRICT_CODES = {
    "sumba barat": "5301", "sumba timur": "5302", "kupang": "5303", "timor tengah selatan": "5304", "timor tengah utara": "5305",
    "belu": "5306", "alor": "5307", "lembata": "5308", "flores timur": "5309", "sikka": "5310", "ende": "5311", "ngada": "5312",
    "manggarai": "5313", "rote ndao": "5314", "manggarai barat": "5315", "sumba tengah": "5316", "sumba barat daya": "5317",
    "nagekeo": "5318", "manggarai timur": "5319", "sabu raijua": "5320", "malaka": "5321", "kota kupang": "5371",
}
EDUCATION_LEVEL = {"none": 0.0, "sd": 1.0, "smp": 2.0, "sma": 3.0, "higher": 4.0}  # model scale: 0 none .. 4 tertiary
ANAEMIA_HB = 12.0  # g/dL
# BCG, 3x polio, 3x DPT and measles: imm_1 (BCG, Polio 1), imm_2 (DPT 1, Polio 2), imm_3 (DPT 2, Polio 3), imm_4 (DPT 3), imm_9 (MR 1).
BASIC_IMMUNISATION = ("imm_1", "imm_2", "imm_3", "imm_4", "imm_9")


def district_code(region: Region | None) -> str | None:
    if region is None or not region.district:
        return None
    name = region.district.strip().lower()
    for prefix in ("kabupaten ", "kab. ", "kab "):
        if name.startswith(prefix):
            name = name[len(prefix):]
    return NTT_DISTRICT_CODES.get(name)


def _months(birth: date, on: date) -> float:
    return (on - birth).days / DAYS_PER_MONTH  # not rounded: the model gets the exact age


def model_inputs(db: Session, child: Child, latest, recent_28d: list, given: dict, asi_logs: list) -> dict:
    """The thesis model's 16 inputs from the app's records. None when unknown (never 0 as a stand-in).
    The child's height, weight, z-scores, MUAC, regional prevalence and 2T are never put here."""
    on = latest.measured_at if latest else date.today()
    age = _months(child.birth_date, on)
    bw = None if child.birth_weight_kg is None else round(child.birth_weight_kg * 1000, 1)

    # Mother: the pregnancy that produced this child; height and education may also come from any pregnancy record of
    # the caregiver (they do not change between pregnancies). Antenatal visits and anaemia only from this child's pregnancy.
    linked = db.scalar(select(Pregnancy).where(Pregnancy.child_id == child.id))
    others = db.scalars(select(Pregnancy).where(Pregnancy.mother_id == child.caregiver_id).order_by(Pregnancy.hpht.desc())).all()
    pregs = ([linked] if linked else []) + [p for p in others if linked is None or p.id != linked.id]
    height = next((p.mother_height_cm for p in pregs if p.mother_height_cm is not None), None)
    edu = next((EDUCATION_LEVEL[p.education] for p in pregs if p.education in EDUCATION_LEVEL), None)
    anc = anaemia = None
    if linked is not None:
        visits = db.scalars(select(AncVisit).where(AncVisit.pregnancy_id == linked.id)).all()
        exams = db.scalars(select(AncExam).where(AncExam.pregnancy_id == linked.id)).all()
        contacts = {v.visit_date for v in visits} | {e.exam_date for e in exams}
        anc = float(len(contacts)) if contacts else None
        hbs = [m.hb_g_dl for m in db.scalars(select(MaternalMeasurement).where(MaternalMeasurement.pregnancy_id == linked.id)).all()
               if m.hb_g_dl is not None] + [e.hb_g_dl for e in exams if e.hb_g_dl is not None]
        anaemia = float(any(h < ANAEMIA_HB for h in hbs)) if hbs else None

    # Exclusive breastfeeding for 6 months: unknown while the child is under 6 months. 0 if the ASI tracker shows water or
    # other food before 6 months, else the answer recorded at registration (None if not asked).
    ebf = None
    if age >= kia.ASI_EXCLUSIVE_MONTHS:
        six = child.birth_date + timedelta(days=round(kia.ASI_EXCLUSIVE_MONTHS * DAYS_PER_MONTH))
        if any(not g.asi_only and g.day < six for g in asi_logs):
            ebf = 0.0
        elif child.exclusive_breastfeeding is not None:
            ebf = float(child.exclusive_breastfeeding)

    # Illness in the last 4 weeks, from symptom reports (unknown if nothing was reported in that window).
    # ARI as in IFLS5 / the model: cough AND difficult or fast breathing.
    syms = {s for r in recent_28d for s in r.symptoms}
    diarrhoea = float(bool({"diarrhea", "bloody_stool"} & syms)) if recent_28d else None
    ari = float("cough" in syms and "fast_breathing" in syms) if recent_28d else None

    # Basic immunisation (BCG, 3x polio, 3x DPT, measles): unknown under 12 months or with no KIA records.
    imm = None
    if age >= 12 and given:
        imm = float(all(k in given for k in BASIC_IMMUNISATION))

    # Family questions (ifls5-lr-2). Birth order: the linked pregnancy's gravida if there is one.
    birth_order = float(linked.gravida) if linked is not None and linked.gravida else (
        None if child.birth_order is None else float(child.birth_order))
    assets = child.household_assets

    region = child.region
    return {
        "age_months": age,
        "sex_male": {"male": 1.0, "female": 0.0}.get(child.sex),
        "birth_weight_g": bw,
        "low_birth_weight": None if bw is None else float(bw < 2500),
        "mother_height_cm": height,
        "antenatal_contacts": anc,
        "mother_education": edu,
        "exclusive_bf_6m": ebf,
        "diarrhoea_1m": diarrhoea,
        "ari_1m": ari,
        "immunisation_complete": imm,
        "mother_anaemia": anaemia,
        "improved_water": float(child.clean_water_access),
        "improved_sanitation": float(child.sanitation_access),
        "urban": None if region is None else float(not region.rural),
        "district": district_code(region),  # not a model input since ifls5-lr-2 (kept for the record)
        "father_height_cm": child.father_height_cm,
        "maternal_age": child.mother_age_at_birth,
        "birth_order": birth_order,
        "n_under5": None if child.household_under5 is None else float(child.household_under5),
        "wealth_index": None if assets is None else float(len(set(assets) & set(HOUSEHOLD_ASSETS))),
    }


def build_context(db: Session, child: Child, lang: str = "id") -> dict:
    ms = child.measurements
    latest = ms[-1] if ms else None
    now = datetime.now(timezone.utc)
    reports = db.scalars(
        select(SymptomReport).where(SymptomReport.child_id == child.id, SymptomReport.created_at >= now - timedelta(days=90))
        .order_by(SymptomReport.created_at.desc())
    ).all()
    recent = [r for r in reports if _aware(r.created_at) >= now - timedelta(days=14)]
    recent_symptoms = sorted({s for r in recent for s in r.symptoms})
    danger = sorted({s for r in recent[:1] for s in r.danger_signs})  # only the newest report can trigger an emergency
    illness_reports = sum(1 for r in reports if set(r.symptoms) & ILLNESS)
    meals = db.scalars(select(MealLog).where(MealLog.child_id == child.id, MealLog.eaten_at >= now - timedelta(days=7))).all()
    age_now = age_in_months(child.birth_date, date.today())
    intake = nutrition.analyse_intake(meals, age_now, lang=lang)

    points_haz = [(m.age_months, m.haz) for m in ms]
    growth_trend = trend.growth_trend(points_haz, child.sex) if ms else {"status": "no_data"}
    region = child.region
    days = intake["days_logged"]
    diet_days = days if days >= MIN_DIET_DAYS else 0  # fewer logged days than this: the diet inputs count as missing

    # Birth, feeding, immunisation and the mother: known before any measurement of the child's size.
    given = {r.item_key: r.given_at for r in db.scalars(select(KiaRecord).where(KiaRecord.child_id == child.id)).all()}
    asi_logs = db.scalars(select(BreastfeedingLog).where(BreastfeedingLog.child_id == child.id)).all()
    if asi_logs and age_now < kia.ASI_EXCLUSIVE_MONTHS:
        ebf = 0.0 if any(not g.asi_only for g in asi_logs) else 1.0
    else:
        ebf = None if child.exclusive_breastfeeding is None else float(child.exclusive_breastfeeding)
    preg = db.scalar(select(Pregnancy).where(Pregnancy.child_id == child.id))
    mother_short = mother_kek = None
    if preg is not None:
        mother_short = None if preg.mother_height_cm is None else float(preg.mother_height_cm < 150)
        muacs = [m.muac_cm for m in db.scalars(select(MaternalMeasurement).where(MaternalMeasurement.pregnancy_id == preg.id)).all()
                 if m.muac_cm is not None]
        mother_kek = float(any(v < 23.5 for v in muacs)) if muacs else None
    weights = [(m.measured_at, m.age_months, m.weight_kg) for m in ms]

    # Observations shown to the family and used for the plain reasons and the triage (NOT model inputs).
    facts = {
        "age_months": latest.age_months if latest else age_now,
        "low_birth_weight": None if child.birth_weight_kg is None else float(child.birth_weight_kg < 2.5),
        "premature": None if child.birth_gestational_weeks is None else float(child.birth_gestational_weeks < 37),
        "exclusive_breastfeeding": ebf,
        "weight_not_gaining": float(kia.not_gaining(weights)),
        "diarrhea": float(bool({"diarrhea", "bloody_stool"} & set(recent_symptoms))),
        "fever": float(bool({"fever", "high_fever"} & set(recent_symptoms))),
        "respiratory": float(bool({"cough", "fast_breathing"} & set(recent_symptoms))),
        "repeated_infection": float(illness_reports >= 2 or "repeated_illness" in recent_symptoms),
        "poor_appetite": float("poor_appetite" in recent_symptoms),
        "dietary_diversity": intake["dietary_diversity"] if diet_days else None,
        "animal_protein_days": min(7.0, round(intake["animal_source_days"] / diet_days * 7, 1)) if diet_days else None,
        "immunization_complete": kia.immunization_complete(child.birth_date, given),
        "mother_short": mother_short,
        "mother_kek": mother_kek,
        "clean_water": float(child.clean_water_access),
        "sanitation": float(child.sanitation_access),
    }
    # The thesis model's inputs. The child's height, weight, z-scores and 2T are NOT here (see risk_model.py).
    recent_28d = [r for r in reports if _aware(r.created_at) >= now - timedelta(days=28)]
    features = model_inputs(db, child, latest, recent_28d, given, asi_logs)
    clean, missing, rejected = risk_model.clean_features(features)
    imputed = missing + rejected  # filled in by the model with its training values
    who = {"haz": latest.haz if latest else None, "waz": latest.waz if latest else None, "whz": latest.whz if latest else None,
           "haz_velocity": round(_slope(points_haz), 4), "oedema": bool(latest and latest.oedema),
           "muac_cm": latest.muac_cm if latest else None}
    return {"features": features, "facts": facts, "clean": clean, "rejected": rejected, "who": who, "imputed": imputed, "latest": latest,
            "trend": growth_trend, "intake": intake, "recent_symptoms": recent_symptoms, "danger_signs": danger, "age_now": age_now}


_R = {
    "haz_severe": ("Tinggi badan menurut umur sangat pendek (TB/U {v:+.1f} SD)", "Height-for-age is severely low (HAZ {v:+.1f})"),
    "haz_stunted": ("Tinggi badan menurut umur di bawah -2 SD / stunting (TB/U {v:+.1f})", "Height-for-age is below -2 SD / stunted (HAZ {v:+.1f})"),
    "haz_risk": ("Tinggi badan di bawah rata-rata, mendekati batas stunting (TB/U {v:+.1f})", "Height is below average and approaching the stunting line (HAZ {v:+.1f})"),
    "whz_severe": ("Berat badan menurut tinggi sangat rendah / gizi buruk (BB/TB {v:+.1f})", "Weight-for-height is severely low / severely wasted (WHZ {v:+.1f})"),
    "muac_severe": ("Lingkar lengan atas (LiLA) sangat kecil: {v:.1f} cm (di bawah 11,5 cm, gizi buruk)", "Upper-arm size (MUAC) is very small: {v:.1f} cm (below 11.5 cm, severe)"),
    "muac_low": ("Lingkar lengan atas (LiLA) kecil: {v:.1f} cm (di bawah 12,5 cm, gizi kurang)", "Upper-arm size (MUAC) is small: {v:.1f} cm (below 12.5 cm, moderate)"),
    "raised": ("Tingkat risiko dinaikkan sesuai batas WHO/Kemenkes: {v}", "Risk level raised by WHO/Kemenkes cut-offs: {v}"),
    "incomplete": ("Data belum lengkap ({v}). Hasil ini perlu dicek petugas.", "Data incomplete ({v}). A health worker should check this result."),
    "incomplete_minor": ("Data belum lengkap ({v}). Lengkapi agar hasil lebih tepat.", "Data incomplete ({v}). Add it for a more accurate result."),
    "whz_wasted": ("Berat badan menurut tinggi rendah / gizi kurang (BB/TB {v:+.1f})", "Weight-for-height is low / wasted (WHZ {v:+.1f})"),
    "waz_under": ("Berat badan menurut umur rendah (BB/U {v:+.1f})", "Weight-for-age is low (WAZ {v:+.1f})"),
    "velocity": ("Pertumbuhan tinggi melambat ({v:+.2f} SD per bulan)", "Height growth is slowing ({v:+.2f} SD per month)"),
    "projected": ("Diproyeksikan turun di bawah -2 SD dalam 6 bulan jika tren berlanjut", "Projected to fall below -2 SD within 6 months if the trend continues"),
    "diarrhea": ("Diare dalam 2 minggu terakhir", "Diarrhoea in the last 2 weeks"),
    "fever": ("Demam dalam 2 minggu terakhir", "Fever in the last 2 weeks"),
    "repeated": ("Sakit berulang dalam 3 bulan terakhir", "Repeated illness in the last 3 months"),
    "appetite": ("Nafsu makan menurun", "Poor appetite"),
    "diversity": ("Keragaman makanan rendah ({v:.1f} dari 8 kelompok)", "Low dietary diversity ({v:.1f} of 8 food groups)"),
    "protein": ("Protein hewani jarang ({v:.0f} hari/minggu)", "Animal-source food is infrequent ({v:.0f} days/week)"),
    "water": ("Akses air bersih terbatas", "Limited access to clean water"),
    "sanitation": ("Sanitasi/jamban belum layak", "No improved sanitation"),
    "lbw": ("Berat lahir rendah (< 2,5 kg)", "Low birth weight (< 2.5 kg)"),
    "premature": ("Lahir kurang bulan (< 37 minggu)", "Born early (< 37 weeks)"),
    "no_ebf": ("Belum ASI eksklusif", "Not exclusively breastfed"),
    "two_t": ("Berat tidak naik 2 kali berturut-turut (2T)", "No weight gain at two weighings in a row (2T)"),
    "one_t": ("Berat tidak naik di penimbangan terakhir (T)", "No weight gain at the last weighing (T)"),
    "imm": ("Imunisasi belum lengkap", "Immunisation not complete"),
    "mother_kek": ("Ibu KEK saat hamil", "Mother had KEK in pregnancy"),
    "mother_short": ("Tinggi ibu < 150 cm", "Mother's height < 150 cm"),
    "oedema": ("Bengkak di kedua kaki (tanda gizi buruk)", "Swelling of both feet (a sign of severe malnutrition)"),
    "danger": ("Ada tanda bahaya: {v}", "Danger signs reported: {v}"),
    "none": ("Pertumbuhan dalam batas normal", "Growth is within the normal range"),
}


def _reason(key: str, lang: str, v=None) -> dict:
    text = _R[key][0 if lang == "id" else 1]
    if v is None:
        return {"code": key, "text": text}
    text = text.format(v=v)
    if lang == "id" and isinstance(v, (int, float)):
        text = re.sub(r"(?<=\d)\.(?=\d)", ",", text)  # Indonesian decimal comma: "TB/U -1,9", "1,5 dari 8"
    return {"code": key, "text": text}


# Plain names of the WHO/Kemenkes override rules (risk_model.who_overrides) and of inputs that can be missing.
_RULE = {
    "danger_signs": ("tanda bahaya", "danger signs"), "oedema": ("bengkak kedua kaki", "oedema of both feet"),
    "whz_below_-3": ("BB/TB di bawah -3 SD", "WHZ below -3"), "muac_below_11.5": ("LiLA di bawah 11,5 cm", "MUAC below 11.5 cm"),
    "haz_below_-3": ("TB/U di bawah -3 SD", "HAZ below -3"), "whz_below_-2": ("BB/TB di bawah -2 SD", "WHZ below -2"),
    "muac_below_12.5": ("LiLA di bawah 12,5 cm", "MUAC below 12.5 cm"), "haz_below_-2": ("TB/U di bawah -2 SD", "HAZ below -2"),
    "2t": ("berat tidak naik 2 kali (2T)", "no weight gain twice (2T)"),
    "haz_below_-1": ("TB/U di bawah -1 SD", "HAZ below -1"), "1t": ("berat tidak naik di penimbangan terakhir (T)", "no weight gain at the last weighing (T)"),
}
_INPUT = {
    "age_months": ("umur", "age"), "sex_male": ("jenis kelamin", "sex"), "birth_weight_g": ("berat lahir", "birth weight"),
    "low_birth_weight": ("berat lahir", "birth weight"), "mother_height_cm": ("tinggi ibu", "mother's height"),
    "antenatal_contacts": ("jumlah periksa hamil", "antenatal visits"), "mother_education": ("pendidikan ibu", "mother's education"),
    "exclusive_bf_6m": ("ASI eksklusif 6 bulan", "exclusive breastfeeding for 6 months"),
    "diarrhoea_1m": ("diare 4 minggu terakhir", "diarrhoea in the last 4 weeks"), "ari_1m": ("batuk dengan sesak/napas cepat 4 minggu terakhir", "cough with difficult breathing in the last 4 weeks"),
    "father_height_cm": ("tinggi ayah", "father's height"), "maternal_age": ("umur ibu saat melahirkan", "mother's age at the birth"),
    "birth_order": ("anak ke berapa", "birth order"), "n_under5": ("jumlah balita di rumah", "children under 5 at home"),
    "wealth_index": ("daftar aset rumah tangga", "household assets"),
    "immunisation_complete": ("imunisasi dasar", "basic immunisation"), "mother_anaemia": ("Hb ibu saat hamil", "mother's Hb in pregnancy"),
    "improved_water": ("sumber air minum", "drinking-water source"), "improved_sanitation": ("jamban", "toilet"),
    "urban": ("desa/kota", "rural/urban"), "district": ("kabupaten", "district"),
}


def _input_names(keys: list[str], lang: str) -> str:
    i = 0 if lang == "id" else 1
    return ", ".join(dict.fromkeys(_INPUT.get(k, (k.replace("_", " "),) * 2)[i] for k in keys))


def reasons(ctx: dict, lang: str, pred: risk_model.Prediction | None = None) -> list[dict]:
    f, w, out = ctx["facts"], ctx["who"], []
    if pred is not None and pred.guardrail and pred.risk_level != pred.model_level and pred.overrides:
        rules = [r for r in pred.overrides if r != "danger_signs"]
        if rules:
            out.append(_reason("raised", lang, ", ".join(_RULE[r][0 if lang == "id" else 1] for r in rules)))
    if ctx["danger_signs"]:
        out.append(_reason("danger", lang, ", ".join(symptom_label(k, lang) for k in ctx["danger_signs"])))
    if w.get("oedema"):
        out.append(_reason("oedema", lang))
    haz, whz, waz = w["haz"], w["whz"], w["waz"]
    if haz is not None:
        if haz < -3:
            out.append(_reason("haz_severe", lang, haz))
        elif haz < -2:
            out.append(_reason("haz_stunted", lang, haz))
        elif haz < -1:
            out.append(_reason("haz_risk", lang, haz))
    if whz is not None and whz < -3:
        out.append(_reason("whz_severe", lang, whz))
    elif whz is not None and whz < -2:
        out.append(_reason("whz_wasted", lang, whz))
    muac, age = w.get("muac_cm"), f.get("age_months")
    if muac is not None and (age is None or age >= risk_model.MUAC_MIN_AGE_MONTHS):
        if muac < risk_model.MUAC_SEVERE_CM:
            out.append(_reason("muac_severe", lang, muac))
        elif muac < risk_model.MUAC_MODERATE_CM:
            out.append(_reason("muac_low", lang, muac))
    if waz is not None and waz < -2:
        out.append(_reason("waz_under", lang, waz))
    if ctx["trend"].get("status") == "projected_stunting":
        out.append(_reason("projected", lang))
    elif w["haz_velocity"] < trend.DECLINE_THRESHOLD:
        out.append(_reason("velocity", lang, w["haz_velocity"]))
    if (f["weight_not_gaining"] or 0) >= 2:
        out.append(_reason("two_t", lang))
    elif f["weight_not_gaining"] == 1:
        out.append(_reason("one_t", lang))
    if f["diarrhea"]:
        out.append(_reason("diarrhea", lang))
    if f["fever"]:
        out.append(_reason("fever", lang))
    if f["repeated_infection"]:
        out.append(_reason("repeated", lang))
    if f["poor_appetite"]:
        out.append(_reason("appetite", lang))
    if f["dietary_diversity"] is not None:
        if f["dietary_diversity"] < 4:
            out.append(_reason("diversity", lang, f["dietary_diversity"]))
        if f["animal_protein_days"] is not None and f["animal_protein_days"] < 3:
            out.append(_reason("protein", lang, f["animal_protein_days"]))
    if f["exclusive_breastfeeding"] == 0:
        out.append(_reason("no_ebf", lang))
    if f["immunization_complete"] == 0:
        out.append(_reason("imm", lang))
    if f["clean_water"] == 0:
        out.append(_reason("water", lang))
    if f["sanitation"] == 0:
        out.append(_reason("sanitation", lang))
    if f["low_birth_weight"]:
        out.append(_reason("lbw", lang))
    if f["premature"]:
        out.append(_reason("premature", lang))
    if f["mother_kek"]:
        out.append(_reason("mother_kek", lang))
    if f["mother_short"]:
        out.append(_reason("mother_short", lang))
    if pred is not None and pred.incomplete:
        review = pred.rejected_inputs or (pred.missing_changes_level and pred.risk_level != "high")
        unknown = [k for k in risk_model.KEY_INPUTS if k in pred.missing_inputs] + pred.rejected_inputs
        out.append(_reason("incomplete" if review else "incomplete_minor", lang, _input_names(unknown, lang)))
    return out or [_reason("none", lang)]


PRIORITY = {"emergency": "emergency", "doctor_48h": "high", "kader_7d": "medium", "routine_followup": "medium", "routine": "low"}


def run_assessment(db: Session, child: Child, actor: User, lang: str = "id", measurement_id: int | None = None,
                   symptom_report_id: int | None = None, use_ai: bool = True) -> RiskAssessment:
    ctx = build_context(db, child, lang)
    if ctx["latest"] is None and not ctx["danger_signs"]:
        raise ValueError("Record at least one growth measurement before running a risk assessment")

    model = model_registry.get_active(db)
    # Model first, then the WHO/Kemenkes guardrails and 2T (which can only raise the level).
    pred = model.predict(ctx["features"], ctx["danger_signs"], who_status=ctx["who"], weight_not_gaining=ctx["facts"]["weight_not_gaining"])
    z = {k: ctx["who"][k] for k in ("haz", "waz", "whz", "oedema")}
    tri_z = {**z, "muac_cm": ctx["who"]["muac_cm"]}  # triage also uses the child's MUAC (not stored with the features)
    two_t = ctx["facts"]["weight_not_gaining"] or 0
    tri = triage(pred.risk_level, ctx["danger_signs"], ctx["recent_symptoms"], tri_z, ctx["trend"], ctx["age_now"], ctx["intake"], lang,
                 weight_not_gaining=two_t)
    # The same reasons and advice in the other app language, so a viewer who reads English (or Indonesian) sees the result
    # in their own language, whoever ran the assessment (serializers.assessment picks one).
    other = "en" if lang == "id" else "id"
    intake_other = build_context(db, child, other)["intake"]
    tri_other = triage(pred.risk_level, ctx["danger_signs"], ctx["recent_symptoms"], tri_z, ctx["trend"], ctx["age_now"],
                       intake_other, other, weight_not_gaining=two_t)
    tri = {**tri, "lang": lang, "i18n": {other: {"reasons": reasons(ctx, other, pred), "triage": tri_other}}}

    assessment = RiskAssessment(
        child_id=child.id,
        measurement_id=measurement_id or (ctx["latest"].id if ctx["latest"] else None),
        symptom_report_id=symptom_report_id,
        model_run_id=model.model_run_id,
        risk_level=pred.risk_level,
        probabilities=pred.probabilities,
        confidence=pred.confidence,
        needs_review=pred.needs_review,
        guardrail=pred.guardrail,
        explanation=pred.contributions,
        reasons=reasons(ctx, lang, pred),
        triage=tri,
        trend=ctx["trend"],
        # Observations, the model inputs as given to the model, and the WHO status shown next to the risk (never fed to the model).
        features={**ctx["facts"], **ctx["features"], **z, "imputed": ctx["imputed"], "model_level": pred.model_level,
                  "model_inputs": list(risk_model.FEATURE_NAMES), "model_version": risk_model.MODEL_VERSION,
                  "haz_class": classify_haz(z["haz"]), "whz_class": classify_whz(z["whz"])},
    )
    db.add(assessment)
    db.flush()

    reco_ctx = {"age_months": ctx["age_now"], "sex": child.sex, "name": child.name, "haz": z["haz"], "whz": z["whz"],
                "symptoms": ctx["recent_symptoms"]}
    reco = nutrition.recommend(reco_ctx, ctx["intake"], pred.risk_level, lang, use_ai=use_ai)
    reco = nutrition.with_other_language(reco, reco_ctx, intake_other, pred.risk_level, lang)
    db.add(NutritionRecommendation(child_id=child.id, assessment_id=assessment.id, content=reco, generated_by=reco["generated_by"]))

    case = None
    if tri["escalate"] or pred.needs_review:
        case = db.scalar(select(Case).where(Case.child_id == child.id, Case.status.in_(["open", "in_progress", "referred"])))
        priority = PRIORITY[tri["urgency"]] if tri["escalate"] else "low"
        if case is None:
            case = Case(child_id=child.id, assessment_id=assessment.id, status="open", priority=priority,
                        urgency=tri["urgency"], assigned_to_id=child.kader_id)
            db.add(case)
        else:
            case.assessment_id, case.urgency = assessment.id, tri["urgency"]
            order = ["low", "medium", "high", "emergency"]
            case.priority = max(case.priority, priority, key=order.index)
        db.flush()
        title = {"emergency": ("DARURAT", "EMERGENCY"), "high": ("Risiko tinggi", "High risk"), "medium": ("Perlu kunjungan", "Visit needed"),
                 "low": ("Perlu tinjauan", "Review needed")}[case.priority]
        if case.priority == "medium" and tri["urgency"] == "routine_followup":
            title = ("Cek di Posyandu berikutnya", "Check at the next Posyandu")
        notify_roles(db, ["kader", "officer", "doctor"] if case.priority in ("high", "emergency") else ["kader", "officer"],
                     child.region_id, "case_escalated", {"id": f"{title[0]}: {child.name}", "en": f"{title[1]}: {child.name}"},
                     {code: "; ".join(r["text"] for r in reasons(ctx, code, pred)[:3]) for code in ("id", "en")}, case_id=case.id, child_id=child.id, priority=case.priority)

    if tri["supplies"] and tri["urgency"] != "emergency":
        open_req = db.scalar(select(SupplyRequest).where(
            SupplyRequest.child_id == child.id,
            SupplyRequest.status.in_(["pending_approval", "awaiting_stock", "in_transit", "ready_for_pickup"])))
        if open_req is None:
            db.add(SupplyRequest(child_id=child.id, case_id=case.id if case else None, requested_by_id=actor.id,
                                 items=[{"item_key": s["item_key"], "quantity": s["quantity"]} for s in tri["supplies"]],
                                 urgency=tri["urgency"], status="pending_approval"))

    first_step = {code: triage(pred.risk_level, ctx["danger_signs"], ctx["recent_symptoms"], tri_z, ctx["trend"], ctx["age_now"],
                               ctx["intake"], code, weight_not_gaining=two_t)["actions"][0]["text"] for code in ("id", "en")}
    notify(db, child.caregiver_id, "assessment", {"id": f"Hasil pemeriksaan {child.name}", "en": f"{child.name}'s assessment"},
           first_step, assessment_id=assessment.id, child_id=child.id, risk_level=pred.risk_level, urgency=tri["urgency"])
    audit(db, actor, "risk_assessment", "child", child.id, assessment_id=assessment.id, risk=pred.risk_level,
          confidence=pred.confidence, guardrail=pred.guardrail, model_run_id=model.model_run_id)
    db.commit()
    db.refresh(assessment)
    return assessment
