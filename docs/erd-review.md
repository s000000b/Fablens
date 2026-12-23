# ERD 및 Use Case 검토본 (F-D102)

> 작성: 문수빈 · 기준: `docs/erd.dbml`, `docs/erd.png`, `docs/usecase.png`
> 상태: **검토본**. 실제 데이터 확인 결과(`docs/data-check.md`, 2026-12-10)를 6장에 반영했다.

## 1. 앱별 모델 확인

| 앱 | 모델 | 확인 결과 |
|---|---|---|
| accounts | User | 확인 |
| fab | Lot, Wafer, ProcessStep | 확인, 제약 조건 추가 필요 (2장) |
| analytics | SecomSample, ProcessVariable | 확인, 다른 모델과 FK 없음 (의도된 설계) |
| community | CaseReport, Comment | 확인, 삭제 규칙 명시 필요 (3장) |
| ai_assist | AIReport | 확인, 조회용 인덱스 추가 권장 |

## 2. 모델·필드 검토 결과

### accounts.User
| 필드 | 자료형 | null/blank | 검토 의견 |
|---|---|---|---|
| nickname | CharField(30) | blank 허용 | 가입 시 미입력 가능 |
| bio | TextField | blank 허용 | |
| interest_steps | M:N → ProcessStep | blank 허용 | 추천 콜드스타트용. 가입 화면에서 선택을 권장하되 필수는 아님 |
| followings | M:N → self | blank 허용 | `symmetrical=False`, `related_name="followers"` 필요 |

> ⚠️ **Day 2 Django 세팅 시 주의**: `AUTH_USER_MODEL = "accounts.User"`를 **첫 migrate 전에** 설정해야 한다. 나중에 바꾸면 DB를 처음부터 다시 만들어야 한다.

### fab.Lot / fab.Wafer
| 필드 | 자료형 | 검토 의견 |
|---|---|---|
| Lot.lot_name | CharField(20), unique | WM-811K `lotName` 값 사용 (실제 길이는 data-check에서 확인) |
| Lot.avg_yield | Float (0~1) | 적재 시 계산해서 저장 (조회 성능용 중복 저장) |
| Wafer.lot | FK → Lot | CASCADE |
| Wafer.wafer_index | Integer | **`(lot, wafer_index)` UniqueConstraint 추가** — 같은 로트 안 중복 여부는 data-check에서 확인 |
| Wafer.map_data | JSON (2D, 0/1/2) | 0=빈 영역, 1=정상, 2=불량 |
| Wafer.failure_type | CharField(choices) | 원본 표기를 그대로 사용 (`none` 소문자 여부는 data-check에서 확정) |
| Wafer.split | CharField | 원본 `trainTestLabel` (Training/Test) |
| Wafer.yield_rate | Float (0~1) | 정상 ÷ (정상 + 불량) |
| Wafer.feature_vector | JSON (41차원) | Day 2~3에 구현 |

- **라벨이 없는 웨이퍼는 적재하지 않는다.** 추천 결과를 검증하고 화면에 표시하려면 패턴 라벨이 필요하다.

### fab.ProcessStep
- 공정 단계 마스터 데이터: 포토, 식각, 증착, CMP, 이온주입, 세정, 기타.
- fixture로 함께 적재한다.

### analytics.SecomSample / ProcessVariable
- WM-811K와 출처가 다른 독립 데이터다. **Wafer·Lot과 FK를 연결하지 않는다.**
- 변수 이름이 익명화되어 있으므로 ProcessStep과도 연결하지 않는다.
- `is_fail`: 라벨 파일 값이 `1`이면 True (`-1`은 Pass).
- `measured_at`: 라벨 파일의 시각 문자열에서 변환. 형식은 data-check에서 확인한다.

### community.CaseReport / Comment
| 필드 | 검토 의견 |
|---|---|
| CaseReport.wafer | null 허용, **SET_NULL** — 웨이퍼 없이도 글 작성 가능 |
| CaseReport.failure_type | 웨이퍼를 연결했다면 그 웨이퍼의 패턴과 같아야 함 → Serializer `validate()`에서 검사 |
| CaseReport.process_step | null 허용, SET_NULL |
| CaseReport.author | CASCADE |
| like_users / bookmark_users | M:N → User, `related_name`을 각각 `liked_reports`, `bookmarked_reports`로 구분 (같은 User 대상 M:N이 두 개라 이름 충돌 방지 필요) |
| Comment.report | CASCADE |
| Comment.author | CASCADE |

### ai_assist.AIReport
| 필드 | 검토 의견 |
|---|---|
| wafer | FK, CASCADE |
| requested_by | **SET_NULL, null 허용** — 사용자 탈퇴 후에도 캐시 유지 |
| prompt_version | `(wafer, prompt_version, -created_at)` 인덱스 권장 → 캐시 조회 |
| output | JSON, 스키마 검증 통과한 결과만 저장 |

## 3. 관계 정리

