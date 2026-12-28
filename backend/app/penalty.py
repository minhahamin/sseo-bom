from datetime import datetime, timedelta

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import Penalty

RULES = {  # 코드: (대상, 점수, 설명)
    "noshow": ("blogger", 3, "리뷰 기한 초과"),
    "absent": ("blogger", 3, "클래스·행사 불참"),
    "cancel_selected": ("blogger", 1, "선정 후 취소"),
    "cancel_campaign": ("advertiser", 3, "선정자가 있는 캠페인 취소"),
    "unfair_revoke": ("advertiser", 1, "타당하지 않은 선정 취소"),
    "no_selection": ("advertiser", 1, "선정 기한 안에 선정하지 않음"),
    "late_check": ("advertiser", 1, "리뷰 검수 기한 초과"),
}
WINDOW, LIMIT, BAN = timedelta(days=90), 3, timedelta(days=30)
NOSHOW_RULES, NOSHOW_LIMIT = ("noshow", "absent"), 3  # 기간 제한 없이 누적


def give(db: Session, user_id: int, rule: str, ref: str) -> None:
    if not db.scalar(select(Penalty.id).where(Penalty.user_id == user_id, Penalty.rule == rule, Penalty.ref == ref)):
        db.add(Penalty(user_id=user_id, rule=rule, ref=ref, points=RULES[rule][1]))
        db.flush()


def state(db: Session, user_id: int) -> dict:
    rows = db.scalars(select(Penalty).where(
        Penalty.user_id == user_id, Penalty.cancelled.is_(False), Penalty.created_at > datetime.now() - WINDOW
    ).order_by(Penalty.created_at.desc())).all()
    score = sum(r.points for r in rows)
    until = rows[0].created_at + BAN if score >= LIMIT else None
    noshows = db.scalar(select(func.count()).select_from(Penalty).where(
        Penalty.user_id == user_id, Penalty.cancelled.is_(False), Penalty.rule.in_(NOSHOW_RULES)))
    return {"score": score, "limit": LIMIT, "banned_until": until if until and until > datetime.now() else None,
            "noshows": noshows, "noshow_limit": NOSHOW_LIMIT, "permanent": noshows >= NOSHOW_LIMIT}


def check(db: Session, user_id: int) -> None:
    current = state(db, user_id)
    if current["permanent"]:
        raise HTTPException(403, f"노쇼가 {NOSHOW_LIMIT}번 쌓여 영구 정지된 계정입니다.")
    if until := current["banned_until"]:
        raise HTTPException(403, f"패널티로 {until:%Y-%m-%d}까지 이용이 제한됩니다.")
