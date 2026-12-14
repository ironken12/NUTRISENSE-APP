"""Vaccines sent by the Puskesmas system (FHIR Immunization) fill in the child's digital Buku KIA by themselves."""
from datetime import date, timedelta

from app.services import facility_sync as FS
from app.services import vaccine_sync as VS

KEY = {"Authorization": "Bearer demo-puskesmas-oesapa-key"}
FHIR = "/api/integrations/fhir"


class _Facility:  # build_bundle only reads the name
    name = "Puskesmas Oesapa"


def _bundle(code, *doses):
    """doses: (immunization id, vaccine code, date)."""
    return VS.build_bundle(code, [{"external_id": i, "code": c, "given_at": d} for i, c, d in doses], _Facility)


def _baby(client, auth, months=3):
    h = auth("ibu.sarah@nutrisense.id")
    birth = date.today() - timedelta(days=int(months * 30.44))
    r = client.post("/api/children", headers=h, json={"name": "Vaksin Test", "sex": "female", "birth_date": birth.isoformat()})
    assert r.status_code == 201, r.text
    return h, r.json()["id"], birth


def _kia(client, h, cid):
    return {r["key"]: r for r in client.get(f"/api/children/{cid}/kia", headers=h).json()["immunization"]}


def test_mother_turns_sync_on_and_only_she_sees_the_code(client, auth):
    h, cid, _ = _baby(client, auth)
    assert client.get(f"/api/children/{cid}/link", headers=h).json() == {"enabled": False, "facility": None, "last_sync_at": None, "code": None}
    link = client.post(f"/api/children/{cid}/link", headers=h, json={"enabled": True}).json()
    assert link["enabled"] and link["code"].startswith("NS-")
    # Staff who can see the child never get the code; others cannot see the link at all.
    for who in ("doctor@nutrisense.id", "kader.oesapa@nutrisense.id"):
        r = client.get(f"/api/children/{cid}/link", headers=auth(who))
        assert r.status_code == 403 or r.json()["code"] is None
        assert client.post(f"/api/children/{cid}/link", headers=auth(who), json={"enabled": False}).status_code == 403
    assert client.get(f"/api/children/{cid}/kia", headers=h).json()["sync"]["enabled"] is True


def test_vaccines_fill_the_buku_kia_when_the_visit_is_complete(client, auth):
    h, cid, birth = _baby(client, auth)
    code = client.post(f"/api/children/{cid}/link", headers=h, json={"enabled": True}).json()["code"]
    d2 = birth + timedelta(days=62)
    # Part of the 2-month visit: received, but the visit is not marked done yet.
    r = client.post(FHIR, headers=KEY, json=_bundle(code, ("IMM-A1", "dpt-hb-hib-1", d2), ("IMM-A2", "polio-2", d2)))
    assert r.status_code == 201, r.text
    row = _kia(client, h, cid)["imm_2"]
    assert row["status"] != "done" and row["received"] == ["DPT-HB-Hib 1", "Polio 2"]
    # The rest a day later, one of them named only by text (as many systems send it).
    b = _bundle(code, ("IMM-A3", "pcv-1", d2 + timedelta(days=1)), ("IMM-A4", "rv-1", d2 + timedelta(days=1)))
    b["entry"][2]["resource"]["vaccineCode"] = {"text": "RV 1"}
    r = client.post(FHIR, headers=KEY, json=b)
    assert r.status_code == 201 and "imm_2" in r.json()["issue"][0]["diagnostics"]
    row = _kia(client, h, cid)["imm_2"]
    assert row["status"] == "done" and row["given_at"] == (d2 + timedelta(days=1)).isoformat()
    assert row["from_facility"] == "Puskesmas Oesapa" and row["recorded_by"] is None
    # The mother is told; nobody ticked anything.
    notes = client.get("/api/notifications", headers=h).json()
    notes = notes["items"] if isinstance(notes, dict) else notes
    assert any(n["kind"] == "kia_synced" for n in notes)
    # A resend updates, never duplicates.
    r = client.post(FHIR, headers=KEY, json=_bundle(code, ("IMM-A1", "dpt-hb-hib-1", d2)))
    assert r.status_code == 200 and _kia(client, h, cid)["imm_2"]["received"].count("DPT-HB-Hib 1") == 1
    # A dose entered in error is taken back, and the visit is open again.
    b = _bundle(code, ("IMM-A3", "pcv-1", d2))
    b["entry"][1]["resource"]["status"] = "entered-in-error"
    assert client.post(FHIR, headers=KEY, json=b).status_code == 200
    assert _kia(client, h, cid)["imm_2"]["status"] != "done"


