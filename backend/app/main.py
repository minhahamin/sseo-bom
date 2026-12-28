import asyncio
import logging
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Query, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, NaiveDatetime, field_validator, model_validator
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import ai, images, nts, penalty, points, service, toss
from .db import Base, SessionLocal, engine, get_db
from .models import Application, Campaign, GuideImage, Ledger, PaymentOrder, Penalty, Slot, User
from .security import current_user, hash_password, issue_token, require, verify_password
from .seed import seed_if_empty


def _run_due() -> None:
    with SessionLocal() as db:
        service.run_due(db)


async def _scheduler() -> None:
    while True:
        try:
            await asyncio.to_thread(_run_due)
        except Exception:
            logging.exception("마감 작업 실패")
        await asyncio.sleep(60)


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(engine)
    seed_if_empty()
    task = asyncio.create_task(_scheduler())
    yield
    task.cancel()


PAGE_SIZE = 10

app = FastAPI(title="써봄", lifespan=lifespan)
advertiser, blogger, admin = require("advertiser"), require("blogger"), require("admin")


def url_field(value: str) -> str:
    if value and not value.startswith(("http://", "https://")):
        raise ValueError("주소는 http:// 또는 https:// 로 시작해야 합니다.")
    return value


class LoginIn(BaseModel):
    username: str = Field(min_length=4, max_length=50)
    password: str = Field(min_length=8, max_length=100)


class SignupIn(LoginIn):
    name: str = Field(min_length=1, max_length=50)
    role: Literal["blogger", "advertiser"]
    blog_url: str = Field("", max_length=200)
    _url = field_validator("blog_url")(url_field)


class BusinessIn(BaseModel):
    business_number: str = Field(pattern=r"^\d{10}$")
    business_name: str = Field(min_length=1, max_length=100)
    owner_name: str = Field(min_length=1, max_length=50)
    open_date: str = Field(pattern=r"^\d{8}$")


class ChargeIn(BaseModel):
    amount: int = Field(ge=1000, le=10_000_000)
    request_id: str = Field(min_length=8, max_length=60)


class OrderIn(BaseModel):
    amount: int = Field(ge=1000, le=10_000_000)


class ConfirmIn(BaseModel):
    payment_key: str = Field(min_length=1, max_length=200)
    order_id: str = Field(min_length=6, max_length=64)
    amount: int


class SlotIn(BaseModel):
    starts_at: NaiveDatetime
    capacity: int = Field(ge=1, le=200)


class CampaignIn(BaseModel):
    title: str = Field(min_length=2, max_length=100)
    category: Literal["맛집", "뷰티", "생활", "디지털", "여행"]
    description: str = Field(min_length=10, max_length=2000)
    guide: str = Field(min_length=10, max_length=2000)
    keywords: list[str] = Field(max_length=5)
    mode: Literal["first", "pick"]
    capacity: int = Field(ge=1, le=1000)
    reward: int = Field(ge=1000, le=1_000_000)
    apply_days: int = Field(ge=1, le=60)
    review_days: int = Field(ge=1, le=60)
    kind: Literal["visit", "delivery", "class", "online"]
    address: str = Field("", max_length=200)
    notice: str = Field("", max_length=500)
    product_url: str = Field("", max_length=300)
    _url = field_validator("product_url")(url_field)
    thumbnail: str = Field(min_length=20, max_length=7_100_000)
    slots: list[SlotIn] = Field([], max_length=20)
    guide_images: list[Annotated[str, Field(max_length=7_100_000)]] = Field([], max_length=3)

    @model_validator(mode="after")
    def by_kind(self):
        self.address, self.notice = self.address.strip(), self.notice.strip()
        if self.kind in ("visit", "class"):
            if len(self.address) < 5:
                raise ValueError("방문형과 클래스·행사형은 주소가 필요합니다.")
        else:
            self.address = ""
        if self.kind != "delivery":
            self.product_url = ""
        elif not self.product_url:
            raise ValueError("배송형은 상품 페이지 링크가 필요합니다.")
        if self.kind == "online" and len(self.notice) < 5:
            raise ValueError("온라인형은 이용 방법 안내가 필요합니다.")
        if self.kind != "class":
            self.slots = []
        elif not self.slots or len({s.starts_at for s in self.slots}) != len(self.slots):
            raise ValueError("시간대를 겹치지 않게 하나 이상 넣어 주세요.")
        else:  # 시간대별 선착순만 지원한다
            self.mode, self.capacity = "first", sum(s.capacity for s in self.slots)
        return self


