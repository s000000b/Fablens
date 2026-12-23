# 12-pjt · FabLens

> **FabLens: AI 기반 반도체 웨이퍼 불량 분석 및 수율 개선 지원 플랫폼**  
> 서울 2반 5조
> 실제 팹 웨이퍼 맵(WM-811K)과 공정 센서 데이터(SECOM)를 바탕으로 불량 패턴을 탐색하고, 유사 사례를 추천하고, AI로 원인 가설을 세우는 서비스

## 1. 팀 구성

| 구분 | 이름 | 역할 |
|---|---|---|
| 팀장 | 한주헌 | Vue 프론트엔드, 백엔드 accounts·community, FE↔BE 통합, 저장소 관리·최종 제출 |
| 팀원 | 문수빈 | 데이터 파이프라인, 추천, AI(GMS), 백엔드 fab·analytics·ai_assist |

## 2. 제출 산출물

| 산출물 | 파일 |
|---|---|
| 기획서 (제출 양식) | `서울2반_5조_FabLens.docx` |
| WBS · Gantt Chart | `서울2반_5조_간트차트.xlsx` |
| ERD | `docs/erd.png`, `docs/erd.dbml` (dbdiagram.io에 붙여 넣어 수정 가능) |
| Use Case Diagram | `docs/usecase.png` |
| 화면 설계 | `docs/flow.png`, `docs/wire_wafer.png` |
| 시스템 구성도 | `docs/arch.png` |
| 데이터 확인·전처리 | `docs/data-check.md`, `docs/data-preprocess.md` |
| 추천 성능 평가 | `docs/recommend-eval.md` |
| 통합 테스트 결과 | `docs/test-report.md` |
| 데이터가 적재된 DB | `backend/db.sqlite3` |
| fixture | `backend/fixtures/` (웨이퍼·SECOM·데모 계정·예시 사례) |

## 3. 서비스 요약

- **대상 사용자**: 공정·양산·수율 엔지니어 직무 준비생, 주니어 엔지니어
- **해결하려는 문제**: 불량 분석 데이터는 대외비라 경험하기 어렵고, 공개 데이터셋은 분류 코드만 있어 "이 패턴은 어느 공정을 의심해야 하나"를 연결해 주는 곳이 없음
- **핵심 기능**: 수율 대시보드 · 웨이퍼 맵 탐색 · 유사 웨이퍼 추천 · SPC 관리도 · 8D 사례 커뮤니티 · AI 원인 가설 리포트 · AI 사례 작성 보조

### 최종 프로젝트 필수 요구사항 대응

| 필수 요구 | 대응 |
|---|---|
| 추천 | 유사 웨이퍼(불량 분포 코사인 유사도), 맞춤 사례(관심 공정·활동 기반 하이브리드) |
| API 활용 | GMS(LLM) API — 원인 가설, 작성 보조 (키는 서버 `.env`에서만 관리) |
| 커뮤니티 | 사례 글 CRUD, 댓글, 좋아요, 북마크, 팔로우 |
| RESTful 설계 | 자원 중심 URL, Method·상태 코드 구분 (기획서 6장) |
| API Key 관리 | 서버 `.env`(python-dotenv), 프론트에는 키 없음 |
| 데이터 500개 이상 | `db.sqlite3`에 3,381행 적재 (WM-811K 웨이퍼 1,000장·로트 122개, SECOM 샘플 1,567개·변수 590개, 데모 계정·예시 사례) |
| 페이지 5개 이상 | 14개 화면 (홈, 이용 가이드, 수율 대시보드, 로트 상세, 웨이퍼 탐색, 웨이퍼 상세, 공정 변수(SPC), 사례 목록, 사례 상세, 사례 작성, 사례 수정, 로그인, 회원가입, 프로필) |

### 목표 대비 구현 정도

| 목표 기능 | 구현 | 비고 |
|---|---|---|
| 수율 대시보드·로트 상세 | 완료 | |
| 웨이퍼 맵 탐색·유사 웨이퍼 추천 | 완료 | |
| SPC 관리도 | 완료 | 3σ 규칙만 적용 (연속 점 규칙·CUSUM 미구현) |
| 8D 사례 커뮤니티·맞춤 추천 | 완료 | |
| AI 원인 가설·작성 보조 | 완료 | GMS 키가 없으면 모의 응답 |
| 이용 가이드·용어 사전 | 완료 | 추가 구현 |
| 서비스 배포 (선택) | 미진행 | |

