import base64
import os
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy import select

from . import ai, images, points
from .db import SessionLocal
from .models import Application, Campaign, Slot, User
from .security import hash_password

PASSWORD = "demo1234!"  # 데모 계정 공용


PHOTOS = Path(__file__).resolve().parent.parent / "seed_images"  # 출처는 PHOTO_CREDITS.md


def photo(name: str) -> bytes:
    return images.thumbnail(base64.b64encode((PHOTOS / f"{name}.webp").read_bytes()).decode())


def seed_if_empty() -> None:
    with SessionLocal() as db:
        if db.scalar(select(User.id).limit(1)):
            return
        now = datetime.now()
        hashed = hash_password(PASSWORD)

        def user(username, name, role, **extra):
            row = User(username=username, name=name, role=role, password_hash=hashed, **extra)
            db.add(row)
            db.flush()
            return row

        admin = user("admin", "운영자", "admin")
        if os.getenv("ADMIN_PASSWORD"):  # 공개 배포에서는 공용 비밀번호를 쓰지 않는다
            admin.password_hash = hash_password(os.environ["ADMIN_PASSWORD"])
        owner = user("advertiser", "김광고", "advertiser", business_number="1000000001",
                     business_name="온결공방(가상)", owner_name="김광고", verified_at=now)
        bloggers = [user(f"blogger{i}", name, "blogger", blog_url=f"https://example.com/blog{i}")
                    for i, name in enumerate(["하루", "소담", "두리", "마루"], 1)]
        points.move(db, owner.id, 1_000_000, "포인트 충전(데모)", "seed")

        def campaign(title, category, mode, capacity, reward, status, description, keywords, kind, picture,
                     address="", notice=""):
            row = Campaign(advertiser_id=owner.id, kind=kind,
                           product_url="https://example.com/product" if kind == "delivery" else "", thumbnail=picture, address=address, notice=notice, title=title, category=category, mode=mode, capacity=capacity,
                           reward=reward, status=status, description=description, keywords=keywords,
                           guide=ai.draft_guide(title, category)["guide"], held=capacity * reward,
                           apply_deadline=now + timedelta(days=7), review_deadline=now + timedelta(days=24))
            db.add(row)
            db.flush()
            points.move(db, owner.id, -row.held, f"캠페인 예치: {title}", f"hold:{row.id}")
            return row

        tent = campaign("원터치 캠핑 텐트 체험단", "생활", "first", 3, 20000, "open",
                        "펴고 접기 쉬운 원터치 텐트를 직접 써 보고 솔직한 후기를 남겨 주세요.", ["원터치 텐트", "캠핑"],
                        "delivery", photo("tent"))
        campaign("성수 카페 핸드드립 2인 이용권", "맛집", "pick", 5, 10000, "open",
                 "핸드드립 커피를 드셔 보고 분위기와 맛을 소개해 주세요.", ["성수 카페", "핸드드립"], "visit", photo("coffee"),
                 address="서울 성동구 (가상 주소) 써봄길 12", notice="방문 전날까지 매장에 예약해 주세요.")
        campaign("저자극 수분크림 2주 사용", "뷰티", "pick", 10, 5000, "open",
                 "2주 동안 사용한 느낌을 사진과 함께 기록해 주세요.", ["수분크림"], "delivery", photo("cream"))
        campaign("휴대용 랜턴 신제품", "디지털", "first", 20, 3000, "pending",
                 "캠핑용 충전식 랜턴의 첫 사용기를 남겨 주세요.", ["캠핑 랜턴"], "delivery", photo("lantern"))
        campaign("캠핑 플래너 앱 1개월 이용권", "디지털", "first", 10, 5000, "open",
                 "캠핑 짐 목록과 일정을 관리하는 가상의 앱을 써 보고 후기를 남겨 주세요.", ["캠핑 플래너"], "online",
                 photo("chair"), notice="선정 후 안내되는 이용권 코드를 앱 설정에서 등록합니다.")
        cooking = campaign("모닥불 캠핑 요리 원데이 클래스", "여행", "first", 6, 15000, "open",
                           "화로대에 불을 피우고 간단한 캠핑 요리를 함께 만드는 가상의 클래스입니다.", ["캠핑 요리", "원데이 클래스"],
                           "class", photo("firepit"), address="경기 가평군 (가상 주소) 써봄캠핑장",
                           notice="편한 옷과 운동화를 챙겨 주세요.")
        for days, hour in ((10, 11), (10, 15), (11, 11)):
            start = (now + timedelta(days=days)).replace(hour=hour, minute=0, second=0, microsecond=0)
            cooking.slots.append(Slot(starts_at=start, capacity=2, review_due=start + timedelta(days=14)))
        cooking.review_deadline = max(s.review_due for s in cooking.slots)
        for blogger in bloggers[:2]:
            db.add(Application(campaign_id=tent.id, blogger_id=blogger.id, status="selected",
                               due_at=tent.review_deadline))
            tent.selected_count += 1
        db.commit()
