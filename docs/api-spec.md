# FabLens REST API 명세 · Day 1 검토본

기획서 6장과 [ERD](erd.dbml)를 기준으로 작성했다. 아래 ID, 수치, 토큰, 본문은 가상 예시다. 세부 필드와 오류 처리 규칙은 팀 리뷰에서 확인한다. 화면별 사용처는 [화면 명세](screen-spec.md)를 참고한다.

## 공통 계약

- Base URL은 `/api/v1`이다. 아래 경로에는 이 접두사를 생략했다. 본문은 JSON이며 인증은 `Authorization: Bearer <access>`를 사용한다.
- 표에서 **공개**는 비로그인 허용, **로그인**은 유효한 access 필요, **작성자**는 서버가 대상의 작성자까지 검사한다는 뜻이다. **선택 인증**은 비로그인 접근과 로그인 개인화를 모두 지원한다.
- 페이지 목록은 `{"count":1,"next":null,"previous":null,"results":[...]}` 형태로 20개씩 반환한다. 목록이 비면 `count: 0`과 `results: []`를 반환한다. 추천 묶음과 차트 데이터의 배열은 페이지 목록과 구분한다.
- 수율은 정상 다이 / (정상 + 불량 다이)로 계산해 0~1로 전달하고 Vue에서 ×100 한다. 로트 평균은 유효한 개별 웨이퍼 수율의 평균이다. 유효 다이가 0개인 데이터는 수율 집계에서 제외하고 상세에서 `null`로 표시하는 안을 검토한다.
- 정수 ID와 ISO 8601 시각을 사용한다. 조회 전용 요청은 JSON 본문 없이 보낸다. 표의 응답은 핵심 필드 예시이며, `목록(…)`은 공통 페이지 계약을 적용한다.
- `200` 조회·수정·캐시 재사용, `201` 생성, `204` 삭제·해제·로그아웃(본문 없음). 오류는 `400` 검증 실패, `401` 인증 필요·만료, `403` 권한 부족, `404` 대상 없음, `429` AI 호출 한도, `502` GMS 호출·응답 검증 실패다. 예시 오류는 `{"title":["이 필드는 필수 항목입니다."]}` 또는 `{"detail":"대상을 찾을 수 없습니다."}`다.

## 회원 · 프로필

`User` 예시: `{"id":2,"username":"sample","nickname":"샘플","bio":"","interest_steps":[3]}`. 공개 프로필은 공개 필드와 팔로워·팔로잉 수를 제공한다. 비밀번호는 입력 전용이다.

| 메서드·경로 | 권한 · 성공 | 요청 예시 | 응답 예시 |
| --- | --- | --- | --- |
| POST `/accounts/signup/` | 공개 · 201 | `{"username":"sample","password":"<password>","nickname":"샘플","interest_steps":[3]}` | User |
| POST `/accounts/token/` | 공개 · 200 | `{"username":"sample","password":"<password>"}` | `{"access":"<access>","refresh":"<refresh>"}` |
| POST `/accounts/token/refresh/` | refresh 필요 · 200 | `{"refresh":"<refresh>"}` | `{"access":"<new_access>","refresh":"<new_refresh>"}` |
| POST `/accounts/logout/` | 로그인 · 204 | `{"refresh":"<refresh>"}` | 본문 없음 |
| GET `/accounts/me/` | 로그인 · 200 | — | User |
| PATCH `/accounts/me/` | 로그인 · 200 | `{"nickname":"새 이름","bio":"소개","interest_steps":[3,4]}` | 변경된 User |
| GET `/users/{username}/` | 공개 · 200 | `/users/sample/` | `{"id":2,"username":"sample","nickname":"샘플","bio":"","follower_count":0,"following_count":1}` |
| POST / DELETE `/users/{username}/follow/` | 로그인 · 201 / 204 | 본문 없음 | POST `{"is_following":true}`, DELETE 본문 없음. 선택 기능 |

access는 30분, refresh는 1일이다. refresh 갱신 시 새 쌍을 발급하고 이전 refresh는 블랙리스트에 등록한다. 로그아웃은 본인 refresh를 폐기한다. 중복 아이디, 존재하지 않는 관심 공정, 자기 팔로우는 검증 오류로 처리하는 안이다.

## 수율 · 웨이퍼

