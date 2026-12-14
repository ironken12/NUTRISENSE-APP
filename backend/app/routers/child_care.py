"""Buku KIA for the child: immunisation / vitamin A / deworming schedule, the ASI eksklusif tracker (0-5 months),
and the family's local services (next posyandu, Puskesmas phone and distance, 119)."""
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..ai import kia
from ..database import get_db
from ..deps import get_child, get_current_user
from ..models import BreastfeedingLog, Child, Consent, HealthFacility, KiaRecord, Region, User
from ..schemas import AsiIn, KiaBulkIn, KiaIn
from ..services import vaccine_sync as VS
from ..services.common import audit, notify
from ..services.local import facility, next_posyandu

router = APIRouter(prefix="/api", tags=["buku KIA"])

ASI_OTHER = {"water", "formula", "honey", "rice_water", "food", "other"}


def _given(db: Session, child_id: int) -> dict[str, date]:
    return {r.item_key: r.given_at for r in db.scalars(select(KiaRecord).where(KiaRecord.child_id == child_id)).all()}


def _view(db: Session, child: Child) -> dict:
    """The schedule, with who recorded each item, so a mother sees what the Kader or midwife filled in for her."""
    recs = db.scalars(select(KiaRecord).where(KiaRecord.child_id == child.id)).all()
    s = kia.schedule(child.birth_date, {r.item_key: r.given_at for r in recs})
    ids = {r.recorded_by_id for r in recs if r.recorded_by_id}
    users = {u.id: u for u in db.scalars(select(User).where(User.id.in_(ids))).all()} if ids else {}
    by = {r.item_key: users.get(r.recorded_by_id) for r in recs}
    fids = {r.facility_id for r in recs if r.facility_id}
    facs = {f.id: f.name for f in db.scalars(select(HealthFacility).where(HealthFacility.id.in_(fids))).all()} if fids else {}
    from_fac = {r.item_key: facs.get(r.facility_id) for r in recs if r.facility_id}
    got = VS.received(db, child.id)
    for group in ("immunization", "vitamin_a", "deworming"):
        for row in s[group]:
            u = by.get(row["key"])
            row["recorded_by"] = {"id": u.id, "name": u.full_name, "role": u.role} if u else None
            row["from_facility"] = from_fac.get(row["key"])  # filled in automatically by the Puskesmas system
            if group == "immunization":
                row["received"] = [x["vaccine"] for x in got.get(row["key"], [])]  # doses the Puskesmas sent so far
    s["sync"] = _link(db, child)
    return s


def _link(db: Session, child: Child) -> dict:
    fac = db.get(HealthFacility, child.linked_facility_id) if child.linked_facility_id else None
    return {"enabled": bool(child.facility_sync), "facility": fac.name if fac else None,
            "last_sync_at": child.last_sync_at.isoformat() if child.last_sync_at else None}


