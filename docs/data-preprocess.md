# 데이터 전처리 결과

> `data_pipeline/preprocess_*.py` 실행 결과로 자동 작성된다. 숫자를 손으로 고치지 않는다.

<!-- wm811k:start -->
## WM-811K 전처리 (WBS 2.2)

- 실행 시각: 2026-12-10 16:33 · Python 3.12.10 · pandas 2.3.3 · numpy 2.5.5
- 입력: `LSWMD.pkl` · SHA-256 `1d04fccb3dd3176b…` · 라벨 있는 웨이퍼 172,950장
- 옵션: 불량 패턴별 85장, 정상(none) 320장, seed 42

### 샘플 결과

- 웨이퍼 **1,000장** · 로트 **122개** (로트당 평균 8.2장, 최대 25장)
- 정상·불량이 섞인 로트: 85개
- 수율 평균 0.758 · 중앙값 0.866

| 패턴 | 웨이퍼 수 |
|---|---|
| `none` | 320 |
| `Near-full` | 85 |
| `Loc` | 85 |
| `Edge-Loc` | 85 |
| `Scratch` | 85 |
| `Random` | 85 |
| `Edge-Ring` | 85 |
| `Donut` | 85 |
| `Center` | 85 |

### 생성 파일

| 파일 | 건수 | 크기 |
|---|---|---|
| backend/fixtures/fab_processstep.json | 7 | 1.0 KB |
| backend/fixtures/fab_lot.json | 122 | 11.5 KB |
| backend/fixtures/fab_wafer.json | 1000 | 4.76 MB |

### 적재 방법

```
cd backend
python manage.py migrate
python manage.py loaddata fixtures/fab_processstep.json fixtures/fab_lot.json fixtures/fab_wafer.json
```

### 참고

- 로트 수율(`avg_yield`)과 웨이퍼 수(`wafer_count`)는 **샘플에 포함된 웨이퍼 기준**이다. 원본 로트 전체 수율이 아니다.
- 특징 벡터 41차원 = 5개 링 × 8개 섹터 불량 밀도 + 전체 불량률 (유사 웨이퍼 추천 FR-09에 사용).
- 원본 데이터 출처: WM-811K (Wu et al., IEEE TSM 2015), 비상업 학습 목적.
<!-- wm811k:end -->

<!-- secom:start -->
## SECOM 전처리 (WBS 2.3)

- 실행 시각: 2026-12-10 16:33 · Python 3.12.10 · pandas 2.3.3 · numpy 2.5.5
- 샘플 **1,567개** (Fail 104 / Pass 1,463) · 변수 **590개**
- 관리도 계산 대상(결측 50% 이하·분산>0): **446개** · 핵심 변수(중요도 상위 20): [28, 59, 103, 112, 121, 122, 124, 125, 127, 129, 130, 155, 180, 316, 428, 452, 510, 573, 575, 577]
- 측정 시각은 원본 문자열 그대로 `+09:00`(프로젝트 시간대)로 저장 — 원본 시간대는 공개되지 않음

### 핵심 변수

| 변수 번호 | 중요도 |t| | 결측률 | 관리 한계 이탈 샘플 | 그중 Fail |
|---|---|---|---|---|
| 129 | 5.71 | 0.6% | 0 | 0 |
| 59 | 5.48 | 0.4% | 5 | 1 |
| 103 | 5.29 | 0.1% | 8 | 2 |
| 28 | 4.46 | 0.1% | 0 | 0 |
| 316 | 4.07 | 0.1% | 10 | 0 |
| 125 | 4.06 | 0.6% | 17 | 0 |
| 130 | 3.93 | 0.6% | 4 | 0 |
| 122 | 3.83 | 0.6% | 6 | 0 |
| 127 | 3.76 | 0.6% | 6 | 0 |
| 573 | 3.74 | 0.0% | 53 | 0 |
| 124 | 3.71 | 0.6% | 2 | 0 |
| 112 | 3.70 | 45.6% | 10 | 0 |
| 180 | 3.66 | 0.1% | 5 | 0 |
| 428 | 3.64 | 0.6% | 17 | 0 |
| 575 | 3.63 | 0.0% | 57 | 0 |
| 510 | 3.62 | 0.1% | 34 | 7 |
| 452 | 3.55 | 0.1% | 6 | 0 |
| 155 | 3.54 | 0.6% | 17 | 0 |
| 121 | 3.54 | 0.6% | 5 | 0 |
| 577 | 3.48 | 0.0% | 55 | 1 |

### 생성 파일

| 파일 | 건수 | 크기 |
|---|---|---|
| backend/fixtures/analytics_secomsample.json | 1567 | 5.81 MB |
| backend/fixtures/analytics_processvariable.json | 590 | 120.6 KB |

```
python manage.py loaddata fixtures/analytics_secomsample.json fixtures/analytics_processvariable.json
```

- 변수의 실제 의미(장비·센서)는 익명화되어 있어 공정 이름을 붙이지 않는다.
- 중요도는 두 그룹 평균 차이의 크기일 뿐, 원인을 뜻하지 않는다.
<!-- secom:end -->
