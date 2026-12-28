# 써봄

광고주와 블로거를 잇는 체험단 서비스입니다. **선착순 모집의 정확성**과 **신청부터 보상 지급까지의 흐름**을 다룹니다.
포트폴리오용 데모이며 결제는 테스트 방식입니다. 실제 개인정보를 입력하지 마세요.

## 주요 기능
- **사업자 인증:** 국세청 진위확인·상태조회를 통과한 광고주만 캠페인 등록
- **체험 유형:** 방문형·배송형·온라인형과 시간대별 선착순인 클래스·행사형, 썸네일 필수
- **모집:** 선착순 / 직접 선정, 대기자 자동 승계
- **포인트:** 충전(테스트 결제) → 예치 → 리뷰 승인 시 지급 → 남은 금액 환급, 전 내역 원장 기록
- **패널티:** 블로거(노쇼, 선정 후 취소, 노쇼 3회 영구정지)와 광고주(캠페인 취소, 부당한 선정 취소, 미선정, 검수 지연)를 따로 적용
- **안내:** 광고주 안내 이미지 첨부(최대 3장), 유형별 작성 템플릿, 공정위 표시 기준을 담은 광고주·블로거 이용가이드
- **AI 보조:** 리뷰 1차 검수, 모집 가이드 초안. 승인과 지급은 사람이 결정

설계 내용은 [docs/DESIGN.md](docs/DESIGN.md)에 있습니다.

## 기술 스택
Python 3.12, FastAPI, SQLAlchemy 2, SQLite / React, TypeScript, Vite

## 실행
```bash
cd backend
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --port 8040
```
```bash
cd frontend
npm install
npm run dev
```
http://localhost:5210 — 로그인 화면의 데모 계정 버튼을 누릅니다(계정은 `backend/app/seed.py`).

설정은 `backend/.env.example`을 `backend/.env`로 복사해 채웁니다.
- `NTS_SERVICE_KEY`: [국세청_사업자등록정보 진위확인 및 상태조회](https://www.data.go.kr/data/15081808/openapi.do) 활용신청 후 받은 키. 없으면 가짜 사업자를 쓰는 데모 모드
- `TOSS_CLIENT_KEY`, `TOSS_SECRET_KEY`: [토스페이먼츠 개발자센터](https://developers.tosspayments.com/my/api-keys)의 API 개별 연동 **테스트 키**(`test_ck_`, `test_sk_`). 없으면 데모 충전, live 키는 받지 않음
- `AI_MODE=claude` + `ANTHROPIC_API_KEY`: AI 의견 사용. 없으면 규칙 검수만 동작

## 배포 (Render)
1. 이 폴더를 GitHub 저장소로 올립니다.
2. Render 에서 New → Blueprint 로 저장소를 고르면 `render.yaml` 과 `Dockerfile` 을 읽습니다.
3. `TOSS_CLIENT_KEY`, `TOSS_SECRET_KEY`(테스트 키), `NTS_SERVICE_KEY` 를 입력합니다. 비워 두면 데모 모드입니다.

관리자 비밀번호는 Render 가 만든 `ADMIN_PASSWORD` 값이며 대시보드의 Environment 에서 확인합니다.
무료 플랜은 디스크가 유지되지 않아 재시작하면 SQLite 데이터가 데모 상태로 돌아가고, 한동안 접속이 없으면 첫 화면이 늦게 뜹니다.

## 테스트
```bash
cd backend && .venv/bin/pytest -q
```
100명이 10자리에 동시에 신청해도 선정 10명·대기 90명이 되는지, 연타해도 한 번만 신청되는지 등을 확인합니다(SQLite 기준).

## 아직 안 한 것
실제 PG 연동, 블로거 포인트 출금, PostgreSQL 검증, 부하 측정과 Redis 비교, 배포