### 데이터베이스 모델링 (ERD)

![ERD](docs/erd.png)

### 추천 알고리즘

**1. 유사 웨이퍼 추천** (`backend/fab/recommend.py`)

- 웨이퍼를 동심원 5개 × 부채꼴 8개 = 40구역으로 나눠 구역별 불량 밀도를 구하고, 전체 불량률을 더한 41차원 벡터를 만듭니다.
- 벡터 간 코사인 유사도가 높은 순으로 6장을 추천합니다 (자기 자신 제외).
- 1,000장 전체 평가에서 Precision@6(추천 중 같은 패턴 비율)은 **68.5%**, 무작위는 8.5%입니다. Scratch(41.6%)처럼 선 모양 패턴은 낮습니다 (`docs/recommend-eval.md`).

**2. 맞춤 사례 추천** (`backend/community/recommend.py`)

`점수 = 0.4×관심 공정 일치 + 0.3×좋아요·북마크한 글 중 같은 패턴 비율 + 0.2×보고 있는 웨이퍼와 같은 패턴 + 0.1×인기도`

- 내가 쓴 글과 이미 좋아요한 글은 제외하고, 추천 이유를 함께 돌려줘 화면에 표시합니다.
- 비로그인 사용자는 같은 패턴과 인기도만 반영합니다.
- 사례 상세의 관련 사례는 `0.6×같은 패턴 + 0.3×같은 공정 + 0.1×인기도`입니다.

### 핵심 기능

- **수율 대시보드**: 평균 수율, 패턴·수율 분포, 수율 하위 로트에서 웨이퍼 맵까지 탐색
- **웨이퍼 분석**: 패턴 필터, 웨이퍼 맵, 구역 밀도, 유사 웨이퍼
- **공정 분석 (SPC)**: SECOM 변수별 관리도(Pass 평균 ± 3σ), 이탈 점과 Fail 샘플 표시, Pass·Fail 평균 차이(Welch t)로 핵심 변수 20개 선정
- **사례 게시판**: 현상·분석·추정 원인·조치·결과 형식의 글, 댓글, 좋아요, 북마크, 팔로우
- **이용 가이드**: 사용자 유형별 활용 방법, 반도체 용어 사전

### 생성형 AI 활용

**서비스에 적용** (GMS API, `backend/ai_assist/`)

- **원인 가설**: 서버가 웨이퍼 데이터로 근거 목록을 만들어 ID를 붙이고, AI는 그 ID만 근거로 고릅니다. 확신도는 low·medium만 허용하며 medium은 근거가 2개 이상이어야 합니다.
- **사례 작성 보조**: 메모를 8D 초안으로 바꾸거나 문장을 다듬고, 사용자가 "적용"을 눌러야 반영됩니다.
- 응답 형식을 서버에서 검증하고 실패하면 한 번 재시도합니다. API 키는 서버 `.env`에만 두고, 호출 횟수를 제한합니다.

**개발 과정에 활용**

- 기획서 초안, 테스트 코드, 화면 수정, 문서 작성에 생성형 AI의 도움을 받고, 팀원이 실행해 확인한 뒤 반영했습니다.

### 실행 화면

- [홈](docs/screenshots/01_홈.png)
- [이용가이드](docs/screenshots/02_이용가이드.png)
- [회원가입](docs/screenshots/03_회원가입.png)
- [로그인](docs/screenshots/04_로그인.png)
- [대시보드](docs/screenshots/05_대시보드.png)
- [Lot상세](docs/screenshots/06_Lot상세.png)
- [웨이퍼목록](docs/screenshots/07_웨이퍼목록.png)
- [웨이퍼상세 유사추천](docs/screenshots/08_웨이퍼상세_유사추천.png)
- [사례목록](docs/screenshots/09_사례목록.png)
- [사례상세](docs/screenshots/10_사례상세.png)
- [사례작성](docs/screenshots/11_사례작성.png)
- [사례수정](docs/screenshots/12_사례수정.png)
- [공정센서분석](docs/screenshots/13_공정센서분석.png)
- [프로필](docs/screenshots/14_프로필.png)
- [AI 사례 초안](docs/screenshots/15_AI사례초안.png)
- [AI 원인 가설](docs/screenshots/16_AI원인가설.png)

## 4. 기술 스택

