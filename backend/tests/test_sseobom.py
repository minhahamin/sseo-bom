import base64
import io
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

from PIL import Image
from sqlalchemy import func, select

from app import ai, service
from app.db import SessionLocal
from app.models import Application, Campaign, Penalty, Slot, User

def png() -> str:
    out = io.BytesIO()
    Image.new("RGBA", (40, 30), "red").save(out, "PNG")
    return "data:image/png;base64," + base64.b64encode(out.getvalue()).decode()


SHIP = {"ship_name": "받는이", "ship_phone": "010-0000-0000", "ship_address": "가상시 가상로 1"}
CAMPAIGN = {"kind": "online", "product_url": "https://example.com/item", "notice": "가상 이용 안내입니다.", "thumbnail": png(), "title": "테스트 캠페인", "category": "생활", "description": "설명은 열 글자를 넘깁니다.",
            "guide": "가이드는 열 글자를 넘깁니다.", "keywords": ["랜턴"], "mode": "first", "capacity": 1,
            "reward": 5000, "apply_days": 3, "review_days": 7}
REVIEW = {"url": "https://example.com/post", "body": "랜턴을 제공받아 써 본 후기입니다. 밝고 가볍습니다.",
          "photo_count": 3, "disclosed": True}


def opened(client, login, **change):
    ad, admin = login("advertiser"), login("admin")
    res = client.post("/api/campaigns", json=CAMPAIGN | change, headers=ad)
    assert res.status_code == 201, res.text
    cid = res.json()["id"]
    assert client.post(f"/api/admin/campaigns/{cid}/approve", headers=admin).status_code == 200
    return cid


def apply(client, headers, cid):
    res = client.post(f"/api/campaigns/{cid}/apply", json={}, headers=headers)
    assert res.status_code == 201, res.text
    return res.json()


def me(client, headers):
    return client.get("/api/me", headers=headers).json()


def test_concurrent_apply_never_exceeds_capacity(client, login):
    cid = opened(client, login, capacity=10)
    with SessionLocal() as db:
        users = [User(username=f"load{i}", name="부하", role="blogger", password_hash="x$x") for i in range(100)]
        db.add_all(users)
        db.commit()
        ids = [u.id for u in users]

    def one(uid):
        with SessionLocal() as db:
            row = service.apply(db, cid, uid, "")
            db.commit()
            return row.status

    with ThreadPoolExecutor(30) as pool:
        results = list(pool.map(one, ids))
    assert results.count("selected") == 10 and results.count("waitlisted") == 90
    with SessionLocal() as db:
        assert db.get(Campaign, cid).selected_count == 10


def test_double_click_applies_once(client, login):
    cid, headers = opened(client, login), login("blogger1")
    with ThreadPoolExecutor(8) as pool:
        codes = list(pool.map(
            lambda _: client.post(f"/api/campaigns/{cid}/apply", json={}, headers=headers).status_code, range(8)))
    assert codes.count(201) == 1 and codes.count(409) == 7
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(Application).where(Application.campaign_id == cid)) == 1


def test_cancel_promotes_first_waiting(client, login):
    cid = opened(client, login)
    b1, b2, b3 = login("blogger1"), login("blogger2"), login("blogger3")
    first = apply(client, b1, cid)
    apply(client, b2, cid)
    apply(client, b3, cid)
    assert client.post(f"/api/applications/{first['id']}/cancel", headers=b1).status_code == 200
    assert client.get("/api/my/applications", headers=b2).json()[0]["status"] == "selected"
    assert client.get("/api/my/applications", headers=b3).json()[0]["status"] == "waitlisted"
    assert me(client, b1)["penalty"]["score"] == 1


def test_review_approval_pays_once(client, login):
    cid, b1, ad = opened(client, login), login("blogger1"), login("advertiser")
    row = apply(client, b1, cid)
    assert client.post(f"/api/applications/{row['id']}/review", json=REVIEW, headers=b1).status_code == 200
    assert client.post(f"/api/applications/{row['id']}/approve", headers=ad).status_code == 200
    assert client.post(f"/api/applications/{row['id']}/approve", headers=ad).status_code == 409
    assert me(client, b1)["points"] == 5000


