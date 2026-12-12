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
uv run python scripts/run_backtest.py                 # 전략 비교 -> reports/summary.md
uv run pytest                                         # 테스트
```

네트워크 없이 연습하려면 `--source synthetic`을 붙이면 됩니다 (가짜 가격).

## 구조

```
config/        universe.yaml(대상 ETF), backtest.yaml(기간·비용·비교할 전략)
src/trader/
  data/        가격 수집(FinanceDataReader), parquet 캐시, PriceData
  strategies/  전략: 가격 -> 목표 비중 (buy_hold, ma_cross, dual_momentum)
  backtest/    비중 기반 엔진(다음날 시가 체결, 수수료·슬리피지), 성과 지표
  broker/      증권사 인터페이스 (paper, nh 구현 예정)
scripts/       fetch_data.py, run_backtest.py
tests/
```

## 전략 추가하기

1. `src/trader/strategies/`에 `Strategy`를 상속한 클래스를 만들고 `generate()`가 목표 비중 표를 돌려주게 합니다.
2. `strategies/__init__.py`의 `REGISTRY`에 등록합니다.
3. `config/backtest.yaml`에 파라미터와 함께 추가하고 `run_backtest.py`를 돌립니다.

## 진행 상황

- [x] 1. 뼈대, CI
- [x] 2. 데이터 수집과 캐시
- [x] 3. 백테스트 엔진, 기준 전략 3종
- [ ] 4. 전략 추가 (변동성 돌파, RSI 평균회귀, 자산배분 등)
- [ ] 5. 워크포워드·표본 외 검증으로 전략 선정
- [ ] 6. 가상매매 (`broker/paper.py`)
- [ ] 7. Namuh PLUG 연동 (`broker/nh.py`, Mac)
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