- **Back-end**: Django 5.2, DRF, SimpleJWT, django-cors-headers, django-filter, python-dotenv, numpy, openai
- **Front-end**: Vue 3, Vite, Vue Router, Pinia, Axios, Chart.js
- **Data**: pandas, numpy, scipy (오프라인 전처리 → fixture)

## 5. 데이터 출처

- **WM-811K**: M.-J. Wu, J.-S. R. Jang, J.-L. Chen, "Wafer Map Failure Pattern Recognition and Similarity Ranking for Large-Scale Data Sets," IEEE Trans. Semiconductor Manufacturing, 2015. MIR Lab(국립대만대) 공개 데이터. 비상업 학습 목적으로 사용.
- **SECOM**: M. McCann, A. Johnston, UCI Machine Learning Repository, CC BY 4.0. https://archive.ics.uci.edu/dataset/179/secom

## 6. 실행 방법

데이터가 들어 있는 `backend/db.sqlite3`가 저장소에 포함되어 있어, **clone 후 `migrate`·`loaddata` 없이 바로 실행**됩니다. (Python 3.11 이상, Node.js 20.19 이상)

```bash
git clone https://lab.ssafy.com/hanjooheon/12-pjt.git
cd 12-pjt
git switch develop          # 최종 제출 후에는 master
```

**백엔드** (터미널 1)

```bash
cd backend
python -m venv venv
source venv/Scripts/activate      # Windows Git Bash  (macOS/Linux: source venv/bin/activate)
pip install -r requirements.txt
cp .env.example .env              # DJANGO_SECRET_KEY 값을 바꿔 넣는다
python manage.py runserver        # http://127.0.0.1:8000
```

- `.env`의 `GMS_API_KEY`·`GMS_BASE_URL`·`GMS_MODEL`이 비어 있으면 AI 기능은 **모의 응답**으로 동작합니다 (화면에 "모의 응답" 안내 표시).

**프론트엔드** (터미널 2)

```bash
cd frontend
npm install
npm run dev                       # http://localhost:5173
```

### 데모 계정

`python manage.py seed_demo`로 만든 시연용 계정입니다 (비밀번호 공통 `fablens-demo-1234`).

| 아이디 | 닉네임 | 관심 공정 |
|---|---|---|
| `demo_cmp` | CMP 엔지니어 | CMP, 세정 |
| `demo_etch` | 식각 엔지니어 | 식각, 포토 |
| `demo_yield` | 수율 분석 담당 | 증착, 이온주입 |

- 예시 사례 8건은 제목에 `[예시]`를 붙인 **AI 초안 기반 예시**이며 실제 라인 데이터가 아닙니다.
- 계정마다 관심 공정이 달라서, 로그인하면 사례 목록 상단의 맞춤 추천이 서로 다르게 나옵니다.

### DB를 새로 만들어야 할 때

```bash
cd backend
rm db.sqlite3
python manage.py migrate
python manage.py loaddata fixtures/fab_processstep.json fixtures/fab_lot.json fixtures/fab_wafer.json fixtures/analytics_processvariable.json fixtures/analytics_secomsample.json fixtures/accounts_user.json fixtures/community.json
```

- fixture는 앱 폴더가 아니라 `backend/fixtures/`에 있어 **경로를 붙여야** 합니다.
- 원본 데이터(WM-811K, SECOM)는 용량이 커서 저장소에 올리지 않습니다. 전처리 스크립트는 `data_pipeline/`, 결과는 `backend/fixtures/`에 있습니다.
- `.gitignore`는 `*.sqlite3`를 제외하되 `!backend/db.sqlite3` 예외로 제출용 DB만 추적합니다. **DB가 바뀌는 커밋을 pull 하면 로컬 DB가 덮어써지므로** 테스트 데이터가 필요하면 미리 백업합니다.

### 테스트

```bash
cd backend
python manage.py test                        # 전체 72개
python manage.py test config.tests_scenario  # 비로그인·로그인·작성자 권한 시나리오
python manage.py test config.tests_queries   # N+1 쿼리 점검 (쿼리 수 표 출력)
```

- 결과: **72개 통과**, API 13개 모두 데이터가 늘어도 쿼리 수 동일(N+1 없음), 브라우저 시나리오 13개 통과 → `docs/test-report.md`
- 테스트는 AI를 실제로 호출하지 않아 GMS 토큰을 쓰지 않습니다.

## 7. 프로젝트 구조