def test_disclosure_is_required(client, login):
    cid, b1 = opened(client, login), login("blogger1")
    row = apply(client, b1, cid)
    res = client.post(f"/api/applications/{row['id']}/review", json=REVIEW | {"disclosed": False}, headers=b1)
    assert res.status_code == 422


def test_noshow_penalty_bans_and_refunds_once(client, login):
    cid, b1 = opened(client, login), login("blogger3")
    apply(client, b1, cid)
    later = datetime.now() + timedelta(days=60)
    with SessionLocal() as db:
        service.run_due(db, later)
        service.run_due(db, later)
    ledger = client.get("/api/points", headers=login("advertiser")).json()
    mine = [r["amount"] for r in ledger if r["memo"] == f"모집 종료 환급: {CAMPAIGN['title']}"]
    assert mine == [CAMPAIGN["reward"]]
    state = me(client, b1)["penalty"]
    assert state["score"] == 3 and state["banned_until"]
    other = opened(client, login)
    assert client.post(f"/api/campaigns/{other}/apply", json={}, headers=b1).status_code == 403


def test_advertiser_cancel_compensates_and_penalizes(client, login):
    ad, b1 = login("advertiser"), login("blogger1")
    before = me(client, ad)["points"]
    cid = opened(client, login, capacity=2)
    apply(client, b1, cid)
    assert client.post(f"/api/campaigns/{cid}/cancel", headers=ad).status_code == 200
    assert me(client, b1)["points"] == 5000
    after = me(client, ad)
    assert after["points"] == before - 5000 and after["penalty"]["banned_until"]
    assert client.post("/api/campaigns", json=CAMPAIGN, headers=ad).status_code == 403


def test_unchecked_review_is_auto_approved(client, login):
    cid, b1 = opened(client, login), login("blogger1")
    row = apply(client, b1, cid)
    client.post(f"/api/applications/{row['id']}/review", json=REVIEW, headers=b1)
    with SessionLocal() as db:
        service.run_due(db, datetime.now() + timedelta(days=6))
    assert me(client, b1)["points"] == 5000
    assert me(client, login("advertiser"))["penalty"]["score"] == 1


def signup(client, username):
    res = client.post("/api/signup", json={"username": username, "password": "demo1234!", "name": "새광고",
                                           "role": "advertiser"})
    return {"Authorization": f"Bearer {res.json()['token']}"}


def test_business_verification(client, login):
    new = signup(client, "newad")
    assert client.post("/api/campaigns", json=CAMPAIGN, headers=new).status_code == 403
    base = {"business_name": "가게", "business_number": "1000000002", "owner_name": "이사장", "open_date": "20210315"}
    assert client.post("/api/business", json=base | {"owner_name": "다른사람"}, headers=new).status_code == 400
    closed = base | {"business_number": "1000000003", "owner_name": "박폐업", "open_date": "20190701"}
    assert client.post("/api/business", json=closed, headers=new).status_code == 400
    assert client.post("/api/business", json=base, headers=new).json()["verified"]
    assert client.post("/api/business", json=base, headers=signup(client, "newad2")).status_code == 409


def test_charge_is_idempotent_and_hold_needs_balance(client, login):
    new = signup(client, "newad")
    body = {"amount": 10000, "request_id": "same-request-1"}
    client.post("/api/points/charge", json=body, headers=new)
    assert client.post("/api/points/charge", json=body, headers=new).json()["points"] == 10000
    ad = login("advertiser")
    res = client.post("/api/campaigns", json=CAMPAIGN | {"capacity": 1000, "reward": 1_000_000}, headers=ad)
    assert res.status_code == 409