| 메서드·경로 | 권한 · 성공 | 요청 예시 | 응답 예시 |
| --- | --- | --- | --- |
| GET `/process-steps/` | 공개 · 200 | — | `[{"id":3,"code":"ETCH","name":"식각","description":""}]` |
| GET `/dashboard/summary/` | 공개 · 200 | — | `{"wafer_count":1,"avg_yield":0.67,"pattern_counts":[{"failure_type":"Loc","count":1}],"yield_histogram":[{"min":0.6,"max":0.7,"count":1}],"lowest_yield_lots":[{"id":7,"lot_name":"LOT-7","avg_yield":0.67}]}` |
| GET `/lots/` | 공개 · 200 | `?ordering=avg_yield&page=1` | 목록(`{"id":7,"lot_name":"LOT-7","wafer_count":1,"avg_yield":0.67}`) |
| GET `/lots/{id}/` | 공개 · 200 | `/lots/7/` | 로트 요약 + `pattern_counts` + `wafers`(웨이퍼 요약 배열) |
| GET `/wafers/` | 공개 · 200 | `?failure_type=Loc&lot=7&yield_min=0.6&yield_max=0.8&ordering=-yield_rate&page=1` | 목록(웨이퍼 요약) |
| GET `/wafers/{id}/` | 공개 · 200 | `/wafers/42/` | 아래 상세 예시 |
| GET `/wafers/{id}/similar/` | 로그인 · 200 | `?k=6` | `{"base":{"id":42,"failure_type":"Loc"},"results":[{"id":43,"failure_type":"Loc","yield_rate":0.8,"similarity":0.91,"thumbnail":[[1,2]]}]}` |
| POST / DELETE `/wafers/{id}/bookmark/` | 로그인 · 201 / 204 | 본문 없음 | POST `{"is_bookmarked":true}`, DELETE 본문 없음. 선택 기능 |

웨이퍼 요약 예시: `{"id":42,"lot":7,"wafer_index":1,"failure_type":"Loc","yield_rate":0.6667,"defect_count":1,"thumbnail":[[1,2]]}`. 필터 범위는 0~1이며 하한이 상한을 초과하면 400이다. `"None"`은 데이터의 패턴 라벨이고 `null`은 라벨 누락을 나타내는 후보 표현이다. 추천은 자기 자신과 유사도 계산 불가 후보를 제외하고 결과가 비면 `results: []`를 반환한다.

### P5 웨이퍼 상세 예시

`GET /api/v1/wafers/42/` → `200 OK`

```json
{
  "id": 42,
  "lot": 7,
  "wafer_index": 1,
  "die_size": 3,
  "height": 2,
  "width": 2,
  "failure_type": "Loc",
  "yield_rate": 0.6667,
  "defect_count": 1,
  "map_data": [[0, 1], [2, 1]],
  "zone_density": [
    {"ring": 4, "sector": 2, "valid_count": 1, "defect_count": 1, "density": 1.0}
  ]
}
```

`map_data`는 `height × width`의 2차원 배열이다. 0은 빈 영역, 1은 정상, 2는 불량이다. 예시의 유효 다이는 3개이고 정상은 2개라 화면에 66.67%로 표시한다. `zone_density`는 응답 필드 제안이다. 예시는 배열 항목 하나를 보여 준다. 5개 링과 8개 섹터의 인덱스·정렬·경계와 빈 구역의 `null` 표현은 데이터 담당자와 확인한다.

## SECOM · SPC

| 메서드·경로 | 권한 · 성공 | 요청 예시 | 응답 예시 |
| --- | --- | --- | --- |
| GET `/secom/summary/` | 로그인 · 200 | — | `{"sample_count":20,"fail_count":1,"fail_rate":0.05,"start_at":"2026-01-01T00:00:00Z","end_at":"2026-01-02T00:00:00Z"}` |
| GET `/secom/variables/` | 로그인 · 200 | `?selected=true&ordering=-importance&page=1` | 목록(`{"index":4,"missing_rate":0.05,"mean":10,"std":1,"ucl":13,"lcl":7,"importance":0.8,"is_selected":true}`) |
| GET `/secom/variables/{index}/spc/` | 로그인 · 200 | `/secom/variables/4/spc/` | `{"index":4,"cl":10,"ucl":13,"lcl":7,"points":[{"sample_no":1,"measured_at":"2026-01-01T00:00:00Z","value":14,"is_fail":false,"out_of_control":true}]}` |

시계열은 시간순으로 반환한다. 결측값은 `null`을 사용하고 차트에서는 끊긴 구간으로 표시한다. 관리 한계 이탈과 Fail 라벨은 독립 표시한다. SECOM은 WM-811K와 별개의 데이터다.

## 사례 · 댓글 · 추천

사례 POST와 PUT의 예시 본문은 `{"title":"Loc 웨이퍼 사례","wafer":42,"process_step":3,"failure_type":"Loc","symptom":"국소 불량 관찰","analysis":"분포 확인","root_cause":"추정 원인 검토 중","action":"추가 검사 계획","result":"미검증"}`이다. `wafer`와 `process_step`은 ERD에 따라 `null`을 허용한다. 상세 응답은 작성 본문에 `id`, `author`, `view_count`, `like_count`, `bookmark_count`, `is_liked`, `is_bookmarked`, `created_at`, `updated_at`을 포함하는 안이다. 작성자는 인증 사용자로 설정한다. 요약 응답에는 제목·작성자·패턴·공정·좋아요 수·작성 시각을 사용한다.

