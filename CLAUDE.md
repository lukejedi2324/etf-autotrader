# etf-autotrader: Claude Code 작업 규칙

국내 ETF 자동매매 연습 프로젝트. 사용자와는 한국어로 대화한다.

## 명령
- 설치: `uv sync --extra data`
- 테스트: `uv run pytest`
- 린트: `uv run ruff check . && uv run ruff format --check .`
- 백테스트: `uv run python scripts/run_backtest.py` (네트워크 없으면 `--source synthetic`)
- 한 달 평가: `uv run python scripts/evaluate_monthly.py`

## 현재 목표
- 300만 원, 2026-12-21부터 약 한 달 실투자 (`config/live.yaml`). 전략은 한 달 분포로 고른다.
- 실투자 전략: 추세필터 나스닥100 (20일선). 변동성 돌파는 장중 가상매매로만.
- 남은 일: broker/nh.py(Namuh PLUG). API가이드 상세는 로그인해야 보이므로 사용자가 준 사양으로만
  구현한다. 엔드포인트·필드를 추측해서 만들지 않는다. 실주문은 dry_run 기본.

## 설계 원칙
- 전략(`strategies/`)은 목표 비중만 낸다. 주문·증권사 코드를 전략에 넣지 않는다.
- 실행 코드는 `broker.base.Broker` 인터페이스만 쓴다. 증권사별 코드는 `broker/` 안에만.
- 미래 데이터 참조 금지: t일 신호는 t일 종가까지만 사용, 체결은 t+1일 시가 (엔진이 처리).
  새 전략에는 "미래 가격을 바꿔도 과거 신호가 같다" 테스트를 붙인다.
- 파라미터를 많이 돌려 고른 최고 성과를 결론으로 삼지 않는다. 표본 외 기간으로 확인한다.

## 안전 규칙
- API 키, 계좌번호, HTS ID 등 비밀값을 절대 커밋하지 않는다. `.env`(gitignore)에서만 읽는다.
- 실주문 코드는 `dry_run=True`가 기본값. 실제 주문은 사용자가 명시적으로 켤 때만.
- `data/`, `reports/`는 커밋하지 않는다 (저장소를 가볍게 유지).
