"""장 마감 후(15:40 이후) 하루 한 번 실행: 신호 계산 -> 다음 날 시가 주문.

    uv run python scripts/run_daily.py                 # config/live.yaml 의 broker 사용
    uv run python scripts/run_daily.py --date 2026-12-10   # 과거 날짜 기준으로 연습

순서:
1. 전날 낸 주문을 체결 처리 (가상 브로커: 오늘 시가로 체결)
2. 오늘 종가로 평가, 손실 한도·종료일 확인
3. 전략의 현재 목표 비중 -> 주문 목록 -> 안전장치 검사 -> 주문(또는 기록만)
"""

from __future__ import annotations

import argparse
import re

import pandas as pd

from trader.backtest import Costs
from trader.broker.paper import PaperBroker
from trader.config import ROOT, load_yaml
from trader.data import FdrSource, ParquetStore
from trader.execution import Journal, RiskGuard, plan_orders
from trader.execution.risk import RiskError
from trader.strategies import build

DATA_START = "2014-01-01"


def find_spec(name: str) -> dict:
    for s in load_yaml("monthly.yaml")["candidates"]:
        if s["name"] == name:
            return s
    raise SystemExit(f"config/monthly.yaml 에 '{name}' 전략이 없습니다")


def spec_tickers(spec: dict) -> list[str]:
    p = spec["params"]
    out = set(map(str, p.get("weights", {}))) | set(map(str, p.get("candidates", [])))
    out |= {str(p[k]) for k in ("ticker", "off_ticker", "safe") if p.get(k)}
    return sorted(out)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--broker", choices=["paper", "nh"], default=None)
    ap.add_argument("--date", default=None, help="이 날짜 종가 기준으로 실행 (기본: 최신)")
    ap.add_argument("--no-refresh", action="store_true", help="캐시된 시세 그대로 사용")
    args = ap.parse_args()

    cfg = load_yaml("live.yaml")
    broker_kind = args.broker or cfg.get("broker", "paper")
    if broker_kind == "nh":
        raise SystemExit(
            "NH 연동은 아직 구현 전입니다 (API 사양 확인 필요). --broker paper 로 실행하세요."
        )
    spec = find_spec(cfg["strategy"])
    if spec["type"] == "vol_breakout":
        raise SystemExit("변동성 돌파는 장중 전략이라 이 스크립트로 돌리지 않습니다.")

    costs = Costs(**cfg["costs"])
    tickers = sorted(set(spec_tickers(spec)) | set(map(str, cfg["risk"]["allowed_tickers"])))
    prices = ParquetStore(FdrSource()).load(tickers, DATA_START, refresh=not args.no_refresh)
    if args.date:
        prices = prices.slice(end=args.date)
    asof = prices.dates[-1]

    slug = re.sub(r"\W+", "_", cfg["strategy"]).strip("_")
    broker = PaperBroker(ROOT / "state" / f"paper_{slug}.json", cfg["capital"], costs)
    journal = Journal(ROOT / "logs" / f"journal_{broker_kind}.csv")
    risk = RiskGuard.from_config(cfg)

    if broker.state.get("last_signal_date") == str(asof.date()):
        print(f"{asof:%Y-%m-%d} 은 이미 실행했습니다. 새 종가가 나온 뒤 다시 실행하세요.")
        return

    # 1) 전날 주문 체결
    if broker.state.get("last_signal_date"):
        for f in broker.settle(prices.open, pd.Timestamp(broker.state["last_signal_date"])):
            journal.write("fill", note=f["order_id"], **f)
            print(f"체결  {f['date']} {f['ticker']} {f['side']} {f['qty']}주 @ {f['price']:,.0f}")

    # 2) 평가와 안전장치
    close = prices.close.ffill().loc[asof]
    broker.mark({t: close[t] for t in tickers if pd.notna(close[t])})
    equity = broker.equity()
    pnl = equity / cfg["capital"] - 1
    end = pd.Timestamp(cfg["end_date"])

    if broker.state.get("stopped") or risk.loss_limit_hit(equity):
        if not broker.state.get("stopped"):
            journal.write("stop", date=str(asof.date()), note=f"손실 한도 도달 {pnl:+.2%}")
        broker.state["stopped"] = True
        target, reason = {}, "손실 한도 도달 -> 전량 매도 후 중지"
    elif asof >= end and cfg["exit"]["liquidate_on_end"]:
        target, reason = {}, "종료일 -> 전량 정리"
    else:
        sig = build(spec["type"], spec["params"]).generate(prices).dropna(how="all")
        row = sig.iloc[-1].fillna(0.0)
        target = {t: float(w) for t, w in row.items() if w > 0}
        reason = f"전략 신호 (마지막 변경일 {sig.index[-1]:%Y-%m-%d})"

    # 3) 주문
    prices_now = {t: float(close[t]) for t in tickers if pd.notna(close[t])}
    orders = plan_orders(target, broker.positions(), broker.cash(), prices_now, costs)
    for o in orders:
        try:
            risk.check(o, prices_now[o.ticker])
        except RiskError as e:
            journal.write(
                "rejected",
                date=str(asof.date()),
                ticker=o.ticker,
                side=o.side,
                qty=o.qty,
                note=str(e),
            )
            print(f"거부  {o}: {e}")
            continue
        oid = broker.place(o, dry_run=cfg.get("dry_run", True))
        journal.write(
            "order",
            date=str(asof.date()),
            ticker=o.ticker,
            side=o.side,
            qty=o.qty,
            price=prices_now[o.ticker],
            note=oid,
        )

    broker.state["last_signal_date"] = str(asof.date())
    broker.save()

    print(f"\n[{broker_kind}] {asof:%Y-%m-%d} 종가 기준  평가금액 {equity:,.0f}원 ({pnl:+.2%})")
    print(
        f"현금 {broker.cash():,.0f}원  보유: "
        + (", ".join(f"{t} {p.qty}주" for t, p in broker.positions().items()) or "없음")
    )
    print(f"목표: {target or '현금'}  ({reason})")
    print(
        "다음 거래일 시가 주문: "
        + (", ".join(f"{o.ticker} {o.side} {o.qty}주" for o in orders) or "없음")
    )


if __name__ == "__main__":
    main()