class DraftIn(BaseModel):
    product: str = Field(min_length=2, max_length=1000)
    category: str = Field(max_length=20)


class ApplyIn(BaseModel):
    message: str = Field("", max_length=300)
    ship_name: str = Field("", max_length=50)
    ship_phone: str = Field("", max_length=20, pattern=r"^[0-9-]*$")
    ship_address: str = Field("", max_length=200)
    slot_id: int | None = None


class ReviewIn(BaseModel):
    url: str = Field(min_length=10, max_length=300)
    body: str = Field(min_length=20, max_length=10000)
    photo_count: int = Field(ge=0, le=100)
    disclosed: Literal[True]
    _url = field_validator("url")(url_field)


class RevokeIn(BaseModel):
    reason: str = Field(min_length=10, max_length=300)


class RejectIn(BaseModel):
    reason: str = Field(min_length=5, max_length=300)


def campaign_out(c: Campaign) -> dict:
    keys = ("id", "title", "category", "description", "guide", "keywords", "mode", "capacity", "reward",
            "status", "selected_count", "apply_deadline", "review_deadline", "kind", "address", "notice", "product_url")
    return {k: getattr(c, k) for k in keys} | {
        "business_name": c.advertiser.business_name,
        "slots": [{"id": s.id, "starts_at": s.starts_at, "capacity": s.capacity, "selected_count": s.selected_count}
                  for s in c.slots], "thumbnail_url": f"/api/thumbnails/{c.thumbnail_key}",
        "guide_images": [f"/api/guide-images/{i.key}" for i in c.images]}


def application_out(a: Application, review: bool = True, shipping: bool = False) -> dict:
    keys = ["id", "status", "message", "due_at", "created_at", "reject_count", "reject_reason", "revoke_reason"]
    if review:
        keys += ["review_url", "review_body", "photo_count", "inspection", "submitted_at"]
    if shipping:  # 배송지는 본인과, 선정한 뒤의 광고주에게만 보인다
        keys += ["ship_name", "ship_phone", "ship_address"]
    return {k: getattr(a, k) for k in keys} | {
        "slot_starts_at": a.slot.starts_at if a.slot else None,
        "campaign": campaign_out(a.campaign), "blogger": {"name": a.blogger.name, "blog_url": a.blogger.blog_url}}


def me_out(db: Session, u: User) -> dict:
    return {"id": u.id, "name": u.name, "role": u.role, "points": u.points, "verified": bool(u.verified_at),
            "business_name": u.business_name, "business_number": u.business_number,
            "username": u.username, "blog_url": u.blog_url, "owner_name": u.owner_name,
            "penalty": penalty.state(db, u.id), "demo_mode": nts.demo_mode()}


@app.post("/api/signup", status_code=201)
def signup(body: SignupIn, db: Session = Depends(get_db)):
    user = User(username=body.username, password_hash=hash_password(body.password), name=body.name,
                role=body.role, blog_url=body.blog_url)
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        raise HTTPException(409, "이미 쓰는 아이디입니다.") from None
    return {"token": issue_token(db, user), "user": me_out(db, user)}


