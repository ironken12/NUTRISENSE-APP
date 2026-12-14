"""Child vaccines from the Puskesmas, received as HL7 FHIR R4 Immunization and filled into the digital Buku KIA.

How it works (the same steps as antenatal check-ups, see facility_sync):
1. On the child's Buku KIA page the mother turns on "Sinkron dari Puskesmas" (her consent) and gets a code such as
   ``NS-AD4K2M`` for that child.
2. At the immunisation session she shows the code (or its QR); the facility's system stores it as an identifier on
   the child's Patient record.
3. After the session the system POSTs a FHIR Bundle (one Patient + one or more Immunization) to
   ``/api/integrations/fhir`` with the facility's API key.
4. NutriSense finds the child by the code, checks the consent, stores each dose once (a resend updates it), and marks
   a Buku KIA visit (e.g. "2 months: DPT-HB-Hib 1, Polio 2, PCV 1, RV 1") done when all of its vaccines have arrived.
   The mother is told. Nobody has to tick anything by hand.

Vaccine codes: a NutriSense code system with one code per Buku KIA dose (``dpt-hb-hib-1``); the dose name as text
("DPT-HB-Hib 1") is accepted too. Mapping to KFA/SATUSEHAT vaccine codes is still to do (docs/FACILITY_INTEGRATION.md).
"""
from __future__ import annotations

import re
import uuid
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..ai import kia
from ..models import Child, ChildImmunization, FacilityLinkCode, HealthFacility, KiaRecord
from .common import audit, notify
from . import facility_sync as FS
from .facility_sync import (_FHIR_ID, FACILITY_TZ, LINK_SYSTEM, LOCAL, MAX_ENTRIES, SyncError, _codings, _dict,
                            _list, _points_to, normalize_code)

