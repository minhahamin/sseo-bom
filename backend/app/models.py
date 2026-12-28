import secrets
from datetime import datetime

from sqlalchemy import JSON, ForeignKey, LargeBinary, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True)
    password_hash: Mapped[str] = mapped_column(String(200))
    name: Mapped[str] = mapped_column(String(50))
    role: Mapped[str] = mapped_column(String(20))  # blogger | advertiser | admin
    points: Mapped[int] = mapped_column(default=0)
    blog_url: Mapped[str] = mapped_column(String(200), default="")
    business_number: Mapped[str | None] = mapped_column(String(10), unique=True)
    business_name: Mapped[str] = mapped_column(String(100), default="")
    owner_name: Mapped[str] = mapped_column(String(50), default="")
    verified_at: Mapped[datetime | None]


class AuthToken(Base):
    __tablename__ = "auth_tokens"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    expires_at: Mapped[datetime]


class Campaign(Base):
    __tablename__ = "campaigns"
    id: Mapped[int] = mapped_column(primary_key=True)
    advertiser_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(100))
    category: Mapped[str] = mapped_column(String(20))
    description: Mapped[str] = mapped_column(Text)
    guide: Mapped[str] = mapped_column(Text)
    keywords: Mapped[list] = mapped_column(JSON, default=list)
    mode: Mapped[str] = mapped_column(String(10))  # first | pick
    kind: Mapped[str] = mapped_column(String(10))  # visit | delivery | class | online
    address: Mapped[str] = mapped_column(String(200), default="")  # 방문형, 클래스·행사형
    notice: Mapped[str] = mapped_column(String(500), default="")  # 이용 안내
    product_url: Mapped[str] = mapped_column(String(300), default="")  # 배송형 상품 페이지
    thumbnail: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
    thumbnail_key: Mapped[str] = mapped_column(String(40), unique=True, default=lambda: secrets.token_urlsafe(16))
    capacity: Mapped[int]
    reward: Mapped[int]
    held: Mapped[int] = mapped_column(default=0)  # 예치 중인 포인트
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)  # pending|open|rejected|cancelled|closed
    selected_count: Mapped[int] = mapped_column(default=0)
    apply_deadline: Mapped[datetime]
    review_deadline: Mapped[datetime]
    version: Mapped[int] = mapped_column(default=0)  # 잠금용
    created_at: Mapped[datetime] = mapped_column(default=datetime.now)
    advertiser: Mapped[User] = relationship()
    slots: Mapped[list["Slot"]] = relationship(order_by="Slot.starts_at", cascade="all, delete-orphan")
    images: Mapped[list["GuideImage"]] = relationship(order_by="GuideImage.id", cascade="all, delete-orphan")


class GuideImage(Base):
    """광고주가 올리는 안내 이미지."""
    __tablename__ = "guide_images"
    id: Mapped[int] = mapped_column(primary_key=True)
    campaign_id: Mapped[int] = mapped_column(ForeignKey("campaigns.id"), index=True)
    data: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
    key: Mapped[str] = mapped_column(String(40), unique=True, default=lambda: secrets.token_urlsafe(16))


class Slot(Base):
    """클래스·행사형의 시간대. 정원은 시간대마다 따로 센다."""
    __tablename__ = "slots"
    id: Mapped[int] = mapped_column(primary_key=True)
    campaign_id: Mapped[int] = mapped_column(ForeignKey("campaigns.id"), index=True)
    starts_at: Mapped[datetime]
    review_due: Mapped[datetime]
    capacity: Mapped[int]
    selected_count: Mapped[int] = mapped_column(default=0)


class Application(Base):
    __tablename__ = "applications"
    __table_args__ = (UniqueConstraint("campaign_id", "blogger_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    campaign_id: Mapped[int] = mapped_column(ForeignKey("campaigns.id"), index=True)
    blogger_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    slot_id: Mapped[int | None] = mapped_column(ForeignKey("slots.id"))
    # applied | selected | waitlisted | submitted | approved | cancelled | noshow | dropped | revoked
    status: Mapped[str] = mapped_column(String(20), index=True)
    message: Mapped[str] = mapped_column(String(300), default="")
    ship_name: Mapped[str] = mapped_column(String(50), default="")  # 배송형
    ship_phone: Mapped[str] = mapped_column(String(20), default="")
    ship_address: Mapped[str] = mapped_column(String(200), default="")
    due_at: Mapped[datetime | None]
    review_url: Mapped[str] = mapped_column(String(300), default="")
    review_body: Mapped[str] = mapped_column(Text, default="")
    photo_count: Mapped[int] = mapped_column(default=0)
    inspection: Mapped[dict | None] = mapped_column(JSON)
    submitted_at: Mapped[datetime | None]
    reject_count: Mapped[int] = mapped_column(default=0)
    reject_reason: Mapped[str] = mapped_column(String(300), default="")
    revoke_reason: Mapped[str] = mapped_column(String(300), default="")  # 광고주의 선정 취소 사유. selected면 심사 중
    created_at: Mapped[datetime] = mapped_column(default=datetime.now)
    campaign: Mapped[Campaign] = relationship()
    slot: Mapped["Slot | None"] = relationship()
    blogger: Mapped[User] = relationship()


class Ledger(Base):
    __tablename__ = "point_ledger"
    __table_args__ = (UniqueConstraint("user_id", "key"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    amount: Mapped[int]
    memo: Mapped[str] = mapped_column(String(200))
    key: Mapped[str] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(default=datetime.now)


class PaymentOrder(Base):
    """결제창을 열기 전에 금액을 서버에 적어 두고, 승인할 때 대조한다."""
    __tablename__ = "payment_orders"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    amount: Mapped[int]
    payment_key: Mapped[str] = mapped_column(String(200), default="")  # 비어 있으면 미승인
    created_at: Mapped[datetime] = mapped_column(default=datetime.now)


class Penalty(Base):
    __tablename__ = "penalties"
    __table_args__ = (UniqueConstraint("user_id", "rule", "ref"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    rule: Mapped[str] = mapped_column(String(30))
    ref: Mapped[str] = mapped_column(String(40))
    points: Mapped[int]
    cancelled: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(default=datetime.now)
    user: Mapped[User] = relationship()