def test_bad_or_unallowed_vaccine_messages_are_refused(client, auth):
    h, cid, birth = _baby(client, auth)
    code = client.post(f"/api/children/{cid}/link", headers=h, json={"enabled": True}).json()["code"]
    on = birth + timedelta(days=5)
    assert client.post(FHIR, json=_bundle(code, ("X1", "hb0", on))).status_code == 401  # no facility key
    b = _bundle(code, ("X1", "hb0", on))
    b["entry"][1]["resource"]["vaccineCode"] = {"text": "Vaksin X"}
    r = client.post(FHIR, headers=KEY, json=b)
    assert r.status_code == 422 and "Vaksin X" in r.json()["issue"][0]["diagnostics"]
    assert client.post(FHIR, headers=KEY, json=_bundle(code, ("X1", "hb0", birth - timedelta(days=3)))).status_code == 422
    assert client.post(FHIR, headers=KEY, json=_bundle("NS-ZZZZZZ", ("X1", "hb0", on))).status_code == 404
    # A pregnancy code cannot fill a child's book.
    assert client.post(FHIR, headers=KEY, json=_bundle("NS-7KQ2MP", ("X1", "hb0", on))).status_code == 422
    # The same Immunization id cannot be moved to another child.
    assert client.post(FHIR, headers=KEY, json=_bundle(code, ("SAME-1", "hb0", on))).status_code == 201
    h2, cid2, birth2 = _baby(client, auth)
    code2 = client.post(f"/api/children/{cid2}/link", headers=h2, json={"enabled": True}).json()["code"]
    assert client.post(FHIR, headers=KEY, json=_bundle(code2, ("SAME-1", "hb0", birth2 + timedelta(days=5)))).status_code == 409
    # Consent withdrawn: the old code stops at once.
    client.post(f"/api/children/{cid}/link", headers=h, json={"enabled": False})
    assert client.post(FHIR, headers=KEY, json=_bundle(code, ("X2", "bcg", on))).status_code == 403


def test_demo_portal_sends_vaccines_and_seeded_child_came_from_the_puskesmas(client, auth):
    h, cid, birth = _baby(client, auth, months=1.5)
    code = client.post(f"/api/children/{cid}/link", headers=h, json={"enabled": True}).json()["code"]
    doc = auth("doctor@nutrisense.id")
    facs = {f["name"]: f["id"] for f in client.get("/api/facilities", headers=doc).json()}
    assert any(v["key"] == "imm_1" for v in client.get("/api/facility-portal/vaccines", headers=doc).json())
    body = {"facility_id": facs["Puskesmas Oesapa"], "link_code": code, "vaccines": ["bcg", "polio-1"], "given_at": (birth + timedelta(days=31)).isoformat()}
    r = client.post("/api/facility-portal/immunization", headers=doc, json=body)
    assert r.status_code == 201, r.text
    assert r.json()["completed"] == ["imm_1"] and r.json()["child_name"] == "Vaksin Test"
    assert _kia(client, h, cid)["imm_1"]["from_facility"] == "Puskesmas Oesapa"
    assert client.post("/api/facility-portal/immunization", headers=auth("kader.oesapa@nutrisense.id"), json=body).status_code == 403
    assert client.post("/api/facility-portal/immunization", headers=doc, json={**body, "vaccines": ["nope"]}).status_code == 422
    # Adel's vaccines in the demo data arrived from Puskesmas Baumata.
    m = auth("ibu.maria@nutrisense.id")
    adel = next(c for c in client.get("/api/children", headers=m).json() if c["name"].startswith("Adel"))
    rows = _kia(client, m, adel["id"])
    done = [r for r in rows.values() if r["status"] == "done"]
    assert done and all(r["from_facility"] == "Puskesmas Baumata" for r in done)
    assert client.get(f"/api/children/{adel['id']}/link", headers=m).json()["code"] == "NS-AD4K2M"


def test_vaccine_codes_cover_the_buku_kia():
    assert set(VS.VACCINES) >= {"hb0", "bcg", "polio-1", "dpt-hb-hib-1", "pcv-3", "campak-rubela-2", "dpt-hb-hib-lanjutan"}
    assert VS.vaccine_code({"text": "dpt hb hib 1"}) == "dpt-hb-hib-1"
    assert VS.vaccine_code({"coding": [{"system": VS.VACCINE_SYSTEM, "code": "ipv-2"}]}) == "ipv-2"
    assert VS.vaccine_code({"text": "Influenza"}) is None
    assert FS.normalize_code("ns ad4k2m") == "NS-AD4K2M"
