"""캠페인·신청의 상태 변화. 모든 함수는 잠금을 잡고 바꾼 뒤 호출한 쪽에서 commit한다."""
from datetime import datetime, timedelta

from fastapi import HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from . import penalty, points
from .models import Application, Campaign, Slot

ACTIVE = ("selected", "submitted")  # 자리를 차지하고 아직 끝나지 않은 상태
SELECT_DAYS, CHECK_DAYS, MAX_REJECT = 3, 5, 2


def lock(db: Session, campaign_id: int) -> Campaign:
    """트랜잭션의 첫 쓰기로 캠페인 행을 잠근다. 같은 캠페인의 변경은 한 줄로 선다."""
    if not db.execute(update(Campaign).where(Campaign.id == campaign_id)
                      .values(version=Campaign.version + 1)).rowcount:
        raise HTTPException(404, "캠페인을 찾을 수 없습니다.")
    return db.get(Campaign, campaign_id, populate_existing=True)


def apply(db: Session, campaign_id: int, blogger_id: int, message: str, shipping: dict | None = None,
          slot_id: int | None = None) -> Application:
    campaign = lock(db, campaign_id)
    penalty.check(db, blogger_id)
    if campaign.status != "open" or campaign.apply_deadline <= datetime.now():
        raise HTTPException(409, "모집 중인 캠페인이 아닙니다.")
    row = db.scalar(select(Application).where(Application.campaign_id == campaign_id,
                                              Application.blogger_id == blogger_id))
    if row:
        raise HTTPException(409, "이미 신청한 캠페인입니다. 취소한 뒤에는 다시 신청할 수 없습니다.")
    shipping = shipping or {}
    if campaign.kind != "delivery":
        shipping = {}
    elif not all(shipping.get(k, "").strip() for k in ("ship_name", "ship_phone", "ship_address")):
        raise HTTPException(400, "배송형은 받는 분, 연락처, 주소가 필요합니다.")
    row = Application(campaign_id=campaign_id, blogger_id=blogger_id, message=message, status="applied", **shipping)
    slot = None
    if campaign.kind == "class":
        slot = db.get(Slot, slot_id, populate_existing=True) if slot_id else None
        if not slot or slot.campaign_id != campaign_id:
            raise HTTPException(400, "참여할 시간대를 골라 주세요.")
        row.slot_id = slot.id
    if campaign.mode == "first":
        seat = slot or campaign
        if seat.selected_count < seat.capacity:
            _take(campaign, row, slot)
        else:
            row.status = "waitlisted"
    db.add(row)
    db.flush()
    return row


def _take(campaign: Campaign, row: Application, slot: Slot | None = None) -> None:
    campaign.selected_count += 1
    if slot:
        slot.selected_count += 1
    row.status, row.due_at = "selected", slot.review_due if slot else campaign.review_deadline


def _started(slot: Slot | None) -> bool:
    return slot is not None and slot.starts_at <= datetime.now()


def select_blogger(db: Session, application_id: int, advertiser_id: int) -> Application:
    row, campaign = _load(db, application_id)
    if campaign.advertiser_id != advertiser_id:
        raise HTTPException(404, "신청을 찾을 수 없습니다.")
    now = datetime.now()
    if campaign.status != "open" or campaign.mode != "pick" or row.status != "applied":
        raise HTTPException(409, "선정할 수 없는 상태입니다.")
    if now > campaign.apply_deadline + timedelta(days=SELECT_DAYS):
        raise HTTPException(409, "선정 기한이 지났습니다.")
    if campaign.selected_count >= campaign.capacity:
        raise HTTPException(409, "정원이 모두 찼습니다.")
    penalty.check(db, row.blogger_id)
    _take(campaign, row)
    return row


def _load(db: Session, application_id: int) -> tuple[Application, Campaign]:
    campaign_id = db.scalar(select(Application.campaign_id).where(Application.id == application_id))
    if campaign_id is None:
        raise HTTPException(404, "신청을 찾을 수 없습니다.")
    campaign = lock(db, campaign_id)
    return db.get(Application, application_id, populate_existing=True), campaign


