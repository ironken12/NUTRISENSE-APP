"""Child danger signs added after a paediatric review (December 2026).

Lower chest indrawing, noisy breathing (grunting or stridor), bluish / very pale / mottled skin, signs of dehydration,
a child who cannot be comforted, and fever in a baby under 3 months. Each behaves like the existing danger signs: it
opens an emergency case and alerts the Kader, whether it was tapped or typed, with or without AI consent.
"""
from datetime import date, timedelta
import uuid

import pytest

from app.ai import symptoms

NEW_SIGNS = ["chest_indrawing", "noisy_breathing", "blue_pale_skin", "dehydration", "inconsolable"]

TEXT = {
    "chest_indrawing": ["dadanya tertarik ke dalam saat bernapas", "ada tarikan dinding dada", "his lower chest pulls in when he breathes"],
    "noisy_breathing": ["napasnya ngorok", "anak merintih terus", "ada stridor", "napasnya berbunyi", "grunting when breathing"],
    "blue_pale_skin": ["bibirnya kebiruan", "badannya pucat sekali", "kulitnya belang-belang", "her lips look blue", "very pale and mottled"],
    "dehydration": ["jarang pipis dari kemarin", "tidak pipis seharian", "matanya cekung", "mulutnya kering sekali", "he hasn't peed all day"],
    "inconsolable": ["rewel terus tidak bisa ditenangkan", "menangis terus dari tadi", "she keeps crying and won't be comforted"],
}

LOOK_ALIKES = [
    ("pakai baju biru", "blue_pale_skin"), ("agak pucat", "blue_pale_skin"), ("kucing belang", "blue_pale_skin"),
    ("anak rewel", "inconsolable"), ("tidak ngorok", "noisy_breathing"), ("matanya tidak cekung", "dehydration"),
    ("sudah pipis", "dehydration"), ("dadanya tidak tertarik", "chest_indrawing"),
]


def _register(client, email, **consents):
    body = {"email": email, "password": "Secret123!", "full_name": "Ibu Test", "region_id": 3, "language": "id",
            "consent_data_processing": True, **consents}
    r = client.post("/api/auth/register", json=body)
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _child(client, h, age_days):
    birth = date.today() - timedelta(days=age_days)
    r = client.post("/api/children", headers=h, json={"name": f"Anak {uuid.uuid4().hex[:5]}", "sex": "male", "birth_date": birth.isoformat()})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _emergency_and_kader_alert(client, auth, cid, body):
    """The case is an emergency and the Kader got a DARURAT alert for it."""
    assert body["assessment"]["triage"]["urgency"] == "emergency"
    assert body["assessment"]["triage"]["actions"][0]["code"] == "go_facility_now"
    kader = auth("kader.oesapa@nutrisense.id")
    case = next(c for c in client.get("/api/cases", headers=kader).json() if c["child_id"] == cid)
    assert case["priority"] == "emergency" and case["urgency"] == "emergency"
    alert = next(n for n in client.get("/api/notifications", headers=kader).json() if (n["data"] or {}).get("case_id") == case["id"])
    assert alert["kind"] == "case_escalated" and alert["title"].startswith("DARURAT")


# --- Lexicon ----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("key,text", [(k, t) for k, texts in TEXT.items() for t in texts])
def test_free_text_is_recognised(key, text):
    assert key in symptoms.interpret_rules(text)["symptoms"]
    assert key in symptoms.danger_signs_for(symptoms.interpret_rules(text)["symptoms"], 365)


@pytest.mark.parametrize("text,key", LOOK_ALIKES)
def test_look_alikes_and_negation_are_not_danger(text, key):
    assert key not in symptoms.interpret_rules(text)["symptoms"]


def test_lethargy_keeps_its_key_with_the_new_label():
    assert symptoms.symptom_label("lethargy", "id") == "sangat lemah, sulit dibangunkan, atau tidak merespons"
    assert symptoms.symptom_label("lethargy", "en") == "very weak, hard to wake, or not responding"
    assert "lethargy" in symptoms.interpret_rules("anaknya tidak merespons")["symptoms"]