@router.get("/children/{child_id}/kia")
def kia_schedule(child_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    child = get_child(child_id, db, user)
    return _view(db, child)


@router.post("/children/{child_id}/kia")
def kia_mark(child_id: int, body: KiaIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    child = get_child(child_id, db, user)
    if body.item_key not in kia.ALL_KEYS:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Unknown KIA item")
    on = body.given_at or date.today()
    if on > date.today() or on < child.birth_date:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Date must be between birth and today")
    r = db.scalar(select(KiaRecord).where(KiaRecord.child_id == child.id, KiaRecord.item_key == body.item_key))
    if r is None:
        db.add(KiaRecord(child_id=child.id, item_key=body.item_key, given_at=on, recorded_by_id=user.id))
    else:
        r.given_at = on
    audit(db, user, "kia_record", "child", child.id, item=body.item_key)
    db.commit()
    return _view(db, child)


class _LinkIn(BaseModel):
    enabled: bool


@router.get("/children/{child_id}/link")
def child_link(child_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    child = get_child(child_id, db, user)
    out = _link(db, child)
    out["code"] = child.link_code if child.facility_sync and user.id == child.caregiver_id else None  # only the mother sees it
    out["children"] = [c.name.split(" ")[0] for c in db.scalars(select(Child).where(Child.caregiver_id == child.caregiver_id)
                                                                 .order_by(Child.birth_date)).all()]
    return out


@router.post("/children/{child_id}/link")
def set_child_link(child_id: int, body: _LinkIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """The mother's consent: allow the Puskesmas to send her children's vaccines, with her family code (the same code as
    for her pregnancy). One consent covers all her children, and children registered later. Off stops it for all of
    them at once; the family code itself is withdrawn when nothing else uses it, so turning on again gives a new one."""
    child = get_child(child_id, db, user)
    if user.id != child.caregiver_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the child's parent can connect the Buku KIA to a health facility")
    if body.enabled:
        VS.connect_family(db, user.id)
    else:
        VS.disconnect_family(db, user.id)
    for c in db.scalars(select(Child).where(Child.caregiver_id == user.id)).all():
        db.add(Consent(user_id=user.id, child_id=c.id, scope="facility_sync_kia", granted=body.enabled))
    audit(db, user, "facility_link_kia", "child", child.id, enabled=body.enabled, family=True)
    db.commit()
    return child_link(child_id, user, db)


@router.post("/children/{child_id}/kia/bulk")
def kia_mark_many(child_id: int, body: KiaBulkIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Mark several items at once as given on schedule (each on its target date), e.g. "all vaccines so far, as in the
    paper Buku KIA". Items not yet due, unknown keys and items already recorded are left alone."""
    child = get_child(child_id, db, user)
    today = date.today()
    s = kia.schedule(child.birth_date, _given(db, child.id), today)
    open_rows = {r["key"]: r for g in ("immunization", "vitamin_a", "deworming") for r in s[g] if r["status"] in ("due", "overdue")}
    added = []
    for key in dict.fromkeys(body.item_keys):
        r = open_rows.get(key)
        if r is None:
            continue
        on = min(max(date.fromisoformat(r["target_date"]), child.birth_date), today)
        db.add(KiaRecord(child_id=child.id, item_key=key, given_at=on, recorded_by_id=user.id))
        added.append(key)
    if added:
        audit(db, user, "kia_record_bulk", "child", child.id, items=",".join(added))
        db.commit()
    return _view(db, child)


@router.delete("/children/{child_id}/kia/{item_key}")
def kia_undo(child_id: int, item_key: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    child = get_child(child_id, db, user)
    r = db.scalar(select(KiaRecord).where(KiaRecord.child_id == child.id, KiaRecord.item_key == item_key))
    if r:
        db.delete(r)
        db.commit()
    return _view(db, child)


def asi_view(db: Session, child: Child, today: date | None = None) -> dict:
    today = today or date.today()
    logs = {g.day: g for g in db.scalars(select(BreastfeedingLog).where(BreastfeedingLog.child_id == child.id)).all()}
    rows = [{"day": d.isoformat(), "asi_only": g.asi_only, "feeds": g.feeds, "other": g.other or []} for d, g in sorted(logs.items())]
    week = []
    for i in range(6, -1, -1):
        d = today - timedelta(days=i)
        g = logs.get(d)
        week.append({"day": d.isoformat(), "asi_only": g.asi_only if g else None, "feeds": g.feeds if g else None})
    streak, d = 0, today if today in logs else today - timedelta(days=1)
    while d in logs and logs[d].asi_only:
        streak, d = streak + 1, d - timedelta(days=1)
    t = logs.get(today)
    return {**kia.asi_status(child.birth_date, rows, today), "week": week, "streak": streak,
            "today": {"asi_only": t.asi_only, "feeds": t.feeds, "other": t.other or []} if t else None}


@router.get("/children/{child_id}/asi")
def asi_get(child_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return asi_view(db, get_child(child_id, db, user))


@router.post("/children/{child_id}/asi")
def asi_log(child_id: int, body: AsiIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """One day of the ASI tracker. Anything besides breast milk (water, formula, honey...) ends exclusive breastfeeding."""
    child = get_child(child_id, db, user)
    day = body.day or date.today()
    if day > date.today() or day < child.birth_date or (date.today() - day).days > 30:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Day must be within the last 30 days")
    other = [o for o in body.other if o in ASI_OTHER] if not body.asi_only else []
    g = db.scalar(select(BreastfeedingLog).where(BreastfeedingLog.child_id == child.id, BreastfeedingLog.day == day))
    if g is None:
        g = BreastfeedingLog(child_id=child.id, day=day)
        db.add(g)
    g.asi_only, g.feeds, g.other, g.client_uuid = body.asi_only, body.feeds, other, body.client_uuid
    in_window = kia.asi_status(child.birth_date, [], day)["in_window"]
    if in_window and not body.asi_only:
        if child.exclusive_breastfeeding is not False and child.kader_id:
            notify(db, child.kader_id, "asi", {"id": "ASI eksklusif terputus", "en": "Exclusive breastfeeding interrupted"},
                   {"id": f"{child.name} diberi selain ASI sebelum 6 bulan. Kunjungi untuk konseling menyusui.",
                    "en": f"{child.name} was given something besides breast milk before 6 months. Visit for breastfeeding counselling."},
                   child_id=child.id)
        child.exclusive_breastfeeding = False
    elif in_window and child.exclusive_breastfeeding is None:
        child.exclusive_breastfeeding = True
    db.commit()
    return asi_view(db, child)


@router.get("/local")
def local_services(region_id: int | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """The family's nearest Puskesmas (phone, distance), the ambulance number (119) and the next posyandu day."""
    region = db.get(Region, region_id) if region_id else user.region
    return {"region": region.name if region else None, "facility": facility(region), "posyandu": next_posyandu(region)}