def cancel(db: Session, application_id: int, blogger_id: int) -> Application:
    row, campaign = _load(db, application_id)
    if row.blogger_id != blogger_id:
        raise HTTPException(404, "신청을 찾을 수 없습니다.")
    if row.status not in ("applied", "waitlisted", "selected") or campaign.status != "open":
        raise HTTPException(409, "취소할 수 없는 상태입니다.")
    slot = db.get(Slot, row.slot_id, populate_existing=True) if row.slot_id else None
    if _started(slot):
        raise HTTPException(409, "이미 시작한 일정은 취소할 수 없습니다.")
    if row.revoke_reason:
        raise HTTPException(409, "광고주의 선정 취소를 심사 중입니다.")
    was_selected = row.status == "selected"
    row.status = "cancelled"
    if was_selected:
        penalty.give(db, blogger_id, "cancel_selected", f"app:{row.id}")
        _release(db, campaign, slot)
    return row


def _release(db: Session, campaign: Campaign, slot: Slot | None) -> None:
    """빈자리를 가장 오래 기다린 사람에게 넘긴다. 영구 정지된 계정은 건너뛴다."""
    campaign.selected_count -= 1
    if slot:
        slot.selected_count -= 1
    query = select(Application).where(Application.campaign_id == campaign.id, Application.status == "waitlisted")
    if slot:
        query = query.where(Application.slot_id == slot.id)
    if campaign.review_deadline <= datetime.now() or _started(slot):
        return
    for waiting in db.scalars(query.order_by(Application.id)):
        if not penalty.state(db, waiting.blogger_id)["permanent"]:
            _take(campaign, waiting, slot)
            return


def request_revoke(db: Session, application_id: int, advertiser_id: int, reason: str) -> Application:
    row, campaign = _load(db, application_id)
    if campaign.advertiser_id != advertiser_id:
        raise HTTPException(404, "신청을 찾을 수 없습니다.")
    if campaign.status != "open" or row.status != "selected" or row.revoke_reason or _started(row.slot):
        raise HTTPException(409, "선정 취소를 요청할 수 없는 상태입니다.")
    row.revoke_reason = reason
    return row


def decide_revoke(db: Session, application_id: int, justified: bool) -> Application:
    row, campaign = _load(db, application_id)
    if row.status != "selected" or not row.revoke_reason:
        raise HTTPException(409, "심사할 선정 취소 요청이 없습니다.")
    row.status = "revoked"
    if justified:
        _release(db, campaign, row.slot)
    else:  # 자리의 예치금은 블로거에게 보상으로 나가므로 다시 채우지 않는다
        campaign.held -= campaign.reward
        points.move(db, row.blogger_id, campaign.reward, f"선정 취소 보상: {campaign.title}", f"reward:{row.id}")
        penalty.give(db, campaign.advertiser_id, "unfair_revoke", f"app:{row.id}")
    return row


def submit(db: Session, application_id: int, blogger_id: int, url: str, body: str, photos: int,
           inspection: dict) -> Application:
    row, campaign = _load(db, application_id)
    if row.blogger_id != blogger_id:
        raise HTTPException(404, "신청을 찾을 수 없습니다.")
    if campaign.status != "open" or row.status != "selected":
        raise HTTPException(409, "리뷰를 제출할 수 없는 상태입니다.")
    if row.revoke_reason:
        raise HTTPException(409, "광고주의 선정 취소를 심사 중입니다.")
    if row.slot and not _started(row.slot):
        raise HTTPException(409, "참여한 뒤에 리뷰를 제출할 수 있습니다.")
    if row.due_at < datetime.now():
        raise HTTPException(409, "리뷰 제출 기한이 지났습니다.")
    row.status, row.review_url, row.review_body, row.photo_count = "submitted", url, body, photos
    row.inspection, row.submitted_at, row.reject_reason = inspection, datetime.now(), ""
    return row


def mark_absent(db: Session, application_id: int, advertiser_id: int) -> Application:
    row, campaign = _load(db, application_id)
    if campaign.advertiser_id != advertiser_id:
        raise HTTPException(404, "신청을 찾을 수 없습니다.")
    if campaign.status != "open" or row.status != "selected" or row.revoke_reason or not _started(row.slot):
        raise HTTPException(409, "일정이 시작된 뒤, 리뷰를 내기 전의 참여자만 불참 처리할 수 있습니다.")
    row.status = "noshow"
    penalty.give(db, row.blogger_id, "absent", f"app:{row.id}")
    return row


