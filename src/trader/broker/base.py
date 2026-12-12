"""증권사 인터페이스.

실행 코드(execution)는 이 인터페이스만 사용한다. 증권사를 바꾸려면 구현체만 갈아끼운다.
구현 예정:
- paper.py: 실제 시세 + 가상 체결 (6단계)
- nh.py: NH투자증권 Namuh PLUG REST/WebSocket (7단계, Mac에서 실행)
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class Position:
    ticker: str
    qty: int
    avg_price: float


@dataclass(frozen=True)
class Order:
    ticker: str
    side: Literal["buy", "sell"]
    qty: int
    price: float | None = None  # None 이면 시장가


class Broker(ABC):
    @abstractmethod
    def cash(self) -> float: ...

    @abstractmethod
    def positions(self) -> dict[str, Position]: ...

    @abstractmethod
    def last_price(self, ticker: str) -> float: ...

    @abstractmethod
    def place(self, order: Order, dry_run: bool = True) -> str:
        """주문을 내고 주문번호를 돌려준다. dry_run=True 면 실제로 보내지 않는다."""
        ...
