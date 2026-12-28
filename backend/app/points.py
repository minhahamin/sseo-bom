from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from .models import Ledger, User


def move(db: Session, user_id: int, amount: int, memo: str, key: str) -> bool:
    """잔액 변경과 원장 기록. 같은 key는 한 번만 반영한다. commit은 호출한 쪽에서 한다."""
    if db.scalar(select(Ledger.id).where(Ledger.user_id == user_id, Ledger.key == key)):
        return False
    query = update(User).where(User.id == user_id)
    if amount < 0:
        query = query.where(User.points >= -amount)
    if not db.execute(query.values(points=User.points + amount)).rowcount:
        raise HTTPException(409, "포인트가 부족합니다.")
    db.add(Ledger(user_id=user_id, amount=amount, memo=memo, key=key))
    db.flush()
    return True
