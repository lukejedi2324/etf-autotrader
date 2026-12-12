# etf-autotrader

국내 ETF 자동매매 연습 프로젝트입니다. 여러 전략을 백테스트해서 고르고, 고른 전략을 NH투자증권 **Namuh PLUG**(REST/WebSocket Open API)로 실행하는 것이 목표입니다.

## 실행 위치

| 작업 | 어디서 |
|---|---|
| 코드 작성, 데이터 수집, 백테스트 | 클라우드 (Claude Code on the web). 노트북 저장공간을 쓰지 않음 |
| 가상매매, 실매매 | Mac (이 저장소를 clone해서 실행, 키는 Mac의 `.env`에만 둠) |

## 빠른 시작

```bash
uv sync --extra data                                  # 의존성 설치
uv run python scripts/fetch_data.py                   # ETF 일봉 받기 (data/ 에 캐시)
uv run python scripts/run_backtest.py                 # 장기 전략 비교 -> reports/summary.md
uv run python scripts/evaluate_monthly.py             # 한 달 투자 기준 비교 -> reports/monthly.md
uv run pytest                                         # 테스트
```

매일 장 마감 후(15:40 이후) 가상매매:

```bash
uv run python scripts/run_daily.py
```

상태는 `state/`, 매매일지는 `logs/`에 저장됩니다 (둘 다 커밋하지 않음).

네트워크 없이 연습하려면 `--source synthetic`을 붙이면 됩니다 (가짜 가격).

## 구조

```
config/        universe.yaml(대상 ETF), backtest.yaml(기간·비용·비교할 전략)
src/trader/
  data/        가격 수집(FinanceDataReader), parquet 캐시, PriceData
  strategies/  전략: 가격 -> 목표 비중 (buy_hold, ma_cross, dual_momentum,
               trend_filter, momentum_rotation, rsi_revert)
  backtest/    비중 기반 엔진(다음날 시가 체결), 변동성 돌파 시뮬레이터(장중 체결),
               한 달 단위 평가(windows.py), 성과 지표
  broker/      증권사 인터페이스 (paper, nh 구현 예정)
scripts/       fetch_data.py, run_backtest.py
tests/
```

## 전략 추가하기

1. `src/trader/strategies/`에 `Strategy`를 상속한 클래스를 만들고 `generate()`가 목표 비중 표를 돌려주게 합니다.
2. `strategies/__init__.py`의 `REGISTRY`에 등록합니다.
3. `config/backtest.yaml`에 파라미터와 함께 추가하고 `run_backtest.py`를 돌립니다.

## 한 달 실투자 계획

- 투자금 300만 원, 2026-12-21 시작, 약 20거래일 (`config/live.yaml`)
- 전략 선정 기준: 과거 매주를 시작일로 "현금에서 시작해 21거래일 운용 후 청산"을 반복한 분포
  (중앙값, 하위 5%, 최악, 플러스 비율, 비용 2배 민감도). `config/monthly.yaml`
- 후보: 추세필터, 주간 모멘텀 로테이션, RSI(3) 평균회귀, 변동성 돌파 (장중 실행)
- 한 달 실적만으로 전략 우열은 판단할 수 없다. 목표는 자동 운영 검증, 체결 차이 측정, 손실 한도 준수.

## 진행 상황

- [x] 1. 뼈대, CI
- [x] 2. 데이터 수집과 캐시
- [x] 3. 백테스트 엔진, 기준 전략 3종
- [x] 4. 단기 전략 추가 (추세필터, 모멘텀 로테이션, RSI 평균회귀, 변동성 돌파)
- [x] 5. 한 달 단위 평가 도구 (`evaluate_monthly.py`)
- [x] 6. 가상매매 (`broker/paper.py`), 주문 생성·안전장치·매매일지, `scripts/run_daily.py`
- [ ] 7. Namuh PLUG 연동 (`broker/nh.py`, Mac). 뼈대와 오류코드만 있음. API가이드(로그인 필요)의
      도메인·URL·필드를 `config/nh.yaml`에 채운 뒤 구현
- [ ] 8. 소액 실매매

## 알려진 한계

- FinanceDataReader 가격은 **분배금 미반영**입니다. 채권형 등 분배금이 큰 ETF의 수익률이 실제보다 낮게 나옵니다.
- FinanceDataReader(네이버) 일봉은 최근 약 3,000거래일(2014년 9월~)까지만 옵니다. 더 긴 기간이 필요하면 다른 소스를 추가해야 합니다.
- 세금은 반영하지 않습니다. 국내 주식형 ETF 매매차익은 비과세지만, 해외·채권형 ETF는 15.4% 과세라 실제와 차이가 납니다.

## Namuh PLUG 메모 (공식 사이트 nhplug.com 기준)

- REST + WebSocket. Windows, Mac, Linux 모두 지원.
- APP KEY/Secret(고객번호당 1개) -> Access Token(24시간 유효).
- 국내주식 API 수수료 0.01%.
- 3개월 미거래 시 자동 해지. 모의투자 서버로만 로그인해도 해지될 수 있음.
- 오류코드상 토큰 발급에 HTS_ID, MAC 주소가 필요한 것으로 보임 (확인 필요).