```
12-pjt/
├── backend/
│   ├── config/            # settings, urls, 통합 테스트(tests_scenario·tests_queries)
│   ├── accounts/          # User, JWT, 프로필, 팔로우
│   ├── fab/               # Lot, Wafer, ProcessStep, 대시보드, 유사 웨이퍼
│   ├── analytics/         # SECOM 변수 통계, SPC
│   ├── community/         # CaseReport, Comment, 사례 추천, seed_demo 명령
│   ├── ai_assist/         # GMS 호출, AIReport 캐시
│   ├── fixtures/          # 전처리 결과 JSON
│   ├── db.sqlite3         # 데이터가 적재된 제출용 DB
│   └── .env.example
├── frontend/
│   └── src/ (views, components, stores, api, router, utils)
├── data_pipeline/         # WM-811K·SECOM 전처리 스크립트 (원본 데이터는 커밋하지 않음)
└── docs/                  # 설계 산출물, 데이터·추천·테스트 보고서
```

## 8. Git 협업 원칙

### 브랜치

| 브랜치 | 용도 |
|---|---|
| `master` | 발표·제출 가능한 상태 (기본 브랜치) |
| `develop` | 기능 통합 |
| `feature/<앱>-<기능>` | 기능 개발 (예: `feature/fab-wafer-filter`) |
| `fix/<내용>` | 버그 수정 |

- feature → develop은 **Merge Request + 상대방 리뷰 1회** 후 병합
- develop → master는 Phase 종료 시 함께 병합

### 커밋 메시지

```
<type>(<scope>): <내용>
예) feat(fab): 웨이퍼 목록 패턴 필터 추가
type: feat | fix | refactor | docs | style | test | chore | data
```

- 기능 하나가 동작하는 단위로 커밋, 하루 작업이 끝나기 전 반드시 push

### 원칙 점검

- [x] **브랜치 전략**: 기획·구현 산출물을 `feature/*`·`fix/*` 브랜치에서 작업하고 `develop`에 병합함. 예외로 기획 초기에 개인 이름 브랜치(`hanjooheon`) 1개를 병합한 적이 있어, 이후에는 기능 이름으로만 브랜치를 만듦
- [x] **병합 방식**: 모든 feature 브랜치를 GitLab Merge Request로 `develop`에 병합함 (커밋 그래프의 `Merge branch '...' into 'develop'`, MR 목록에서 확인 가능). MR 전에 `develop`과 충돌이 나면 feature 브랜치에서 먼저 해결한 뒤 병합함 (9장 이슈 기록)
- [x] **커밋 컨벤션**: 기능 커밋은 `<type>(<scope>): <내용>` 형식을 지킴 (feat, fix, refactor, test, docs, chore). scope 표기가 `frontend`와 `fe`로 섞인 점은 아쉬움
- [x] **커밋 작성자**: 각자 본인 계정으로 커밋하는 것이 원칙. 지키지 못한 경우 2건을 발견해 조치함
  - 한주헌: 구현 단계 커밋 일부가 이메일 오타(`hanjooheon@gmaiil.com`)로 기록됨
  - 문수빈: 2026-12-21 강의장 PC에서 한 커밋 4건(`59cb3d5`, `5e7cbe7`, `56d2198`, `bce586b`)이 PC에 남아 있던 다른 사람의 Git 설정으로 기록됨
  - 이미 `develop`에 병합된 기록을 강제로 다시 쓰면 팀원 저장소와 어긋나므로 기록은 그대로 두고, 저장소 루트의 `.mailmap`으로 실제 작성자를 연결함 (`git log`·`git shortlog`에 실제 이름으로 표시). 이후 커밋 전 `git config user.name`·`user.email` 확인을 습관화함
- [x] **develop → master 병합**: 최종 제출 직전 진행 (WBS 5.3)

### 생성한 브랜치와 용도

**기획 단계**