| 관계 | 종류 | 삭제 규칙 |
|---|---|---|
| Lot → Wafer | 1:N | CASCADE |
| User → CaseReport, Comment | 1:N | CASCADE |
| Wafer → CaseReport | 1:N (선택) | SET_NULL |
| ProcessStep → CaseReport | 1:N (선택) | SET_NULL |
| Wafer → AIReport | 1:N | CASCADE |
| User → AIReport | 1:N | SET_NULL |
| User ↔ ProcessStep | M:N | 관심 공정 |
| User ↔ CaseReport | M:N × 2 | 좋아요, 북마크 |
| User ↔ Wafer | M:N | 웨이퍼 북마크 (선택 기능) |
| User ↔ User | M:N (self) | 팔로우 (선택 기능) |
| SECOM ↔ WM-811K | **없음** | 임의 FK 연결 금지 |

## 4. Use Case ↔ API 권한 대조

| Use Case | 사용자 | API 인증 (기획서 6장) | 일치 |
|---|---|---|---|
| 대시보드·웨이퍼 목록·상세 | 비로그인 | 공개 | ✅ |
| 사례 게시판 조회 | 비로그인 | 공개 | ✅ |
| 유사 웨이퍼 추천 | 로그인 | 로그인 필요 | ✅ ※ 웨이퍼 상세는 공개 화면이므로, 비로그인일 때 이 영역에 "로그인 후 이용" 안내를 표시 (화면 설계에 반영 요청 → 한주헌) |
| AI 원인 가설 | 로그인 | 로그인 필요 | ✅ ※ 위와 같은 안내 필요 |
| SECOM·SPC 분석 | 로그인 | 로그인 필요 | ✅ |
| 사례 작성·댓글·좋아요 | 로그인 | 작성 시 로그인 | ✅ |
| 맞춤 사례 추천 | 로그인 | 선택 (비로그인은 인기순) | ✅ |
| 데이터 적재 | 관리자 | `manage.py loaddata` (API 아님) | ✅ Use Case에 "관리 명령"으로 표기 |

## 5. 변경 요청 (dbml 반영 예정)

1. Wafer `(lot, wafer_index)` UniqueConstraint
2. CaseReport.wafer·process_step SET_NULL, AIReport.requested_by SET_NULL 명시
3. User.followings `symmetrical=False`, CaseReport M:N 두 개의 `related_name` 구분
4. AIReport 캐시 조회 인덱스

5. ProcessVariable에 `is_constant`(분산 0 여부) 필드 추가 — 제외 사유를 화면에 표시하기 위함

→ 2일차에 `docs/erd.dbml`과 ERD 이미지를 갱신한다.

## 6. 데이터 확인 결과 반영 (`docs/data-check.md` 기준)

| 미결 항목 | 확인 결과 | 결정 |
|---|---|---|
| WM-811K 로드 가능 여부 | 811,457행 로드 성공 (제한 언피클러, 파이썬 2 형식 pickle) | 사용 확정 |
| 패턴 라벨 표기 | `none`은 **소문자**, 나머지는 `Center`, `Donut`, `Edge-Loc`, `Edge-Ring`, `Loc`, `Near-full`, `Random`, `Scratch` | Wafer.failure_type choices에 원본 표기를 그대로 사용 |
| 라벨 있는 웨이퍼 | 172,950장 (나머지 638,507장은 라벨 없음) | 라벨 있는 웨이퍼만 적재 |
| 학습/평가 컬럼 | 원본 컬럼 이름이 `trianTestLabel` (**철자 오류**) | 적재 시 이 이름으로 읽어서 Wafer.split에 저장 |
| `(lotName, waferIndex)` 중복 | 0건 | UniqueConstraint 확정 |
| `lotName` 길이 | 최대 8자 | CharField(20) 유지 |
| `waferIndex` | 1~25 | PositiveSmallIntegerField로 충분 |
| 맵 값 | 0, 1, 2만 존재 | 0=빈 영역, 1=정상, 2=불량 확정 |
| 맵 크기 | 세로 6~300, 가로 3~205 (가장 흔한 크기 32×29) | JSON 저장 유지. 목록 API에는 맵을 넣지 않음 (NFR-05) |
| SECOM | 1,567개, 시각 변환 실패 0건, 시간순 정렬 | `measured_at` 형식(일/월/년 시:분:초) 확정 |

### 샘플링 주의 (Day 2~3 전처리 반영)

- 라벨 있는 웨이퍼는 10,762개 로트에 흩어져 있고, 로트당 평균 16.1장이다. 로트 단위로 약 1,000장을 뽑으면 60개 남짓한 로트만 들어간다.
- 희귀 패턴은 포함된 로트가 적다: `Near-full` 137개 로트, `Donut` 233개 로트, `Random` 449개 로트.
- **무작위로 로트를 고르면 희귀 패턴이 거의 빠질 수 있다.** 그래서 희귀 패턴이 들어 있는 로트를 먼저 고르고, 나머지 로트로 1,000장을 채운다.
- `Near-full`의 평균 수율은 약 0.10으로 다른 패턴보다 훨씬 낮다. 대시보드 수율 분포가 이 값 때문에 치우치지 않는지 확인한다.