# --- Tap and free text, end to end: emergency case + Kader alert ---------------------------------------------------
@pytest.mark.parametrize("key", NEW_SIGNS)
@pytest.mark.parametrize("ai_consent", [True, False])
def test_tap_opens_an_emergency_case(client, auth, key, ai_consent):
    h = _register(client, f"tap-{uuid.uuid4().hex[:6]}@test.id", consent_ai_analysis=ai_consent)
    cid = _child(client, h, 400)  # 13 months, no measurement yet: the danger sign alone must reach the Kader
    r = client.post(f"/api/children/{cid}/symptoms", headers=h, json={"description": "", "symptoms": [key]})
    assert r.status_code == 201, r.text
    assert r.json()["report"]["danger_signs"] == [key]
    _emergency_and_kader_alert(client, auth, cid, r.json())


@pytest.mark.parametrize("key", NEW_SIGNS)
def test_free_text_opens_an_emergency_case(client, auth, key):
    h = _register(client, f"text-{uuid.uuid4().hex[:6]}@test.id", consent_ai_analysis=False)
    cid = _child(client, h, 400)
    r = client.post(f"/api/children/{cid}/symptoms", headers=h, json={"description": TEXT[key][0]})
    assert r.status_code == 201, r.text
    assert key in r.json()["report"]["danger_signs"]
    _emergency_and_kader_alert(client, auth, cid, r.json())


# --- Fever before 3 months -------------------------------------------------------------------------------------------
def test_infant_fever_age_rule():
    assert symptoms.danger_signs_for(["fever"], 60) == ["infant_fever"]
    assert symptoms.danger_signs_for(["fever"], 90) == ["infant_fever"]
    assert symptoms.danger_signs_for(["fever"], 91) == []
    assert symptoms.danger_signs_for(["fever"], 120) == []
    assert symptoms.danger_signs_for(["infant_fever"], 120) == []  # tapped by mistake for an older child: plain fever
    for text in ("demam", "badannya panas", "badannya hangat", "suhu tinggi"):
        assert symptoms.interpret(text, age_days=60)["danger_signs"] == ["infant_fever"], text
        assert symptoms.interpret(text, age_days=120)["danger_signs"] == [], text


@pytest.mark.parametrize("ai_consent", [True, False])
def test_demam_at_60_days_is_an_emergency(client, auth, ai_consent):
    h = _register(client, f"infant-{uuid.uuid4().hex[:6]}@test.id", consent_ai_analysis=ai_consent)
    cid = _child(client, h, 60)
    r = client.post(f"/api/children/{cid}/symptoms", headers=h, json={"description": "bayi saya umur 6 minggu badannya panas"})
    assert r.status_code == 201, r.text
    assert r.json()["report"]["danger_signs"] == ["infant_fever"]
    _emergency_and_kader_alert(client, auth, cid, r.json())
    r = client.post(f"/api/children/{cid}/symptoms", headers=h, json={"symptoms": ["infant_fever"]})  # the tile
    assert r.json()["report"]["danger_signs"] == ["infant_fever"]


def test_demam_at_120_days_is_not_a_danger_sign(client):
    h = _register(client, f"older-{uuid.uuid4().hex[:6]}@test.id")
    cid = _child(client, h, 120)
    r = client.post(f"/api/children/{cid}/symptoms", headers=h, json={"description": "demam"})
    assert r.status_code == 201
    assert r.json()["report"]["danger_signs"] == [] and "infant_fever" not in r.json()["report"]["symptoms"]


def test_catalog_lists_the_new_signs(client):
    cat = client.get("/api/symptoms/catalog").json()
    assert set(NEW_SIGNS) | {"infant_fever"} <= set(cat["danger_signs"]) and cat["infant_fever_days"] == 91


# --- Offline: the report is queued on the phone and sent later with its client_uuid ----------------------------------
def test_offline_report_of_a_new_sign_syncs_once(client, auth):
    h = _register(client, f"offline-{uuid.uuid4().hex[:6]}@test.id", consent_ai_analysis=False)
    cid = _child(client, h, 400)
    body = {"description": "", "symptoms": ["chest_indrawing"], "client_uuid": str(uuid.uuid4())}
    first = client.post(f"/api/children/{cid}/symptoms", headers=h, json=body)
    assert first.status_code == 201 and first.json()["report"]["danger_signs"] == ["chest_indrawing"]
    _emergency_and_kader_alert(client, auth, cid, first.json())
    again = client.post(f"/api/children/{cid}/symptoms", headers=h, json=body)  # the sync retries: no second report or case
    assert again.json()["duplicate"] is True
    kader = auth("kader.oesapa@nutrisense.id")
    assert sum(1 for c in client.get("/api/cases", headers=kader).json() if c["child_id"] == cid) == 1