| 브랜치 | 작성자 | 용도 |
|---|---|---|
| `master` | 한주헌 | 제출용 최종본 (기본 브랜치) |
| `develop` | 문수빈 | 산출물 통합 |
| `feature/docs-design` | 문수빈 | ERD, Use Case, 시스템 구성도 |
| `feature/docs-proposal` | 문수빈 | 기획서(docx) |
| `feature/docs-plan` | 한주헌 | WBS·간트차트, 화면 흐름·와이어프레임 |
| `feature/docs-readme` | 문수빈 | README 본문(서비스 개요, Git 원칙) |
| `feature/docs-retro-subin` | 문수빈 | 문수빈 회고 |
| `feature/docs-retro-juheon` | 한주헌 | 한주헌 회고 |
| `feature/docs-final` | 한주헌 | 원칙 점검, 커밋 이력 정리 |
| `feature/docs-graph` | 문수빈 | GitLab 커밋 그래프 스크린샷 |
| `feature/data-check` | 문수빈 | WM-811K·SECOM 로드 사전 검증 |
| `feature/design-erd` | 문수빈 | 데이터 확인 결과를 ERD 검토본에 반영 |
| `hanjooheon` | 한주헌 | API·화면 설계 검토본 (개인 이름 브랜치 — 이후 기능 이름으로 통일) |

**구현·테스트 단계**

| 브랜치 | 작성자 | 용도 (WBS) |
|---|---|---|
| `feature/setup-backend` | 문수빈 | Django 초기 설정(DRF·JWT·CORS·.env·커스텀 User), ERD v2 확정 (2.1) |
| `feature/data-preprocess` | 문수빈 | 웨이퍼·SECOM 모델과 전처리 fixture (WM-811K 1,000장, SECOM 1,567샘플) |
| `feature/accounts-api` | 한주헌 | 회원가입·JWT·프로필·팔로우 API (2.4) |
| `feature/fab-api` | 문수빈 | 로트·웨이퍼 조회·필터·대시보드·북마크 API (2.5) — `feature/recommend-api`에 포함해 함께 병합 |
| `feature/recommend-api` | 문수빈 | 2.5 fab API + 유사 웨이퍼 추천·Precision@6 평가(2.8) + SECOM·SPC API(2.7) |
| `feature/community-api` | 한주헌 | 사례·댓글·좋아요·북마크 API (2.6) |
| `feature/report-recommend` | 문수빈 | 맞춤·관련 사례 추천 API (2.8) |
| `feature/ai-assist` | 문수빈 | AI 원인 가설·작성 보조 API (2.9) |
| `feature/setup-frontend` | 한주헌 | Vue 초기 설정 (3.1) |
| `feature/fe-auth` | 한주헌 | 로그인·회원가입·프로필 화면 |
| `feature/fe-wafer-map` | 한주헌 | 웨이퍼 맵 Canvas 컴포넌트 |
| `feature/fe-dashboard` | 한주헌 | 수율 대시보드·로트 상세 |
| `feature/fe-wafer` | 한주헌 | 웨이퍼 탐색·상세, 추천·AI 영역 |
| `feature/fe-home` | 한주헌 | 홈 화면·맞춤 사례 추천 |
| `feature/fe-reports` | 문수빈 | 사례 게시판 목록·상세·작성, AI 작성 보조 (3.7) |
| `feature/fe-spc` | 문수빈 | 공정 변수 화면·SPC 관리도 (3.6). 처음 만든 `feature/fe-secom`이 병합되지 않아 다시 반영 |
| `feature/integration` | 한주헌 | FE↔BE 통합, JWT 갱신·권한 점검 (4.1) |
| `feature/ai-prompt-v2` | 한주헌 | 원인 가설 프롬프트 v2, 근거 검증 (4.4) |
| `feature/test` | 문수빈 | 권한 시나리오·N+1 테스트, 버그 수정 (4.2·4.3) |
| `feature/demo-data` | 문수빈 | 데모 데이터 명령, 제출용 db.sqlite3 (4.5) |
| `fix/wafer-map-round` | 문수빈 | 직사각형 다이 웨이퍼 맵 원형 표시 |

### 커밋 이력

GitLab 커밋 그래프 스크린샷

![GitLab 커밋 그래프](docs/git-graph.png)

## 9. 이슈 기록