VACCINE_SYSTEM = f"{LOCAL}/CodeSystem/kia-vaccine"


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def _flat(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


# Every dose in the Buku KIA schedule: code -> (KIA visit key, name as printed in the book).
VACCINES = {_slug(v): (item["key"], v) for item in kia.IMMUNIZATION for v in item["vaccines"]}
_BY_TEXT = {_flat(name): code for code, (_, name) in VACCINES.items()}
VISIT_VACCINES = {item["key"]: list(item["vaccines"]) for item in kia.IMMUNIZATION}


def vaccine_code(concept) -> str | None:
    """Our code for a vaccineCode: by the NutriSense code, else by the dose name as text or display."""
    cc = _dict(concept)
    for c in _codings(cc):
        if c.get("system") == VACCINE_SYSTEM and c.get("code") in VACCINES:
            return c["code"]
    for words in [cc.get("text")] + [c.get("display") for c in _codings(cc)]:
        if isinstance(words, str) and _flat(words) in _BY_TEXT:
            return _BY_TEXT[_flat(words)]
    return None


# ---------- the family code, for the children ----------
# Vaccines use the mother's family code (FS.family_code), the same one she shows for her pregnancy. Her consent covers
# all her children at once, children registered later included; switching it off stops it for all of them.

def connect_family(db: Session, caregiver_id: int) -> str:
    code = FS.family_code(db, caregiver_id)
    for c in db.scalars(select(Child).where(Child.caregiver_id == caregiver_id)).all():
        c.facility_sync, c.link_code = True, code
    return code


def disconnect_family(db: Session, caregiver_id: int) -> None:
    kids = db.scalars(select(Child).where(Child.caregiver_id == caregiver_id)).all()
    codes = {c.link_code for c in kids if c.link_code}
    for c in kids:
        c.facility_sync, c.link_code = False, None
    db.flush()
    for code in codes:
        FS.release_code(db, code)


def family_is_connected(db: Session, caregiver_id: int) -> bool:
    return db.scalar(select(Child.id).where(Child.caregiver_id == caregiver_id, Child.facility_sync.is_(True))) is not None


def _first(name: str | None) -> str:
    return _flat((name or "").split(" ")[0])


def _child_for(db: Session, link_code: str, who: dict | None = None) -> Child:
    """The child behind a code. A family code can cover several children: the Patient's birthDate (and name, for twins)
    picks the one. A birthDate that fits none of them is refused, so a wrong code never lands on another child."""
    who = who or {}
    code = normalize_code(link_code)
    kids = db.scalars(select(Child).where(Child.link_code == code)).all()
    on = [c for c in kids if c.facility_sync]
    if not on:
        if kids or db.scalar(select(FacilityLinkCode.id).where(FacilityLinkCode.code == code)) is not None:
            raise SyncError(403, "The mother has not allowed her children's vaccines to be shared with this code (consent "
                                 "withdrawn, a new code made, or only her pregnancy is shared). Ask her for her current code")
        raise SyncError(404, "No child with this link code")
    if who.get("birth_date"):
        on = [c for c in on if c.birth_date == who["birth_date"]]
        if not on:
            raise SyncError(404, f"No child born on {who['birth_date'].isoformat()} shares this code: check the code and "
                                 "Patient.birthDate")
    if len(on) > 1 and who.get("name"):
        named = [c for c in on if _first(c.name) == _first(who["name"])]
        on = named or on
    if len(on) > 1:
        raise SyncError(422, f"This family code covers {len(on)} children: send the child's Patient.birthDate "
                             "(and Patient.name for twins)")
    return on[0]


# ---------- FHIR in ----------
def is_immunization_bundle(bundle) -> bool:
    return isinstance(bundle, dict) and any(
        isinstance(e, dict) and _dict(e.get("resource")).get("resourceType") == "Immunization" for e in _list(bundle.get("entry")))


def _occurrence(r: dict) -> date:
    when = r.get("occurrenceDateTime")
    hint = "Immunization.occurrenceDateTime must be the date the dose was given, e.g. 2026-10-01 or 2026-10-01T09:30:00+08:00"
    if not isinstance(when, str) or not when:
        raise SyncError(422, hint)
    try:
        if len(when) == 10:
            return date.fromisoformat(when)
        dt = datetime.fromisoformat(when)
    except ValueError:
        raise SyncError(422, hint)
    if dt.tzinfo is not None and dt.utcoffset() == timedelta(0):
        dt = dt.astimezone(FACILITY_TZ)
    return dt.date()


def parse_bundle(bundle) -> tuple[str, list[dict], dict]:
    """The child's link code and the doses from an immunisation Bundle."""
    try:
        return _parse(bundle)
    except SyncError:
        raise
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError) as e:
        raise SyncError(422, f"The Bundle is not well-formed FHIR ({type(e).__name__})") from e


def _patient_who(patient: dict) -> dict:
    """The child's birth date and name from the Patient, used to pick the child under a family code."""
    who = {}
    bd = patient.get("birthDate")
    if bd is not None:
        try:
            who["birth_date"] = date.fromisoformat(str(bd)[:10])
        except ValueError:
            raise SyncError(422, "Patient.birthDate must be a date such as 2025-04-12")
    for n in _list(patient.get("name")):
        if isinstance(n, dict):
            text = n.get("text") or " ".join(str(g) for g in _list(n.get("given")))
            if text:
                who["name"] = str(text)[:80]
                break
    return who


