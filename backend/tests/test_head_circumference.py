"""Head circumference (December 2026): optional, WHO head circumference-for-age z-score (0-5 years), shown to health
workers only. It is not a risk-model input and does not change triage."""
from datetime import date, timedelta
import uuid

import pytest

from app.ai import growth

# WHO Child Growth Standards, head circumference-for-age (zhcage): month, median M and coefficient of variation S (L = 1)
WHO = [("male", 0, 34.4618, 0.03686), ("male", 24, 48.2515, 0.02821), ("male", 60, 50.7375, 0.02946),
       ("female", 0, 33.8787, 0.03496), ("female", 24, 47.1822, 0.02957), ("female", 60, 49.9229, 0.02850)]


@pytest.mark.parametrize("sex,month,m,s", WHO)
def test_who_reference_points(sex, month, m, s):
    assert growth.head_circumference_z(sex, month, m) == 0
    assert growth.head_circumference_z(sex, month, m * (1 - 2 * s)) == -2  # L = 1, so -2 SD is M(1 - 2S)
    assert growth.head_circumference_z(sex, month, m * (1 + 3 * s)) == 3


def test_who_published_sd_lines():
    # zhcage, boys at birth: -2 SD 31.9 cm, +2 SD 37.0 cm (rounded to 0.1 cm in the WHO table)
    assert growth.head_circumference_z("male", 0, 31.9) == pytest.approx(-2, abs=0.05)
    assert growth.head_circumference_z("male", 0, 37.0) == pytest.approx(2, abs=0.05)


def test_empty_or_out_of_range_gives_no_score():
    assert growth.head_circumference_z("male", 12, None) is None
    assert growth.head_circumference_z("female", 61.5, 49.0) is None
    assert growth.classify_hcz(None) is None
    assert growth.classify_hcz(-2.01) == "small" and growth.classify_hcz(-2.0) == "normal" and growth.classify_hcz(2.5) == "large"


def _caregiver(client):
    r = client.post("/api/auth/register", json={"email": f"hc-{uuid.uuid4().hex[:6]}@test.id", "password": "Secret123!",
                                                "full_name": "Ibu Test", "region_id": 3, "language": "id", "consent_data_processing": True})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _child(client, h, age_days, sex="male"):
    r = client.post("/api/children", headers=h, json={"name": "Anak HC", "sex": sex, "birth_date": (date.today() - timedelta(days=age_days)).isoformat()})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def test_empty_field_saves_as_before(client):
    h = _caregiver(client)
    cid = _child(client, h, 365)
    r = client.post(f"/api/children/{cid}/measurements", headers=h, json={"weight_kg": 9.6, "height_cm": 75.5, "position": "lying"})
    assert r.status_code == 201, r.text
    m = r.json()["measurement"]
    assert m["head_circumference_cm"] is None and m["hcz"] is None and m["hcz_class"] is None


def test_small_head_is_flagged_but_changes_neither_model_nor_triage(client):
    h = _caregiver(client)
    body = {"weight_kg": 9.6, "height_cm": 75.5, "position": "lying"}
    plain = client.post(f"/api/children/{_child(client, h, 365)}/measurements", headers=h, json=body).json()
    small = client.post(f"/api/children/{_child(client, h, 365)}/measurements", headers=h, json={**body, "head_circumference_cm": 41.0}).json()
    m = small["measurement"]
    assert m["head_circumference_cm"] == 41.0 and m["hcz"] < -2 and m["hcz_class"] == "small"
    a, b = plain["assessment"], small["assessment"]
    assert not any("head" in k or k == "hcz" for k in b["features"])
    assert (a["risk_level"], a["probabilities"], a["triage"]["urgency"], [x["code"] for x in a["triage"]["actions"]]) == \
           (b["risk_level"], b["probabilities"], b["triage"]["urgency"], [x["code"] for x in b["triage"]["actions"]])
    # and the listing returns it too
    listed = client.get(f"/api/children/{m['child_id']}/measurements", headers=h).json()
    assert listed[-1]["hcz_class"] == "small"


def test_implausible_value_is_refused(client):
    h = _caregiver(client)
    cid = _child(client, h, 365)
    r = client.post(f"/api/children/{cid}/measurements", headers=h, json={"weight_kg": 9.6, "height_cm": 75.5, "head_circumference_cm": 75})
    assert r.status_code == 422