| 날짜 | 문제 상황 | 원인 | 해결 |
|---|---|---|---|
| 2026-12-10 | 기획 단계에서는 문서 파일을 기능별 브랜치로 나눠 작업해 충돌이 발생하지 않음 | — | 구현 단계부터 발생하는 충돌은 여기에 원인과 해결 방법을 기록 |
| 2026-12-10 | `feature/community-api`에 `develop`을 병합할 때 `backend/config/urls.py` 충돌 | 두 브랜치가 같은 위치에 앱 URL을 추가함 | 중복된 회원 URL을 한 줄로 정리하고 회원·웨이퍼·커뮤니티·분석 URL을 모두 등록함 |
| 2026-12-10 | WM-811K pickle 로드 시 `__builtin__.slice` 오류 | Python 2에서 저장된 pickle | 허용 목록 기반 unpickler에 Python 2 이름 매핑(`_compat_pickle`) 추가 |
| 2026-12-10 | 원본 컬럼명이 `trianTestLabel`(오타), 정상 라벨이 소문자 `none` | 원본 데이터 표기 | 별칭으로 처리하고 라벨 표기는 원본 그대로 사용 (`docs/data-check.md`) |
| 2026-12-11 | `feature/recommend-api`·`feature/report-recommend` MR에서 `config/urls.py` 다시 충돌 | 여러 브랜치가 같은 파일 끝에 URL을 추가함. PowerShell `Set-Content`로 고치면서 인코딩·줄바꿈까지 바뀌어 충돌 범위가 커짐 | `develop` 버전을 받은 뒤 필요한 한 줄만 UTF-8(BOM 없음)로 추가해 해결. 이후 `include` 순서를 정해 두고 한 줄씩만 추가 |
| 2026-12-11 | 작업 브랜치에 develop 코드가 없거나, develop에 직접 커밋됨 | 브랜치를 master에서 만들거나 브랜치 전환을 빠뜨림 | develop에서 브랜치를 만들고, 잘못된 커밋은 새 브랜치로 옮긴 뒤 develop을 `origin/develop`으로 되돌림 |
| 2026-12-11 | GMS 호출 시 NotFoundError | GMS 주소(`GMS_BASE_URL`)가 잘못됨 | 주소 수정. 또 주소가 비어 있으면 키가 기본 OpenAI 주소로 전송될 수 있어, 비어 있으면 호출 전에 막도록 수정하고 테스트 추가 |
| 2026-12-11 | 관리자 로그인 후 DRF 화면에서 API가 401 | JWT 인증만 켜져 있었음 | 개발 확인용으로 SessionAuthentication 추가 |
| 2026-12-11 | 머지 후 프론트 실행 시 `chart.js` import 오류 | 다른 팀원이 추가한 패키지가 설치되지 않음 | `npm install` (package.json이 바뀌면 pull 후 설치) |
| 2026-12-21 | 새 PC에서 clone 후 `backend` 폴더가 없음 | 기본 브랜치 master에는 아직 구현 코드가 없음 | `git switch develop` 후 진행 |
| 2026-12-21 | `loaddata fab_processstep` 실행 시 fixture를 찾지 못함 | fixture가 앱 폴더가 아닌 `backend/fixtures/`에 있음 | 경로(`fixtures/...json`)를 붙여 실행. README 명령도 수정 |
| 2026-12-21 | 테스트에서 사례 API가 본문 5칸을 모두 보내야만 저장됨 | 모델 TextField가 serializer에서 필수로 잡혀 "섹션 하나 이상" 검증과 맞지 않음 | 섹션 필드를 `required: False`로 수정 (`docs/test-report.md`) |
| 2026-12-21 | develop의 공정 변수 화면이 "준비 중" 상태 | 3.6 SPC 화면 브랜치(`feature/fe-secom`)가 develop에 병합되지 않음 | `feature/fe-spc`로 다시 반영. 이후 WBS 항목별로 머지 여부를 커밋 그래프에서 확인 |
| 2026-12-21 | 데모 계정 `demo_cmp`의 맞춤 추천에 CMP 사례가 안 나옴 | CMP 사례를 모두 본인이 써서 "내 글 제외" 규칙에 걸림 | 각 계정의 관심 공정 사례를 다른 계정이 쓰도록 `seed_demo` 수정 |
| 2026-12-21 | `db.sqlite3`가 `git add`되지 않음 | `.gitignore`의 `*.sqlite3` | `!backend/db.sqlite3` 예외를 추가해 제출용 DB만 추적 |
| 2026-12-21 | 커밋 작성자가 다른 사람 이름으로 기록됨 (4건) | 공용 강의장 PC에 이전 사용자의 전역 Git 설정이 남아 있었고, 새 PC 설정 시 `user.name`·`user.email` 확인을 빠뜨림 | 전역 설정을 본인 것으로 수정, `.mailmap`으로 기존 커밋의 실제 작성자 연결, 원칙 점검에 기록 |
| 2026-12-21 | 일부 웨이퍼 맵이 타원으로 보임 | WM-811K에 다이가 직사각형인 웨이퍼가 있는데 다이 1개를 정사각형 1칸으로 그림 | 맵을 정사각형 틀에 맞춰 그려 실제 웨이퍼처럼 원형으로 표시 |