def test_other_users_data_is_hidden(client, login):
    cid = opened(client, login)
    row = apply(client, login("blogger1"), cid)
    b2, new = login("blogger2"), signup(client, "newad")
    assert client.post(f"/api/applications/{row['id']}/cancel", headers=b2).status_code == 404
    assert client.get(f"/api/my/campaigns/{cid}/applications", headers=new).status_code == 404
    assert client.get("/api/admin/pending", headers=new).status_code == 403


def test_thumbnail_is_required_and_reencoded(client, login):
    ad = login("advertiser")
    missing = {k: v for k, v in CAMPAIGN.items() if k != "thumbnail"}
    assert client.post("/api/campaigns", json=missing, headers=ad).status_code == 422
    fake = "data:image/png;base64," + base64.b64encode(b"<svg onload=alert(1)>").decode()
    assert client.post("/api/campaigns", json=CAMPAIGN | {"thumbnail": fake}, headers=ad).status_code == 400
    created = client.post("/api/campaigns", json=CAMPAIGN, headers=ad).json()
    image = client.get(created["thumbnail_url"])
    assert image.headers["content-type"] == "image/jpeg"
    assert Image.open(io.BytesIO(image.content)).size == (800, 600)


def test_kind_requires_its_own_fields(client, login):
    ad = login("advertiser")
    for change in ({"kind": "visit", "address": ""}, {"kind": "takeout", "address": "가상시 가상로 1"}, {"kind": "online", "notice": ""}):
        assert client.post("/api/campaigns", json=CAMPAIGN | change, headers=ad).status_code == 422


def test_shipping_is_shown_only_after_selection(client, login):
    cid = opened(client, login, kind="delivery", mode="pick")
    b1, ad = login("blogger1"), login("advertiser")
    assert client.post(f"/api/campaigns/{cid}/apply", json={}, headers=b1).status_code == 400
    row = client.post(f"/api/campaigns/{cid}/apply", json=SHIP, headers=b1).json()
    url = f"/api/my/campaigns/{cid}/applications"
    assert "ship_address" not in client.get(url, headers=ad).json()[0]
    selected = client.post(f"/api/applications/{row['id']}/select", headers=ad).json()
    assert "ship_address" not in selected
    assert client.get(url, headers=ad).json()[0]["ship_address"] == SHIP["ship_address"]


def class_campaign(client, login, *capacities):
    slots = [{"starts_at": (datetime.now() + timedelta(days=10 + i)).isoformat(timespec="minutes"), "capacity": c}
             for i, c in enumerate(capacities)]
    cid = opened(client, login, kind="class", address="가상시 가상로 1", slots=slots)
    detail = client.get(f"/api/campaigns/{cid}").json()
    assert detail["capacity"] == sum(capacities)
    return cid, [s["id"] for s in detail["slots"]]


def start_slot(slot_id):
    with SessionLocal() as db:
        db.get(Slot, slot_id).starts_at = datetime.now() - timedelta(hours=1)
        db.commit()


def join(client, headers, cid, slot_id):
    res = client.post(f"/api/campaigns/{cid}/apply", json={"slot_id": slot_id}, headers=headers)
    assert res.status_code == 201, res.text
    return res.json()


def test_concurrent_apply_respects_each_slot(client, login):
    cid, slots = class_campaign(client, login, 3, 5)
    with SessionLocal() as db:
        users = [User(username=f"load{i}", name="부하", role="blogger", password_hash="x$x") for i in range(60)]
        db.add_all(users)
        db.commit()
        ids = [u.id for u in users]

    def one(pair):
        i, uid = pair
        with SessionLocal() as db:
            row = service.apply(db, cid, uid, "", slot_id=slots[i % 2])
            db.commit()
            return row.slot_id, row.status

    with ThreadPoolExecutor(30) as pool:
        results = list(pool.map(one, enumerate(ids)))
    assert results.count((slots[0], "selected")) == 3 and results.count((slots[1], "selected")) == 5
    with SessionLocal() as db:
        assert [db.get(Slot, s).selected_count for s in slots] == [3, 5]


