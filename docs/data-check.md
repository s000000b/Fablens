# 데이터 로드 사전 검증 (F-D103, F-D107)

> 이 문서는 `data_pipeline/check_wm811k.py`, `data_pipeline/check_secom.py`를 **실제로 실행한 결과**로 자동 작성된다.
> 숫자를 손으로 고치지 않는다. 다시 확인하려면 스크립트를 다시 실행한다.
> 원본 데이터(`data_pipeline/raw/`)는 저장소에 올리지 않는다 (`.gitignore`).

<!-- wm811k:start -->
## 1. WM-811K (LSWMD.pkl)

- 실행 시각: 2026-12-10 15:32 · Python 3.12.10 · pandas 2.3.3 · numpy 2.5.5 · Windows
- 파일: `LSWMD.pkl` · 1,998.4 MB · SHA-256 `1d04fccb3dd3176b…`
- **결과: 로드 성공** (28초) · 객체 타입 `DataFrame`

### 1-1. 기본 구조

- 행 수: **811,457**
- 컬럼: `waferMap`, `dieSize`, `lotName`, `waferIndex`, `trianTestLabel`, `failureType`

| 컬럼 | dtype | 첫 행 값 예시 |
|---|---|---|
| dieSize | float64 | np.float64(1683.0) |
| lotName | object | np.str_('lot1') |
| waferIndex | float64 | np.float64(1.0) |
| trianTestLabel | object | array([['Training']], dtype='<U8') |
| failureType | object | array([['none']], dtype='<U4') |

- 참고: 원본 컬럼 이름이 `trianTestLabel`(철자 오류)이다. 적재 스크립트에서 이 이름으로 읽는다.

### 1-2. 불량 패턴 라벨 (`failureType`)

- 라벨 있음: **172,950** / 라벨 없음: 638,507

| 라벨 (원본 표기 그대로) | 웨이퍼 수 |
|---|---|
| (없음) | 638,507 |
| `none` | 147,431 |
| `Edge-Ring` | 9,680 |
| `Edge-Loc` | 5,189 |
| `Center` | 4,294 |
| `Loc` | 3,593 |
| `Scratch` | 1,193 |
| `Random` | 866 |
| `Donut` | 555 |
| `Near-full` | 149 |

### 1-3. 학습/평가 구분 (`trianTestLabel`)

| 값 | 웨이퍼 수 |
|---|---|
| (없음) | 638,507 |
| `Test` | 118,595 |
| `Training` | 54,355 |

### 1-4. 웨이퍼 맵 (`waferMap`)

- 배열 크기 종류: 632가지 · 세로 6~300 · 가로 3~205
- 2차원이 아닌 배열: 0개

| 많이 나오는 크기 (세로, 가로) | 웨이퍼 수 |
|---|---|
| (32, 29) | 108,687 |
| (25, 27) | 64,083 |
| (49, 39) | 39,323 |
| (26, 26) | 30,078 |
| (30, 34) | 29,513 |
| (33, 33) | 23,886 |
| (33, 29) | 20,276 |
| (39, 37) | 15,327 |

- 셀 값 분포 (무작위 3,000장 표본): `0` 1,489,324, `1` 4,905,247, `2` 348,051
- 기대값: 0=빈 영역, 1=정상 다이, 2=불량 다이 → **일치**

### 1-5. 수율 (정상 ÷ (정상 + 불량), 라벨 있는 웨이퍼 20,000장)

- 평균 0.882 · 중앙값 0.894 · 최소 0.000 · 최대 0.993 · 계산 불가 0

| 패턴 | 평균 수율 |
|---|---|
| `Center` | 0.765 |
| `Donut` | 0.701 |
| `Edge-Loc` | 0.816 |
| `Edge-Ring` | 0.848 |
| `Loc` | 0.846 |
| `Near-full` | 0.095 |
| `Random` | 0.516 |
| `Scratch` | 0.898 |
| `none` | 0.894 |

### 1-6. 로트 구조 (라벨 있는 웨이퍼 기준)

- 로트 수: 10,762 · 로트당 웨이퍼 수 평균 16.1 (최소 1, 최대 25)
- `lotName` 길이 최대 8자 → Lot.lot_name CharField(20) 충분
- `waferIndex` 범위 1~25
- (lotName, waferIndex) 중복: **0건** → UniqueConstraint 가능

- 패턴 종류: 9종 → 목표(9종) 충족

| 패턴 | 포함된 로트 수 |
|---|---|
| `Center` | 1,648 |
| `Donut` | 233 |
| `Edge-Loc` | 3,211 |
| `Edge-Ring` | 1,075 |
| `Loc` | 2,472 |
| `Near-full` | 137 |
| `Random` | 449 |
| `Scratch` | 1,059 |
| `none` | 6,591 |

- 약 1,000장 · 9종 포함 샘플링 가능 여부: 가능 (모든 패턴이 여러 로트에 걸쳐 존재)

- `dieSize` 범위: 3 ~ 48099

### 1-7. 로드에 사용된 객체 (제한 언피클러 기록)

`builtins.slice`, `numpy.core.multiarray._reconstruct`, `numpy.core.multiarray.scalar`, `numpy.dtype`, `numpy.ndarray`, `pandas.core.frame.DataFrame`, `pandas.core.indexes.base.Index`, `pandas.core.indexes.base._new_Index`, `pandas.core.indexes.range.RangeIndex`, `pandas.core.internals.managers.BlockManager`
<!-- wm811k:end -->

<!-- secom:start -->
## 2. SECOM (UCI, CC BY 4.0) — 심화

- 실행 시각: 2026-12-10 15:22 · Python 3.12.10 · pandas 2.3.3 · numpy 2.5.5 · Windows
- 출처: https://archive.ics.uci.edu/dataset/179/secom
- **결과: 로드 성공**

### 2-1. 파일 구조

| 파일 | 행 | 열 | 비고 |
|---|---|---|---|
| secom.data | 1,567 | 590 | 공백 구분, 결측은 NaN |
| secom_labels.data | 1,567 | 2 (라벨, 시각) | 라벨 -1=Pass, 1=Fail |

- 두 파일 행 수 일치: **예** (같은 순서의 행이 같은 샘플)
- 형식이 다른 라벨 줄: 0건 · 시각 변환 실패: 0건 · 기간 2008-07-19 11:55:00 ~ 2008-10-17 06:07:00
- 시각 순서 정렬 여부: 시간순

### 2-2. 라벨

| 라벨 | 샘플 수 |
|---|---|
| `-1` (Pass) | 1,463 |
| `1` (Fail) | 104 |

- Pass : Fail ≈ 14.1 : 1 (불균형)

### 2-3. 결측·무의미 변수

- 전체 결측 셀: 41,951개 (4.5%)
- 결측률 50% 초과 변수: 28개
- 값이 하나뿐인(분산 0) 변수: 116개
- 두 조건을 빼고 남는 변수: 446개 → ProcessVariable 후보

### 2-4. 주의 사항

- 590개 변수의 실제 의미(장비·센서 이름)는 **익명화**되어 있다. 변수에 임의로 공정 이름을 붙이지 않는다.
- SECOM은 WM-811K와 출처가 다르므로 웨이퍼·로트와 연결하지 않는다.
<!-- secom:end -->