## 10. 기획·설계 회고

### 한주헌 (팀장)
- **학습한 내용**: 화면 흐름을 먼저 그리고 나니 각 화면에 필요한 데이터가 보였고, 거기서 API 목록이 자연스럽게 나왔다. 좋아요를 POST/DELETE로 나누고 AI 리포트는 새로 생성할 때 201, 캐시를 재사용할 때 200을 주도록 정하면서, RESTful 설계가 URL 모양만이 아니라 상태 코드까지 포함한다는 것을 배웠다.
- **어려웠던 부분**: 반도체 공정이라는 낯선 도메인을 화면과 기능으로 옮기는 것이 어려웠다. 웨이퍼 상세 화면에 맵, 유사 웨이퍼, AI 가설, 관련 사례를 한 번에 보여 주기로 정하면서 서비스의 핵심 흐름이 분명해졌다. 2주 일정에 맞춰 작업을 1~2일 단위로 쪼개고 선행 작업을 정하는 것도 생각보다 시간이 많이 들었다.
- **새로 배운 것**: Vite의 `VITE_` 환경 변수는 빌드 결과에 그대로 들어가기 때문에 비밀 키를 넣으면 안 된다는 것, 그래서 AI 호출은 반드시 Django 서버를 거쳐야 한다는 것을 알게 됐다. JWT는 access 토큰을 짧게 두고 refresh 토큰을 회전시키는 방식으로 정리했다.
- **느낀 점**: 팀장으로서 저장소를 세팅하고 브랜치 전략과 커밋 규칙을 먼저 정해 두니, 두 사람이 같은 문서를 동시에 수정해도 충돌 없이 진행할 수 있었다. 서로의 브랜치를 상대가 확인하고 병합하는 규칙을 구현 단계에서도 지켜서, 각자 상대방 코드를 설명할 수 있는 팀이 되고 싶다.

### 문수빈 (팀원)
- **학습한 내용**: 서비스 기획 → 요구사항 명세 → ERD → API 설계가 하나로 이어진다는 것을 직접 확인했다. 요구사항을 먼저 번호로 정리해 두니 ERD의 필드와 API 목록을 빠뜨리지 않고 만들 수 있었다. 데이터 쪽에서는 WM-811K와 SECOM을 조사하면서 데이터의 규모, 라벨 분포, 이용 조건을 기획 단계에서 먼저 확인해야 한다는 것을 배웠다.
- **어려웠던 부분**: 반도체 공정 데이터를 웹 서비스의 필수 요구사항(추천, 커뮤니티, AI 활용)에 자연스럽게 맞추는 것이 어려웠다. 공정 데이터는 API가 아니라 파일로 받아야 해서, 강사님 피드백에 따라 다른 PC에서도 재현되도록 전처리 결과와 데이터가 들어간 db.sqlite3를 저장소에 함께 올리는 방식으로 정했다. 또 WM-811K는 라이선스 표기가 없어서 원 논문 인용과 비상업 학습 목적 사용으로 정리했다.
- **새로 배운 것**: SECOM의 590개 변수는 이름이 익명화되어 있어서 특정 공정과 억지로 연결하면 안 된다는 점, 불량 비율이 약 14:1로 불균형하다는 점을 알게 됐다. 그래서 공정 연결은 하지 않고 관리 한계 이탈과 Pass/Fail 차이 같은 통계만 다루기로 했다. 추천도 "설명할 수 있는" 방식이어야 한다고 생각해서, 웨이퍼를 40개 구역으로 나눈 불량 밀도 벡터의 코사인 유사도로 설계했다.
- **느낀 점**: AI 기능은 그럴듯한 답을 만드는 것보다 틀린 답을 단정하지 않게 막는 설계가 더 중요하다고 느꼈다. 그래서 원인 분석 결과를 '가설'과 확신도로 표시하고 근거 데이터를 함께 보여 주도록 했다. 기획서 초안은 생성형 AI로 만들고 명세서 요구사항과 하나씩 대조하며 다듬었는데, AI가 빠르게 초안을 주는 대신 무엇을 확인해야 하는지 판단하는 것은 결국 내 몫이라는 것을 느꼈다. 구현 단계에서는 실제 데이터로 수율과 불량 패턴을 다뤄 보면서 공정 엔지니어 관점의 데이터 분석 역량을 키우고 싶다.