def test_waiting_list_is_per_slot(client, login):
    cid, (early, late) = class_campaign(client, login, 1, 1)
    b1, b2, b3, b4 = (login(f"blogger{i}") for i in range(1, 5))
    first = join(client, b1, cid, early)
    join(client, b2, cid, late)
    join(client, b3, cid, late)
    join(client, b4, cid, early)
    client.post(f"/api/applications/{first['id']}/cancel", headers=b1)
    assert client.get("/api/my/applications", headers=b4).json()[0]["status"] == "selected"
    assert client.get("/api/my/applications", headers=b3).json()[0]["status"] == "waitlisted"


def test_class_needs_a_slot_and_attendance(client, login):
    cid, (slot,) = class_campaign(client, login, 1)
    b3, ad = login("blogger3"), login("advertiser")
    assert client.post(f"/api/campaigns/{cid}/apply", json={}, headers=b3).status_code == 400
    row = join(client, b3, cid, slot)
    url = f"/api/applications/{row['id']}"
    assert client.post(f"{url}/review", json=REVIEW, headers=b3).status_code == 409
    assert client.post(f"{url}/absent", headers=ad).status_code == 409
    start_slot(slot)
    assert client.post(f"{url}/cancel", headers=b3).status_code == 409
    assert client.post(f"{url}/absent", headers=b3).status_code == 403
    assert client.post(f"{url}/absent", headers=ad).json()["status"] == "noshow"
    assert me(client, b3)["penalty"]["score"] == 3


def test_class_schedule_must_follow_apply_deadline(client, login):
    ad = login("advertiser")
    soon = [{"starts_at": (datetime.now() + timedelta(days=1)).isoformat(timespec="minutes"), "capacity": 1}]
    change = {"kind": "class", "address": "가상시 가상로 1"}
    assert client.post("/api/campaigns", json=CAMPAIGN | change | {"slots": soon}, headers=ad).status_code == 400
    assert client.post("/api/campaigns", json=CAMPAIGN | change, headers=ad).status_code == 422


REASON = {"reason": "블로그가 운영 중단되어 리뷰를 게시할 수 없습니다."}


def revoke_setup(client, login):
    cid = opened(client, login)
    b3, b4, ad = login("blogger3"), login("blogger4"), login("advertiser")
    row = apply(client, b3, cid)
    apply(client, b4, cid)
    url = f"/api/applications/{row['id']}"
    assert client.post(f"{url}/revoke", json=REASON, headers=ad).status_code == 200
    assert client.post(f"{url}/cancel", headers=b3).status_code == 409
    assert client.post(f"{url}/review", json=REVIEW, headers=b3).status_code == 409
    return cid, row["id"], b3, b4, ad


def status_of(client, headers):
    return client.get("/api/my/applications", headers=headers).json()[0]["status"]


def test_justified_revoke_promotes_without_penalty(client, login):
    _, app_id, b3, b4, ad = revoke_setup(client, login)
    res = client.post(f"/api/admin/revokes/{app_id}/justified", headers=login("admin"))
    assert res.status_code == 200
    assert (status_of(client, b3), status_of(client, b4)) == ("revoked", "selected")
    assert me(client, ad)["penalty"]["score"] == 0 and me(client, b3)["points"] == 0


def test_unjustified_revoke_pays_blogger_and_penalizes(client, login):
    cid, app_id, b3, b4, ad = revoke_setup(client, login)
    admin = login("admin")
    assert client.post(f"/api/admin/revokes/{app_id}/unjustified", headers=ad).status_code == 403
    assert client.post(f"/api/admin/revokes/{app_id}/unjustified", headers=admin).status_code == 200
    assert client.post(f"/api/admin/revokes/{app_id}/unjustified", headers=admin).status_code == 409
    assert me(client, b3)["points"] == 5000
    state = me(client, ad)["penalty"]
    assert state["score"] == 1 and not state["banned_until"]
    assert status_of(client, b4) == "waitlisted"
    with SessionLocal() as db:
        assert db.get(Campaign, cid).held == 0