def approve(db: Session, application_id: int, advertiser_id: int | None) -> Application:
    """advertiser_id가 None이면 관리자 또는 자동 승인."""
    row, campaign = _load(db, application_id)
    if advertiser_id is not None and campaign.advertiser_id != advertiser_id:
        raise HTTPException(404, "신청을 찾을 수 없습니다.")
    if row.status != "submitted":
        raise HTTPException(409, "검수할 리뷰가 없습니다.")
    row.status = "approved"
    campaign.held -= campaign.reward
    points.move(db, row.blogger_id, campaign.reward, f"체험 보상: {campaign.title}", f"reward:{row.id}")
    return row


def reject(db: Session, application_id: int, advertiser_id: int | None, reason: str) -> Application:
    row, campaign = _load(db, application_id)
    if advertiser_id is not None:
        if campaign.advertiser_id != advertiser_id:
            raise HTTPException(404, "신청을 찾을 수 없습니다.")
        if row.reject_count >= MAX_REJECT:
            raise HTTPException(409, f"반려는 {MAX_REJECT}번까지입니다. 관리자에게 문의하세요.")
    if row.status != "submitted":
        raise HTTPException(409, "검수할 리뷰가 없습니다.")
    row.status, row.reject_reason = "selected", reason
    row.reject_count += 1
    row.due_at = max(row.due_at, datetime.now() + timedelta(days=3))  # 고칠 시간은 보장
    return row


def refund(db: Session, campaign: Campaign, memo: str) -> None:
    if campaign.held > 0:
        points.move(db, campaign.advertiser_id, campaign.held, f"{memo}: {campaign.title}", f"refund:{campaign.id}")
        campaign.held = 0


def cancel_campaign(db: Session, campaign_id: int, advertiser_id: int) -> Campaign:
    campaign = lock(db, campaign_id)
    if campaign.advertiser_id != advertiser_id:
        raise HTTPException(404, "캠페인을 찾을 수 없습니다.")
    if campaign.status not in ("pending", "open"):
        raise HTTPException(409, "취소할 수 없는 상태입니다.")
    rows = db.scalars(select(Application).where(Application.campaign_id == campaign_id)).all()
    active = [r for r in rows if r.status in ACTIVE]
    if active:
        penalty.give(db, advertiser_id, "cancel_campaign", f"campaign:{campaign.id}")
    for row in active:  # 이미 선정된 사람에게는 보상을 지급한다
        campaign.held -= campaign.reward
        points.move(db, row.blogger_id, campaign.reward, f"취소 보상: {campaign.title}", f"reward:{row.id}")
    for row in rows:
        if row.status in (*ACTIVE, "applied", "waitlisted"):
            row.status = "dropped"
    campaign.status = "cancelled"
    refund(db, campaign, "캠페인 취소 환급")
    return campaign


def run_due(db: Session, now: datetime | None = None) -> dict:
    """기한이 지난 일을 처리한다. 여러 번 실행해도 결과가 같다."""
    now = now or datetime.now()
    done = {"noshow": 0, "auto_approved": 0, "closed": 0}
    for campaign_id in db.scalars(select(Campaign.id).where(Campaign.status == "open")).all():
        db.commit()
        campaign = lock(db, campaign_id)
        if campaign.status != "open":
            continue
        rows = db.scalars(select(Application).where(Application.campaign_id == campaign_id)
                          .execution_options(populate_existing=True)).all()
        for row in rows:
            if row.status == "selected" and not row.revoke_reason and row.due_at < now:
                row.status = "noshow"
                penalty.give(db, row.blogger_id, "noshow", f"app:{row.id}")
                done["noshow"] += 1
            elif row.status == "submitted" and row.submitted_at + timedelta(days=CHECK_DAYS) < now:
                approve(db, row.id, None)
                penalty.give(db, campaign.advertiser_id, "late_check", f"app:{row.id}")
                done["auto_approved"] += 1
        db.flush()
        select_end = campaign.apply_deadline + timedelta(days=SELECT_DAYS if campaign.mode == "pick" else 0)
        busy = db.scalar(select(func.count()).select_from(Application).where(
            Application.campaign_id == campaign_id, Application.status.in_(ACTIVE)))
        if select_end < now and not busy:
            if campaign.mode == "pick" and campaign.selected_count == 0 and any(r.status == "applied" for r in rows):
                penalty.give(db, campaign.advertiser_id, "no_selection", f"campaign:{campaign.id}")
            for row in rows:
                if row.status in ("applied", "waitlisted"):
                    row.status = "dropped"
            campaign.status = "closed"
            refund(db, campaign, "모집 종료 환급")
            done["closed"] += 1
    db.commit()
    return done