| 메서드·경로 | 권한 · 성공 | 요청 예시 | 응답 예시 |
| --- | --- | --- | --- |
| GET / POST `/reports/` | 공개 / 로그인 · 200 / 201 | GET `?search=Loc&failure_type=Loc&step=3&page=1`, POST 위 본문 | 목록(사례 요약) / 생성된 상세 |
| GET / PUT / PATCH / DELETE `/reports/{id}/` | 공개 / 작성자 · 200 / 200 / 200 / 204 | PUT 전체 입력, PATCH `{"title":"수정 제목"}`, GET·DELETE 본문 없음 | 조회·변경된 상세 / DELETE 본문 없음 |
| POST / DELETE `/reports/{id}/like/` | 로그인 · 201 / 204 | 본문 없음 | POST `{"is_liked":true,"like_count":1}`, DELETE 본문 없음 |
| POST / DELETE `/reports/{id}/bookmark/` | 로그인 · 201 / 204 | 본문 없음 | POST `{"is_bookmarked":true,"bookmark_count":1}`, DELETE 본문 없음 |
| GET / POST `/reports/{id}/comments/` | 공개 / 로그인 · 200 / 201 | POST `{"content":"확인했습니다."}` | 목록(댓글) / 생성된 댓글 |
| PATCH / DELETE `/reports/{id}/comments/{comment_id}/` | 작성자 · 200 / 204 | PATCH `{"content":"수정한 댓글"}` | 수정된 댓글 / DELETE 본문 없음 |
| GET `/reports/{id}/related/` | 공개 · 200 | — | `{"results":[{"id":9,"title":"관련 사례","failure_type":"Loc","process_step":3}]}` |
| GET `/recommendations/reports/` | 선택 인증 · 200 | — | `{"results":[{"id":9,"title":"추천 사례","failure_type":"Loc","process_step":3}]}` |

댓글 예시: `{"id":5,"author":{"id":2,"username":"sample","nickname":"샘플"},"content":"확인했습니다.","created_at":"2026-12-10T09:00:00Z"}`. 비로그인 사례 추천은 인기순, 로그인 추천은 관심 공정과 활동 기반이다. 댓글 경로의 글 ID와 댓글의 실제 소속이 다르면 404다.

## AI 원인 가설 · 작성 보조

| 메서드·경로 | 권한 · 성공 | 요청 예시 | 응답 예시 |
| --- | --- | --- | --- |
| GET `/wafers/{id}/ai-reports/` | 로그인 · 200 | — | `{"report":null}`(생성 이력 없음) 또는 `{"report":{...}}` |
| POST `/wafers/{id}/ai-reports/` | 로그인 · 201 / 200 | `{"regenerate":false}` | 아래 리포트 예시. 새 생성은 201, 캐시 재사용은 200 |
| POST `/ai/report-drafts/` | 로그인 · 200 | `{"mode":"draft","notes":"국소 불량 관찰"}` 또는 `{"mode":"proofread","sections":{"symptom":"국소 불량 관찰"}}` | draft `{"sections":{"symptom":"국소 불량이 관찰되었다.","analysis":"","root_cause":"","action":"","result":""}}`, proofread `{"sections":{"symptom":"국소 불량이 관찰되었다."},"changes":["문장 종결을 정리했습니다."]}`. 선택 기능 |

```json
{
  "id": 88,
  "prompt_version": "v1",
  "cached": false,
  "output": {
    "pattern_summary": "국소 불량이 관찰됨",
    "hypotheses": [
      {
        "process_step": "식각",
        "reason": "국소 균일도 점검 후보",
        "evidence": ["한 구역에서 불량 다이 관찰"],
        "confidence": "low"
      }
    ],
    "next_checks": ["공정 로그와 검사 이력을 확인"]
  }
}
```

같은 웨이퍼와 프롬프트 버전의 결과를 재사용한다. 사용자당 하루 30회 제한 계획을 적용하고, 응답 검증 실패 시 1회 재시도 후 실패하면 502를 반환한다. 화면에는 원인 **가설**과 근거를 표시한다. GMS는 Django 서버가 호출하며 `GMS_API_KEY`, `GMS_BASE_URL`, `DJANGO_SECRET_KEY`는 서버 환경에 둔다. Vue의 공개 환경 변수는 `VITE_API_BASE_URL`을 사용한다.

## 팀 검토에서 결정할 사항

| 주제 | 검토할 결정 |
| --- | --- |
| 웨이퍼 관련 사례 | P5 조회 경로 및 패턴·공정 매칭 기준. 별도 경로 추가와 기존 목록 조회 재사용의 동작을 확인 |
| 썸네일·로트 | `thumbnail` 배열 최대 크기, 축소 시 불량 표시 방식, 로트 상세 웨이퍼 배열 상한·페이지 방식 |
| 프로필·홈 | 작성 글, 내 북마크의 조회 경로와 공개 범위, 팔로우 상태 필드, 최근 사례 정렬 |
| 웨이퍼 데이터 | 유효 다이 0개 및 라벨 누락 처리, 40구역의 인덱스와 빈 구역 표현, 정렬·`k` 허용 범위 |
| 안전한 재요청 | 좋아요·북마크·팔로우 중복 요청의 상태 코드, 생성·수정 요청의 재시도 정책 |
| AI 계약 | 캐시 첫 조회의 빈 응답 형태, 강제 재생성 권한, 한도 차감 기준과 응답 필드 검증 |
