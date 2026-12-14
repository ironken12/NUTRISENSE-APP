"""A kept demo database (the online demo) is seeded once. Demo data added later reaches it through upgrade_demo."""
import tempfile
from pathlib import Path

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models import Child, ChildImmunization, FacilityLinkCode, KiaRecord, Pregnancy, User
from app.seed import seed_if_empty, upgrade_demo


def _old_demo():
    """A fresh demo database, turned back into what the version before the family code seeded."""
    engine = create_engine(f"sqlite:///{Path(tempfile.mkdtemp()) / 'old.db'}")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False)()
    assert seed_if_empty(db)
    maria = db.scalar(select(User).where(User.email == "ibu.maria@nutrisense.id"))
    preg = db.scalar(select(Pregnancy).where(Pregnancy.mother_id == maria.id))
    code = db.scalar(select(FacilityLinkCode).where(FacilityLinkCode.code == "NS-7KQ2MP"))
    code.user_id, code.pregnancy_id = None, preg.id
    for im in db.scalars(select(ChildImmunization)).all():
        db.delete(im)
    for c in db.scalars(select(Child)).all():
        c.facility_sync, c.link_code, c.linked_facility_id, c.last_sync_at = False, None, None, None
    for r in db.scalars(select(KiaRecord)).all():
        r.facility_id, r.recorded_by_id = None, None
    db.commit()
    return db, maria


def test_an_old_demo_gets_the_family_code_and_vaccines_once():
    db, maria = _old_demo()
    assert upgrade_demo(db)
    kids = {c.name: c for c in db.scalars(select(Child).where(Child.caregiver_id == maria.id)).all()}
    adel, budi = kids["Adel Fanggidae"], kids["Budi Fanggidae"]
    assert adel.facility_sync and budi.facility_sync and adel.link_code == budi.link_code == "NS-7KQ2MP"
    assert adel.last_sync_at is not None and budi.last_sync_at is None
    assert db.scalar(select(FacilityLinkCode).where(FacilityLinkCode.code == "NS-7KQ2MP")).user_id == maria.id
    assert db.scalars(select(ChildImmunization).where(ChildImmunization.child_id == adel.id)).all()
    adel_imm = db.scalars(select(KiaRecord).where(KiaRecord.child_id == adel.id, KiaRecord.item_key.like("imm_%"))).all()
    assert adel_imm and all(r.facility_id and r.recorded_by_id is None for r in adel_imm)
    budi_recs = db.scalars(select(KiaRecord).where(KiaRecord.child_id == budi.id)).all()
    assert budi_recs and all(r.recorded_by_id == budi.kader_id for r in budi_recs)
    assert not upgrade_demo(db)  # once only


def test_a_fresh_demo_and_a_mother_who_switched_off_are_left_alone():
    db, maria = _old_demo()
    db.scalar(select(FacilityLinkCode).where(FacilityLinkCode.code == "NS-7KQ2MP")).revoked_at = maria.created_at
    db.commit()
    assert not upgrade_demo(db)
    assert not db.scalar(select(ChildImmunization.id).limit(1))
    engine = create_engine(f"sqlite:///{Path(tempfile.mkdtemp()) / 'new.db'}")
    Base.metadata.create_all(engine)
    fresh = sessionmaker(bind=engine, autoflush=False)()
    assert seed_if_empty(fresh) and not upgrade_demo(fresh)