@app.post("/api/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.username == body.username))
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(401, "아이디 또는 비밀번호가 맞지 않습니다.")
    return {"token": issue_token(db, user), "user": me_out(db, user)}


@app.get("/api/me")
def me(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return me_out(db, user)


@app.post("/api/business")
def verify_business(body: BusinessIn, db: Session = Depends(get_db), user: User = Depends(advertiser)):
    if user.verified_at:
        raise HTTPException(409, "이미 인증을 마쳤습니다.")
    nts.validate(body.business_number, body.open_date, body.owner_name)
    user.business_number, user.business_name = body.business_number, body.business_name
    user.owner_name, user.verified_at = body.owner_name, datetime.now()
    try:
        db.commit()
    except IntegrityError:
        raise HTTPException(409, "다른 계정에 이미 연결된 사업자번호입니다.") from None
    return me_out(db, user)


@app.post("/api/points/charge")
def charge(body: ChargeIn, db: Session = Depends(get_db), user: User = Depends(advertiser)):
    """결제 키가 없을 때 쓰는 데모 충전. request_id가 같으면 한 번만 충전한다."""
    if toss.client_key():
        raise HTTPException(409, "결제창을 통해 충전해 주세요.")
    try:
        points.move(db, user.id, body.amount, "포인트 충전(테스트 결제)", f"charge:{body.request_id}")
        db.commit()
    except IntegrityError:
        db.rollback()
    db.refresh(user)
    return me_out(db, user)


@app.get("/api/points/config")
def payment_config(user: User = Depends(advertiser)):
    return {"client_key": toss.client_key()}


@app.post("/api/points/orders")
def create_order(body: OrderIn, db: Session = Depends(get_db), user: User = Depends(advertiser)):
    if not toss.client_key():
        raise HTTPException(409, "결제 키가 설정되지 않았습니다.")
    order = PaymentOrder(id=str(uuid.uuid4()), user_id=user.id, amount=body.amount)
    db.add(order)
    db.commit()
    return {"order_id": order.id, "amount": order.amount, "client_key": toss.client_key(),
            "customer_key": str(uuid.uuid4())}


@app.post("/api/points/confirm")
def confirm_order(body: ConfirmIn, db: Session = Depends(get_db), user: User = Depends(advertiser)):
    order = db.get(PaymentOrder, body.order_id)
    if not order or order.user_id != user.id:
        raise HTTPException(404, "주문을 찾을 수 없습니다.")
    if body.amount != order.amount:
        raise HTTPException(400, "결제 금액이 주문과 다릅니다.")
    if not order.payment_key:
        if not toss.client_key():
            raise HTTPException(409, "결제 키가 설정되지 않았습니다.")
        toss.confirm(body.payment_key, order.id, order.amount)
        try:
            points.move(db, user.id, order.amount, "포인트 충전(토스 테스트 결제)", f"toss:{order.id}")
            order.payment_key = body.payment_key
            db.commit()
        except IntegrityError:  # 동시에 들어온 같은 승인 요청이 먼저 반영했다
            db.rollback()
    db.refresh(user)
    return me_out(db, user)


@app.get("/api/points")
def ledger(response: Response, page: int = Query(1, ge=1), db: Session = Depends(get_db),
           user: User = Depends(current_user)):
    rows = paginate(db, select(Ledger).where(Ledger.user_id == user.id).order_by(Ledger.id.desc()), page, response)
    return [{"id": r.id, "amount": r.amount, "memo": r.memo, "created_at": r.created_at} for r in rows]


def paginate(db: Session, query, page: int, response: Response):
    """한 쪽에 PAGE_SIZE 건. 전체 건수는 X-Total-Count 헤더로 알려 준다."""
    total = db.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
    response.headers["X-Total-Count"] = str(total)
    return db.scalars(query.limit(PAGE_SIZE).offset((page - 1) * PAGE_SIZE)).all()


def penalty_out(p: Penalty) -> dict:
    return {"id": p.id, "reason": penalty.RULES[p.rule][2], "points": p.points, "cancelled": p.cancelled,
            "created_at": p.created_at, "user": p.user.name, "role": p.user.role}


@app.get("/api/penalties")
def penalties(response: Response, page: int = Query(1, ge=1), db: Session = Depends(get_db),
              user: User = Depends(current_user)):
    query = select(Penalty).order_by(Penalty.id.desc())
    if user.role != "admin":
        query = query.where(Penalty.user_id == user.id)
    return [penalty_out(p) for p in paginate(db, query, page, response)]


@app.get("/api/thumbnails/{key}")
def thumbnail(key: str, db: Session = Depends(get_db)):
    data = db.scalar(select(Campaign.thumbnail).where(Campaign.thumbnail_key == key))
    if not data:
        raise HTTPException(404)
    return Response(data, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=86400"})


@app.get("/api/guide-images/{key}")
def guide_image(key: str, db: Session = Depends(get_db)):
    data = db.scalar(select(GuideImage.data).where(GuideImage.key == key))
    if not data:
        raise HTTPException(404)
    return Response(data, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=86400"})


@app.get("/api/campaigns")
def campaigns(db: Session = Depends(get_db)):
    rows = db.scalars(select(Campaign).where(Campaign.status == "open", Campaign.apply_deadline > datetime.now())
                      .order_by(Campaign.id.desc()))
    return [campaign_out(c) for c in rows]


@app.get("/api/campaigns/{campaign_id}")
def campaign_detail(campaign_id: int, db: Session = Depends(get_db)):
    row = db.get(Campaign, campaign_id)
    if not row or row.status not in ("open", "closed"):
        raise HTTPException(404, "캠페인을 찾을 수 없습니다.")
    return campaign_out(row)


@app.post("/api/campaigns", status_code=201)
def create_campaign(body: CampaignIn, db: Session = Depends(get_db), user: User = Depends(advertiser)):
    if not user.verified_at:
        raise HTTPException(403, "사업자 인증을 먼저 해 주세요.")
    penalty.check(db, user.id)
    nts.check_active(user.business_number)
    data = body.model_dump(exclude={"apply_days", "review_days", "keywords", "thumbnail", "slots", "guide_images"})
    picture = images.thumbnail(body.thumbnail)
    guides = [GuideImage(data=images.detail(g)) for g in body.guide_images]
    now = datetime.now()
    apply_end = now + timedelta(days=body.apply_days)
    if any(not apply_end < s.starts_at <= now + timedelta(days=180) for s in body.slots):
        raise HTTPException(400, "일정은 모집 마감 뒤부터 180일 안으로 정해 주세요.")
    review_end = max((s.starts_at for s in body.slots), default=apply_end + timedelta(days=service.SELECT_DAYS))
    campaign = Campaign(
        **data, thumbnail=picture, images=guides, keywords=[k.strip()[:30] for k in body.keywords if k.strip()], advertiser_id=user.id,
        held=body.capacity * body.reward, apply_deadline=apply_end,
        review_deadline=review_end + timedelta(days=body.review_days),
        slots=[Slot(starts_at=s.starts_at, capacity=s.capacity,
                    review_due=s.starts_at + timedelta(days=body.review_days)) for s in body.slots])
    db.add(campaign)
    db.flush()
    points.move(db, user.id, -campaign.held, f"캠페인 예치: {campaign.title}", f"hold:{campaign.id}")
    db.commit()
    return campaign_out(campaign)


@app.post("/api/campaigns/draft")
def draft(body: DraftIn, user: User = Depends(advertiser)):
    if not user.verified_at:
        raise HTTPException(403, "사업자 인증을 먼저 해 주세요.")
    return ai.draft_guide(body.product, body.category)


@app.get("/api/my/campaigns")
def my_campaigns(response: Response, page: int = Query(1, ge=1), db: Session = Depends(get_db),
                 user: User = Depends(advertiser)):
    query = select(Campaign).where(Campaign.advertiser_id == user.id).order_by(Campaign.id.desc())
    rows = paginate(db, query, page, response)
    counts = dict(db.execute(select(Application.campaign_id, func.count())
                             .where(Application.campaign_id.in_([c.id for c in rows]))
                             .group_by(Application.campaign_id)).all())
    return [campaign_out(c) | {"applicants": counts.get(c.id, 0), "held": c.held} for c in rows]


@app.get("/api/my/campaigns/{campaign_id}/applications")
def applicants(campaign_id: int, db: Session = Depends(get_db), user: User = Depends(advertiser)):
    campaign = db.get(Campaign, campaign_id)
    if not campaign or campaign.advertiser_id != user.id:
        raise HTTPException(404, "캠페인을 찾을 수 없습니다.")
    rows = db.scalars(select(Application).where(Application.campaign_id == campaign_id).order_by(Application.id))
    return [application_out(a, shipping=a.status in ("selected", "submitted", "approved")) for a in rows]


@app.post("/api/campaigns/{campaign_id}/cancel")
def cancel_campaign(campaign_id: int, db: Session = Depends(get_db), user: User = Depends(advertiser)):
    campaign = service.cancel_campaign(db, campaign_id, user.id)
    db.commit()
    return campaign_out(campaign)


@app.post("/api/campaigns/{campaign_id}/apply", status_code=201)
def apply(campaign_id: int, body: ApplyIn, db: Session = Depends(get_db), user: User = Depends(blogger)):
    row = service.apply(db, campaign_id, user.id, body.message, body.model_dump(exclude={"message", "slot_id"}), body.slot_id)
    db.commit()
    return application_out(row, shipping=True)


@app.get("/api/my/applications")
def my_applications(response: Response, page: int = Query(1, ge=1), db: Session = Depends(get_db),
                    user: User = Depends(blogger)):
    query = select(Application).where(Application.blogger_id == user.id).order_by(Application.id.desc())
    return [application_out(a, shipping=True) for a in paginate(db, query, page, response)]


@app.post("/api/applications/{application_id}/cancel")
def cancel(application_id: int, db: Session = Depends(get_db), user: User = Depends(blogger)):
    row = service.cancel(db, application_id, user.id)
    db.commit()
    return application_out(row)


@app.post("/api/applications/{application_id}/review")
def submit(application_id: int, body: ReviewIn, db: Session = Depends(get_db), user: User = Depends(blogger)):
    row = db.get(Application, application_id)
    if not row or row.blogger_id != user.id:
        raise HTTPException(404, "신청을 찾을 수 없습니다.")
    if row.status != "selected":
        raise HTTPException(409, "리뷰를 제출할 수 없는 상태입니다.")
    guide, keywords = row.campaign.guide, row.campaign.keywords
    db.rollback()  # AI 호출 동안 트랜잭션을 잡지 않는다
    inspection = ai.inspect_review(guide, keywords, body.body, body.photo_count)
    row = service.submit(db, application_id, user.id, body.url, body.body, body.photo_count, inspection)
    db.commit()
    return application_out(row)


@app.post("/api/applications/{application_id}/select")
def select_application(application_id: int, db: Session = Depends(get_db), user: User = Depends(advertiser)):
    row = service.select_blogger(db, application_id, user.id)
    db.commit()
    return application_out(row, review=False)


@app.post("/api/applications/{application_id}/revoke")
def revoke(application_id: int, body: RevokeIn, db: Session = Depends(get_db), user: User = Depends(advertiser)):
    row = service.request_revoke(db, application_id, user.id, body.reason.strip())
    db.commit()
    return application_out(row, review=False)


@app.post("/api/admin/revokes/{application_id}/{decision}")
def decide_revoke(application_id: int, decision: Literal["justified", "unjustified"],
                  db: Session = Depends(get_db), _: User = Depends(admin)):
    row = service.decide_revoke(db, application_id, decision == "justified")
    db.commit()
    return application_out(row, review=False)


@app.post("/api/applications/{application_id}/absent")
def absent(application_id: int, db: Session = Depends(get_db), user: User = Depends(advertiser)):
    row = service.mark_absent(db, application_id, user.id)
    db.commit()
    return application_out(row, review=False)


@app.post("/api/applications/{application_id}/approve")
def approve(application_id: int, db: Session = Depends(get_db), user: User = Depends(require("advertiser", "admin"))):
    row = service.approve(db, application_id, None if user.role == "admin" else user.id)
    db.commit()
    return application_out(row)


@app.post("/api/applications/{application_id}/reject")
def reject(application_id: int, body: RejectIn, db: Session = Depends(get_db),
           user: User = Depends(require("advertiser", "admin"))):
    row = service.reject(db, application_id, None if user.role == "admin" else user.id, body.reason)
    db.commit()
    return application_out(row)


@app.get("/api/admin/pending")
def pending(db: Session = Depends(get_db), _: User = Depends(admin)):
    campaigns_ = db.scalars(select(Campaign).where(Campaign.status == "pending").order_by(Campaign.id))
    disputes = db.scalars(select(Application).where(
        Application.status == "submitted", Application.reject_count >= service.MAX_REJECT))
    revokes = db.scalars(select(Application).where(Application.status == "selected", Application.revoke_reason != ""))
    return {"campaigns": [campaign_out(c) for c in campaigns_], "disputes": [application_out(a) for a in disputes],
            "revokes": [application_out(a, review=False) for a in revokes]}


@app.post("/api/admin/campaigns/{campaign_id}/{decision}")
def decide(campaign_id: int, decision: Literal["approve", "reject"], db: Session = Depends(get_db),
           _: User = Depends(admin)):
    campaign = service.lock(db, campaign_id)
    if campaign.status != "pending":
        raise HTTPException(409, "승인 대기 상태가 아닙니다.")
    if decision == "approve":
        if campaign.apply_deadline <= datetime.now():
            raise HTTPException(409, "모집 기간이 지났습니다. 반려해 주세요.")
        campaign.status = "open"
    else:
        campaign.status = "rejected"
        service.refund(db, campaign, "캠페인 반려 환급")
    db.commit()
    return campaign_out(campaign)


@app.post("/api/admin/penalties/{penalty_id}/cancel")
def cancel_penalty(penalty_id: int, db: Session = Depends(get_db), _: User = Depends(admin)):
    row = db.get(Penalty, penalty_id)
    if not row:
        raise HTTPException(404, "패널티를 찾을 수 없습니다.")
    row.cancelled = True
    db.commit()
    return penalty_out(row)


@app.post("/api/admin/run-due")
def run_due(db: Session = Depends(get_db), _: User = Depends(admin)):
    return service.run_due(db)


# 배포 환경에서는 빌드한 화면을 같은 서버가 내려 준다. 개발 중에는 Vite 가 담당한다.
DIST = (Path(__file__).resolve().parents[2] / "frontend" / "dist").resolve()
if DIST.is_dir():
    @app.get("/{path:path}", include_in_schema=False)
    def web(path: str):
        if path == "api" or path.startswith("api/"):
            raise HTTPException(404)
        file = (DIST / path).resolve()
        return FileResponse(file if file.is_file() and file.is_relative_to(DIST) else DIST / "index.html")