def test_pending_revoke_is_not_a_noshow(client, login):
    _, _, b3, _, _ = revoke_setup(client, login)
    with SessionLocal() as db:
        service.run_due(db, datetime.now() + timedelta(days=60))
    assert me(client, b3)["penalty"]["noshows"] == 0


def test_third_noshow_bans_permanently(client, login):
    b3, ad = login("blogger3"), login("advertiser")
    uid = me(client, b3)["id"]
    with SessionLocal() as db:
        old = datetime.now() - timedelta(days=400)
        db.add_all([Penalty(user_id=uid, rule="noshow", ref=f"old{i}", points=3, created_at=old) for i in range(2)])
        db.commit()
    assert not me(client, b3)["penalty"]["permanent"]
    cid, (slot,) = class_campaign(client, login, 1)
    row = join(client, b3, cid, slot)
    start_slot(slot)
    client.post(f"/api/applications/{row['id']}/absent", headers=ad)
    state = me(client, b3)["penalty"]
    assert state["noshows"] == 3 and state["permanent"]
    other = opened(client, login)
    res = client.post(f"/api/campaigns/{other}/apply", json={}, headers=b3)
    assert res.status_code == 403 and "영구" in res.json()["detail"]


def test_delivery_needs_a_web_product_link(client, login):
    ad = login("advertiser")
    for url in ("", "javascript:alert(1)"):
        body = CAMPAIGN | {"kind": "delivery", "product_url": url}
        assert client.post("/api/campaigns", json=body, headers=ad).status_code == 422
    body = CAMPAIGN | {"kind": "delivery"}
    assert client.post("/api/campaigns", json=body, headers=ad).json()["product_url"] == CAMPAIGN["product_url"]
    assert client.post("/api/campaigns", json=CAMPAIGN, headers=ad).json()["product_url"] == ""


def test_third_unfair_revoke_restricts_advertiser(client, login):
    ad, admin, b3 = login("advertiser"), login("admin"), login("blogger3")
    for count in (1, 2, 3):
        row = apply(client, b3, opened(client, login))
        client.post(f"/api/applications/{row['id']}/revoke", json=REASON, headers=ad)
        client.post(f"/api/admin/revokes/{row['id']}/unjustified", headers=admin)
        state = me(client, ad)["penalty"]
        assert state["score"] == count and bool(state["banned_until"]) == (count == 3)
    assert client.post("/api/campaigns", json=CAMPAIGN, headers=ad).status_code == 403


def test_guide_images_keep_ratio_and_are_limited(client, login):
    ad = login("advertiser")
    res = client.post("/api/campaigns", json=CAMPAIGN | {"guide_images": [png()] * 4}, headers=ad)
    assert res.status_code == 422
    created = client.post("/api/campaigns", json=CAMPAIGN | {"guide_images": [png()] * 2}, headers=ad).json()
    assert len(created["guide_images"]) == 2
    picture = client.get(created["guide_images"][0])
    assert Image.open(io.BytesIO(picture.content)).size == (40, 30)


def test_disclosure_must_be_near_the_start():
    def ok(body):
        return next(c["ok"] for c in ai.inspect_review("가이드", [], body, 3)["checks"] if "대가성" in c["label"])
    assert ok("[협찬] 제품을 제공받아 작성했습니다. " + "후기 " * 200)
    assert not ok("후기 " * 200 + "제품을 제공받아 작성했습니다.")
    assert not ok("체험단 후기입니다. " + "후기 " * 200)


def test_history_is_paged_by_ten(client):
    new = signup(client, "pager")
    for i in range(23):
        client.post("/api/points/charge", json={"amount": 1000 + i, "request_id": f"paging-{i:03}"}, headers=new)
    first = client.get("/api/points", headers=new)
    last = client.get("/api/points?page=3", headers=new)
    assert first.headers["X-Total-Count"] == "23"
    assert [len(first.json()), len(last.json())] == [10, 3]
    assert first.json()[0]["amount"] == 1022 and last.json()[-1]["amount"] == 1000
    assert client.get("/api/points?page=9", headers=new).json() == []
    assert client.get("/api/points?page=0", headers=new).status_code == 422