def _parse(bundle) -> tuple[str, list[dict], dict]:
    if not isinstance(bundle, dict) or bundle.get("resourceType") != "Bundle":
        raise SyncError(422, "Expected a FHIR Bundle")
    entries = _list(bundle.get("entry"))
    if len(entries) > MAX_ENTRIES:
        raise SyncError(413, f"Too many entries ({len(entries)}); send at most {MAX_ENTRIES}")
    res = [(e.get("fullUrl"), e["resource"]) for e in entries if isinstance(e, dict) and isinstance(e.get("resource"), dict)]
    patients = [x for x in res if x[1].get("resourceType") == "Patient"]
    if len(patients) != 1:
        raise SyncError(422, f"The Bundle must hold exactly one Patient, the child (found {len(patients)})")
    p_url, patient = patients[0]
    code = next((i["value"] for i in _list(patient.get("identifier")) if isinstance(i, dict) and i.get("system") == LINK_SYSTEM
                 and isinstance(i.get("value"), str) and i["value"].strip()), None)
    if not code:
        raise SyncError(422, f"Patient needs an identifier with system {LINK_SYSTEM} (the family's NutriSense code)")
    who = _patient_who(patient)
    doses, seen = [], set()
    for _, r in res:
        if r.get("resourceType") != "Immunization":
            continue
        rid = r.get("id")
        if not isinstance(rid, str) or not _FHIR_ID.fullmatch(rid):
            raise SyncError(422, "Immunization.id is required: the facility's own id for this dose (1-64 letters, digits, '-' or '.'). "
                                 "Sending the same id again updates the dose")
        if rid in seen:
            raise SyncError(422, f"Immunization id {rid} appears twice in the Bundle")
        seen.add(rid)
        ref = _dict(r.get("patient")).get("reference")
        if not ref or not _points_to(ref, p_url, patient):
            raise SyncError(422, f"Immunization {rid}: patient must point to the Patient in this Bundle")
        st = r.get("status")
        if st not in ("completed", "not-done", "entered-in-error"):
            raise SyncError(422, f"Immunization {rid}: status must be completed, not-done or entered-in-error")
        if st == "not-done":
            continue  # a dose that was not given changes nothing in the Buku KIA
        vc = vaccine_code(r.get("vaccineCode"))
        if vc is None:
            shown = _dict(r.get("vaccineCode")).get("text") or next((c.get("display") or c.get("code") for c in _codings(r.get("vaccineCode"))), "?")
            raise SyncError(422, f"Immunization {rid}: vaccine '{shown}' is not in the Buku KIA schedule. Use a code from "
                                 f"{VACCINE_SYSTEM} (e.g. dpt-hb-hib-1) or the dose name as printed in the Buku KIA")
        performer = next((_dict(x.get("actor")).get("display") for x in _list(r.get("performer"))
                          if isinstance(x, dict) and _dict(x.get("actor")).get("display")), None)
        doses.append({"external_id": rid, "code": vc, "removed": st == "entered-in-error",
                      "given_at": None if st == "entered-in-error" else _occurrence(r),
                      "performer": str(performer)[:120] if performer else None})
    if not doses and not seen:
        raise SyncError(422, "The Bundle holds no Immunization")
    return code, doses, who


def ingest(db: Session, facility: HealthFacility, link_code: str, doses: list[dict], actor=None, who: dict | None = None) -> dict:
    """Store the doses for the child behind `link_code` and update the Buku KIA. All or nothing: one bad dose and
    nothing is stored. Returns counts and the visits now complete."""
    child = _child_for(db, link_code, who)
    today = datetime.now(FACILITY_TZ).date() + timedelta(days=1)  # a dose given today in eastern Indonesia
    for d in doses:
        if d["given_at"] is not None and not (child.birth_date <= d["given_at"] <= today):
            raise SyncError(422, f"Immunization {d['external_id']}: date {d['given_at'].isoformat()} is before the child's birth "
                                 "or in the future: check the date or the code")
    stored = created = removed = 0
    touched: set[str] = set()
    for d in doses:
        row = db.scalar(select(ChildImmunization).where(ChildImmunization.facility_id == facility.id,
                                                        ChildImmunization.external_id == d["external_id"]))
        if row is not None and row.child_id != child.id:
            raise SyncError(409, f"Immunization id {d['external_id']} was already used for another child")
        if d["removed"]:
            if row is not None:
                touched.add(row.item_key)
                db.delete(row)
                removed += 1
            continue
        key, name = VACCINES[d["code"]]
        if row is None:
            row = ChildImmunization(child_id=child.id, facility_id=facility.id, external_id=d["external_id"])
            db.add(row)
            created += 1
        elif row.item_key != key:
            touched.add(row.item_key)
        row.vaccine, row.item_key, row.given_at, row.performer = name, key, d["given_at"], d["performer"]
        row.received_at = datetime.now(timezone.utc)
        touched.add(key)
        stored += 1
    db.flush()
    completed = [k for k in sorted(touched) if _refresh_visit(db, child, k, facility)]
    child.linked_facility_id = facility.id
    child.last_sync_at = datetime.now(timezone.utc)
    if created:
        first = child.name.split(" ")[0]
        notify(db, child.caregiver_id, "kia_synced", {"id": "Data imunisasi dari Puskesmas masuk", "en": "Vaccines from the Puskesmas are in"},
               {"id": f"{facility.name} mengirim imunisasi {first}. Buku KIA digital sudah terisi, Bunda tidak perlu mencatatnya.",
                "en": f"{facility.name} sent {first}'s vaccines. The digital Buku KIA is filled in; you do not need to record them."},
               child_id=child.id)
    audit(db, actor, "facility_immunization_received", "child", child.id, facility_id=facility.id, stored=stored, removed=removed,
          completed=",".join(completed))
    return {"child": child, "stored": stored, "created": created, "removed": removed, "completed": completed}


