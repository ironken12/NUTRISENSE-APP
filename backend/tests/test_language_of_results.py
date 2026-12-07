"""An AI result is shown in the reader's language, whatever language it was made in (e.g. seeded in Indonesian,
read by a lecturer who switched the app to English)."""


def _budi(client, h):
    kids = client.get("/api/children", headers=h).json()
    return next(c for c in kids if c["name"].startswith("Budi"))["latest_assessment"]


def test_seeded_result_follows_the_readers_language(client, auth):
    h = auth("ibu.maria@nutrisense.id")
    try:
        a_id = _budi(client, h)
        assert any("Tingkat risiko" in r["text"] or "Tinggi badan" in r["text"] for r in a_id["reasons"])
        assert client.patch("/api/auth/me", json={"language": "en"}, headers=h).status_code == 200
        a_en = _budi(client, h)
        assert a_en["id"] == a_id["id"] and len(a_en["reasons"]) == len(a_id["reasons"])
        assert [r["code"] for r in a_en["reasons"]] == [r["code"] for r in a_id["reasons"]]
        assert not any("Tingkat risiko" in r["text"] or "Tinggi badan" in r["text"] for r in a_en["reasons"])
        assert any("Risk level raised" in r["text"] or "Height" in r["text"] for r in a_en["reasons"])
        # The advice (what to do next) too, and the same decisions in both languages.
        assert a_en["triage"]["urgency"] == a_id["triage"]["urgency"]
        assert [x["code"] for x in a_en["triage"]["actions"]] == [x["code"] for x in a_id["triage"]["actions"]]
        assert not any("Kader akan" in x["text"] for x in a_en["triage"]["actions"])
        # The language copy is internal: it is not sent to the app.
        assert "i18n" not in a_en["triage"] and "lang" not in a_en["triage"]
    finally:
        client.patch("/api/auth/me", json={"language": "id"}, headers=h)


def test_notifications_follow_the_readers_language(client, auth):
    h = auth("kader.oesapa@nutrisense.id")
    try:
        before = client.get("/api/notifications", headers=h).json()
        assert before and all("i18n" not in n["data"] for n in before)
        assert client.patch("/api/auth/me", json={"language": "en"}, headers=h).status_code == 200
        after = client.get("/api/notifications", headers=h).json()
        assert [n["id"] for n in after] == [n["id"] for n in before]
        changed = [(a, b) for a, b in zip(before, after) if a["title"] != b["title"]]
        assert changed, "at least one seeded notification should switch to English"
        assert not any("Risiko tinggi" in n["title"] or "Berlaku" in n["body"] for n in after)
        assert all("i18n" not in n["data"] for n in after)
    finally:
        client.patch("/api/auth/me", json={"language": "id"}, headers=h)


def test_nutrition_plan_follows_the_readers_language(client, auth):
    h = auth("ibu.maria@nutrisense.id")
    try:
        kids = client.get("/api/children", headers=h).json()
        budi = next(c for c in kids if c["name"].startswith("Budi"))
        p_id = client.get(f"/api/children/{budi['id']}/nutrition-plan", headers=h).json()
        assert client.patch("/api/auth/me", json={"language": "en"}, headers=h).status_code == 200
        p_en = client.get(f"/api/children/{budi['id']}/nutrition-plan", headers=h).json()
        assert p_en["id"] == p_id["id"]
        assert p_en["tips"] != p_id["tips"]
        assert any("breastfeed" in t.lower() or "meals" in t.lower() or "animal" in t.lower() for t in p_en["tips"])
        assert "i18n" not in p_en and "lang" not in p_en
    finally:
        client.patch("/api/auth/me", json={"language": "id"}, headers=h)
