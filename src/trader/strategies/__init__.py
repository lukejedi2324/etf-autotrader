from trader.strategies.base import Strategy
from trader.strategies.buy_hold import BuyAndHold
from trader.strategies.dual_momentum import DualMomentum
from trader.strategies.ma_cross import MACross
from trader.strategies.momentum_rotation import MomentumRotation
from trader.strategies.rsi_revert import RSIRevert
from trader.strategies.trend_filter import TrendFilter

# config/backtest.yaml 의 type 이름 -> 전략 클래스
REGISTRY: dict[str, type[Strategy]] = {
    "buy_hold": BuyAndHold,
    "ma_cross": MACross,
    "dual_momentum": DualMomentum,
    "trend_filter": TrendFilter,
    "momentum_rotation": MomentumRotation,
    "rsi_revert": RSIRevert,
}


def build(type_: str, params: dict) -> Strategy:
    try:
        cls = REGISTRY[type_]
    except KeyError as e:
        raise ValueError(f"알 수 없는 전략: {type_} (가능: {sorted(REGISTRY)})") from e
    return cls(**params)


__all__ = [
    "REGISTRY",
    "BuyAndHold",
    "DualMomentum",
    "MACross",
    "MomentumRotation",
    "RSIRevert",
    "Strategy",
    "TrendFilter",
    "build",
]
