"""국세청 사업자등록정보 조회 (공공데이터포털). 키가 없으면 데모 모드."""
import os
from urllib.parse import unquote

import httpx
from fastapi import HTTPException

BASE = "https://api.odcloud.kr/api/nts-businessman/v1"

# 데모 모드에서만 쓰는 가짜 사업자: 번호 -> (개업일, 대표자, 상태코드)
DEMO = {
    "1000000001": ("20200101", "김광고", "01"),
    "1000000002": ("20210315", "이사장", "01"),
    "1000000003": ("20190701", "박폐업", "03"),
}


def demo_mode() -> bool:
    return not os.getenv("NTS_SERVICE_KEY")


def _post(path: str, body: dict) -> dict:
    try:
        response = httpx.post(f"{BASE}/{path}", json=body, timeout=10,
                              params={"serviceKey": unquote(os.environ["NTS_SERVICE_KEY"])})
        response.raise_for_status()
        data = response.json()
        if data.get("status_code") != "OK":
            raise ValueError(data.get("status_code"))
        return data["data"][0]
    except (httpx.HTTPError, ValueError, KeyError, IndexError):
        # 예외 문자열에는 인증키가 든 URL이 있어 밖으로 내보내지 않는다.
        raise HTTPException(503, "국세청 사업자 조회에 실패했습니다. 잠시 뒤 다시 시도하세요.") from None


def validate(number: str, open_date: str, owner: str) -> None:
    """진위확인과 영업 상태를 모두 통과해야 한다."""
    if demo_mode():
        found = DEMO.get(number)
        matched = found is not None and found[:2] == (open_date, owner)
        state = found[2] if matched else ""
    else:
        row = _post("validate", {"businesses": [{"b_no": number, "start_dt": open_date, "p_nm": owner}]})
        matched = row.get("valid") == "01"
        state = (row.get("status") or {}).get("b_stt_cd", "")
    if not matched:
        raise HTTPException(400, "국세청 등록 정보와 일치하지 않습니다.")
    if state != "01":
        raise HTTPException(400, "계속사업자만 인증할 수 있습니다.")


def check_active(number: str) -> None:
    if demo_mode():
        state = DEMO.get(number, ("", "", ""))[2]
    else:
        state = _post("status", {"b_no": [number]}).get("b_stt_cd", "")
    if state != "01":
        raise HTTPException(400, "휴업·폐업 상태의 사업자는 캠페인을 등록할 수 없습니다.")
