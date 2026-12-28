import httpx
import pytest

from app import toss


@pytest.fixture
def keys(monkeypatch):
    monkeypatch.setenv("TOSS_CLIENT_KEY", "test_ck_dummy")
    monkeypatch.setenv("TOSS_SECRET_KEY", "test_sk_dummy")


@pytest.fixture
def approve(monkeypatch):
    calls = []

    def fake(url, json, **kwargs):
        calls.append((json, kwargs))
        return httpx.Response(200, json={"status": "DONE", "orderId": json["orderId"], "totalAmount": json["amount"]})

    monkeypatch.setattr(toss.httpx, "post", fake)
    return calls


def order(client, headers, amount=10000):
    return client.post("/api/points/orders", json={"amount": amount}, headers=headers).json()


def pay(client, headers, order_id, amount=10000, payment_key="pay_1"):
    body = {"payment_key": payment_key, "order_id": order_id, "amount": amount}
    return client.post("/api/points/confirm", json=body, headers=headers)


def points(client, headers):
    return client.get("/api/me", headers=headers).json()["points"]


def test_confirmed_payment_charges_once(client, login, keys, approve):
    ad = login("advertiser")
    before = points(client, ad)
    row = order(client, ad)
    assert row["client_key"] == "test_ck_dummy"
    assert pay(client, ad, row["order_id"]).status_code == 200
    assert pay(client, ad, row["order_id"]).status_code == 200  # 성공 화면 새로고침
    assert points(client, ad) == before + 10000 and len(approve) == 1
    assert approve[0][1]["headers"]["Idempotency-Key"] == row["order_id"]


def test_amount_and_owner_are_checked(client, login, keys, approve):
    ad = login("advertiser")
    before = points(client, ad)
    row = order(client, ad)
    assert pay(client, ad, row["order_id"], amount=1_000_000).status_code == 400
    assert pay(client, ad, "no-such-order-id").status_code == 404
    other = client.post("/api/signup", json={"username": "otherad", "password": "password1!", "name": "다른",
                                             "role": "advertiser"}).json()["token"]
    assert pay(client, {"Authorization": f"Bearer {other}"}, row["order_id"]).status_code == 404
    assert points(client, ad) == before and not approve


def test_rejected_payment_adds_nothing(client, login, keys, monkeypatch):
    monkeypatch.setattr(toss.httpx, "post", lambda *a, **k: httpx.Response(400, json={"message": "카드 거절"}))
    ad = login("advertiser")
    before = points(client, ad)
    res = pay(client, ad, order(client, ad)["order_id"])
    assert res.status_code == 400 and res.json()["detail"] == "카드 거절"
    assert points(client, ad) == before


def test_demo_charge_is_closed_when_keys_exist(client, login, keys):
    ad = login("advertiser")
    res = client.post("/api/points/charge", json={"amount": 10000, "request_id": "request-123"}, headers=ad)
    assert res.status_code == 409


def test_live_keys_are_refused(monkeypatch):
    monkeypatch.setenv("TOSS_CLIENT_KEY", "live_ck_x")
    monkeypatch.setenv("TOSS_SECRET_KEY", "live_sk_x")
    assert toss.client_key() == ""
