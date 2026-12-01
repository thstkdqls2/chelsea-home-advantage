# 전반을 비긴 첼시의 홈 이점은 0–0일 때 더 클까?

CAS1100-01 Computer Programming · 2026 Fall

## 프로젝트 개요

2010/11~2025/26 EPL 16시즌에서 첼시가 전반을 무승부로 마친 경기를 대상으로, 전반 0–0과 유득점 무승부의 홈 이점(홈 평균 승점 − 원정 평균 승점)을 비교한다. 가설은 두 홈 이점의 차이(Δ)가 양수라는 것이다. 시즌 단위 복원추출 bootstrap 2,000회로 95% 백분위 신뢰구간을 산출하며, 상대 팀의 경기 전 평균 승점을 기준으로 층화 비교도 수행한다.

## 파일 구성

- `main.py`: 입력 검증, 분석, 시각화, 결과 저장을 수행하는 Python 프로그램
- `epl_matches_2010-2026.csv`: 제출한 제안서의 원본 입력 데이터 (6,080행 × 8열)
- `requirements.txt`: 검증 환경의 라이브러리 버전
- `test_analysis.py`: 데이터와 핵심 계산의 단위·회귀 테스트
- `results/`: 실제 실행으로 생성한 결과표, 그래프, 요약 텍스트

## 설치 및 실행 (Windows PowerShell 또는 명령 프롬프트)

Python 3.11~3.13 설치를 권장한다. 테스트 환경: Python 3.13.5, pandas 2.2.3, NumPy 2.3.5, Matplotlib 3.10.8. GitHub에서는 Code → Download ZIP으로 내려받고 압축을 푼다. 명령 프롬프트에서 이 README가 있는 폴더로 이동한 후 다음 명령을 실행한다. `python`이 인식되지 않으면 Windows의 `py` 명령을 사용할 수 있다.

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe main.py
```

macOS/Linux:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python main.py
```

기본 실행은 `results/`에 CSV, JSON, 텍스트와 PNG 5개를 저장하고 콘솔에 결과를 출력한다. GUI 환경에서 실행 결과 그래프를 창으로 함께 보려면 아래 명령을 사용한다(환경의 Matplotlib GUI 지원 필요).

```powershell
.venv\Scripts\python.exe main.py --show
```

기본 난수 시드는 42, 반복 횟수는 2,000이다. 재현을 위해 기본값으로 실행한다. `--csv`, `--output`, `--repeats`, `--seed` 옵션은 선택 사항이다. 오류가 있는 CSV를 입력하면 메시지와 함께 종료한다.

## 분석 방법

1. 날짜, 결측값, 득점 형식, 대진 중복, 전반 대비 최종 득점을 검증한다.
2. 시즌별 경기 날짜 순서로 전체 리그의 누적 승점과 경기 수를 계산한다. 동일 날짜에 속한 경기는 먼저 조회한 뒤 일괄 갱신하여 현재·미래 경기의 정보가 들어가지 않도록 한다. 매 시즌 누적 기록을 초기화한다.
3. 첼시의 608경기를 홈·원정에 맞게 읽고, 승리 3점·무승부 1점·패배 0점을 부여한다. 전반 무승부인 250경기를 0–0 홈/원정, 유득점 무승부 홈/원정 네 집단으로 분류한다.
4. 각 집단의 총승점을 경기 수로 나누어 평균 승점을 구하고, 홈−원정 평균 승점 차이와 Δ를 계산한다.
5. 16개 시즌을 복원추출한다. 한 시즌이 여러 번 뽑히면 그 시즌의 경기 수와 승점 합계도 여러 번 더한다. 매 반복마다 전체 추출 경기의 평균을 계산하므로 시즌별 평균을 단순 평균하는 방식과 다르다. 2,000개 Δ의 2.5%, 97.5% 분위수를 신뢰구간으로 사용한다. 비교 집단이 비어 있는 반복은 제외하고 제외 횟수를 표시한다.
6. 경기 전 상대 팀 누적 경기 수가 5 이상일 때만, 누적 평균 승점 1.5 이상(Strong) 및 미만(Weak) 집단에 대해 같은 비교를 수행한다. 이는 제안서의 기술적 층화 분석이며, 층별 유의성 검정이나 인과 추정은 아니다.

## 재현되는 결과

| 전반 무승부 | 홈 경기 수 | 원정 경기 수 | 홈 평균 승점 | 원정 평균 승점 | 홈 이점 |
|---|---:|---:|---:|---:|---:|
| 0–0 | 88 | 81 | 1.705 | 1.309 | 0.396 |
| 유득점 | 45 | 36 | 1.800 | 1.694 | 0.106 |

- 관측 Δ = +0.290점/경기
- 시즌 bootstrap 95% 신뢰구간 = [−0.323, +0.885], 유효 반복 2,000회
- 강팀 상대 Δ = +0.331, 약팀 상대 Δ = +0.533
- 상대 전력 분석에서만 초기 5경기 미만 이력인 30경기 제외 (220경기 분석)

관측값은 가설과 같은 방향이지만 신뢰구간이 0을 포함하므로 방향을 통계적으로 확정하기 어렵다. 상대 전력별 비교 역시 관찰된 경향이며 전술, 감독, 관중, 시즌 효과 등을 분리한 인과적 결론은 아니다.

## 출력 파일

| 파일 | 설명 |
|---|---|
| `analysis_report.txt` | 전체 콘솔 결과의 텍스트 사본 |
| `summary.json` | 표본 수, 시드, 반복 수, 신뢰구간, 해석 |
| `chelsea_matches.csv` | 첼시 전체 경기와 파생변수 |
| `halftime_draw_matches.csv` | 실제 연구 대상 250경기 |
| `group_summary.csv` | 네 집단의 경기 수, 승무패, 총승점, 평균 승점 |
| `strength_group_summary.csv` | 상대 전력별 네 집단 결과 |
| `home_advantage.csv` | 전체·강팀·약팀의 홈 이점 및 Δ |
| `bootstrap_samples.csv` | 시즌 bootstrap의 모든 유효 Δ |
| `01_mean_points.png` | 집단별 평균 승점 및 경기 수 |
| `02_home_advantage.png` | 전반 스코어 유형별 홈 이점 |
| `03_bootstrap.png` | Δ 분포 및 95% 신뢰구간 |
| `04_confidence_interval.png` | 관측 Δ와 신뢰구간 |
| `05_opponent_strength.png` | 상대 전력별 홈 이점 |

## 테스트

Windows: `.venv\Scripts\python.exe -m unittest -v`  
macOS/Linux: `.venv/bin/python -m unittest -v`

테스트는 실제 제출 CSV의 표본 수, 승점 계산, 경기 전 정보만 활용하는지, 분류 임곗값, 시즌 초기화, 재현 가능한 bootstrap 및 잘못된 입력 검증을 확인한다.

## 데이터 출처

제안서에 기재한 출처: Football-Data.co.uk England Results (E0 시즌별 CSV), OpenFootball football.json (대조 자료). 제출 당시 정리한 CSV를 변경하지 않고 사용한다. 이 프로젝트의 입력 데이터는 출처의 이용 조건에 따라 사용해야 한다.

- https://www.football-data.co.uk/englandm.php
- https://github.com/openfootball/football.json