def _refresh_visit(db: Session, child: Child, key: str, facility: HealthFacility) -> bool:
    """A KIA visit is done when all of its vaccines have arrived (dated by the last one). A record someone made by hand
    is kept; the facility's dose dates replace its date, since they are the official record."""
    got = db.scalars(select(ChildImmunization).where(ChildImmunization.child_id == child.id, ChildImmunization.item_key == key)).all()
    names = {g.vaccine for g in got}
    rec = db.scalar(select(KiaRecord).where(KiaRecord.child_id == child.id, KiaRecord.item_key == key))
    if set(VISIT_VACCINES[key]) <= names:
        when = max(g.given_at for g in got)
        fac = next((g.facility_id for g in got if g.given_at == when), facility.id)
        if rec is None:
            db.add(KiaRecord(child_id=child.id, item_key=key, given_at=when, facility_id=fac))
        else:
            rec.given_at, rec.facility_id = when, fac
        return True
    if rec is not None and rec.facility_id is not None:
        # A dose was withdrawn or moved: the visit is no longer complete from the facility's data.
        if rec.recorded_by_id is None:
            db.delete(rec)
        else:
            rec.facility_id = None
    return False


def received(db: Session, child_id: int) -> dict[str, list[dict]]:
    """Doses received per KIA visit, for the Buku KIA screen."""
    out: dict[str, list[dict]] = {}
    rows = db.scalars(select(ChildImmunization).where(ChildImmunization.child_id == child_id).order_by(ChildImmunization.given_at)).all()
    for r in rows:
        out.setdefault(r.item_key, []).append({"vaccine": r.vaccine, "given_at": r.given_at.isoformat(), "facility_id": r.facility_id})
    return out


# ---------- FHIR out (the demo portal builds what a SIMPUS system would send) ----------
def build_bundle(link_code: str, doses: list[dict], facility: HealthFacility, birth_date: date | None = None, name: str | None = None) -> dict:
    patient_url = f"urn:uuid:{uuid.uuid4()}"
    patient = {"resourceType": "Patient", "identifier": [{"system": LINK_SYSTEM, "value": link_code}]}
    if name:
        patient["name"] = [{"text": name}]
    if birth_date:
        patient["birthDate"] = birth_date.isoformat()
    entries = [{"fullUrl": patient_url, "resource": patient}]
    for d in doses:
        _, name = VACCINES[d["code"]]
        entries.append({"fullUrl": f"urn:uuid:{uuid.uuid4()}", "resource": {
            "resourceType": "Immunization", "id": d["external_id"], "status": "completed",
            "vaccineCode": {"coding": [{"system": VACCINE_SYSTEM, "code": d["code"], "display": name}], "text": name},
            "patient": {"reference": patient_url},
            "occurrenceDateTime": d["given_at"].isoformat(),
            **({"performer": [{"actor": {"display": d["performer"]}}]} if d.get("performer") else {}),
            "location": {"display": facility.name}}})
    return {"resourceType": "Bundle", "type": "collection", "timestamp": datetime.now(timezone.utc).isoformat(), "entry": entries}
