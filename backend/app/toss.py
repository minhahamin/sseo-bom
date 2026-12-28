"""토스페이먼츠 테스트 결제(결제창, API 개별 연동 키). 키가 없으면 데모 충전으로 동작한다."""
import os

import httpx
from fastapi import HTTPException

CONFIRM_URL = "https://api.tosspayments.com/v1/payments/confirm"


def client_key() -> str:
    """테스트 키 한 쌍이 있을 때만 값을 돌려준다. 실결제(live) 키는 받지 않는다."""
    client, secret = os.getenv("TOSS_CLIENT_KEY", ""), os.getenv("TOSS_SECRET_KEY", "")
    return client if client.startswith("test_ck_") and secret.startswith("test_sk_") else ""


def confirm(payment_key: str, order_id: str, amount: int) -> None:
    try:
        res = httpx.post(CONFIRM_URL, auth=(os.environ["TOSS_SECRET_KEY"], ""), timeout=30,
                         headers={"Idempotency-Key": order_id},
                         json={"paymentKey": payment_key, "orderId": order_id, "amount": amount})
        data = res.json()
    except (httpx.HTTPError, ValueError):
        raise HTTPException(502, "결제 확인이 지연되고 있습니다. 잠시 뒤 다시 시도해 주세요.") from None
    if res.status_code != 200:
        raise HTTPException(400, data.get("message") or "결제를 승인하지 못했습니다.")
    if data.get("status") != "DONE" or data.get("orderId") != order_id or data.get("totalAmount") != amount:
        raise HTTPException(400, "결제 정보가 주문과 일치하지 않습니다.")
