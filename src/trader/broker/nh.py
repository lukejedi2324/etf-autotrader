"""NH투자증권 Namuh PLUG 연동 (Mac에서 실행).

공식 사이트(nhplug.com)에서 공개적으로 확인한 사실:
- REST + WebSocket. APP KEY/APP Secret(고객번호당 1개) -> Access Token, 24시간 유효.
- 오류코드 목록 (아래 ERRORS). 토큰 발급에 HTS_ID, MAC 주소가 필요한 것으로 보임
  (IGW40048, IGW40049).
- 호출 건수 제한 있음 (IGW42901~42903).

아직 모르는 것: 도메인, 각 API의 URL·요청/응답 필드. 로그인 후 API가이드에서 확인해
config/nh.yaml 과 아래 TODO 를 채운다. 그 전까지 이 브로커는 동작하지 않는다.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

from trader.broker.base import Broker, Order, Position

# nhplug.com 공개 오류코드 페이지 기준
ERRORS: dict[str, str] = {
    "IGW40011": "{항목} 길이나 data type을 확인하세요.",
    "IGW40012": "요청데이터(json) 형식 오류 입니다.",
    "IGW40013": "데이터 조회에 실패 했습니다.",
    "IGW40018": "토큰정보에 발급된 계좌정보가 존재하지 않습니다. 계좌번호(act_no)를 확인해주세요.",
    "IGW40019": "종목코드(iem_cd)를 확인해주세요.",
    "IGW40020": "시장코드(market_cd)를 확인해주세요.",
    "IGW40022": "cts값을 확인해주세요.",
    "IGW40030": "유효하지 않은 요청입니다.",
    "IGW40031": "유효하지 않은 AppKey입니다.",
    "IGW40032": "유효하지 않은 AppSecret입니다.",
    "IGW40035": "유효하지 않은 scope 입니다.",
    "IGW40036": "유효하지 않은 state 입니다.",
    "IGW40037": "유효하지 않은 grant 입니다.",
    "IGW40038": "지원하지 않는 응답구분(response_type)입니다.",
    "IGW40039": "지원하지 않는 권한부여 타입(grant_type)입니다.",
    "IGW40043": "유효하지 않은 token 입니다.",
    "IGW40044": "기간이 만료된 token 입니다.",
    "IGW40048": "HTS_ID는 필수입니다.",
    "IGW40049": "MAC주소(mac_address)는 필수입니다.",
    "IGW40050": "Content-Type이 유효하지 않습니다.",
    "IGW40051": "credentials_type이 유효하지 않습니다.(Bearer)",
    "IGW40054": "API인증 로그인 처리중 오류가 발생하였습니다.",
    "IGW40301": "API 사용 권한이 없습니다.",
    "IGW40302": "법인고객에게 허용되지 않은 IP접근입니다.",
    "IGW40401": "제공하지 않는 API URI 입니다.",
    "IGW42901": "시스템 총 호출 거래건수를 초과하였습니다.",
    "IGW42902": "APP 호출 거래건수를 초과하였습니다.",
    "IGW42903": "APP+API 호출 거래건수를 초과하였습니다.",
    "IGW50001": "요청전문 처리 중 오류가 발생하였습니다.",
    "IGW50002": "요청전문 유효성 체크 중 오류가 발생하였습니다.",
    "IGW50007": "응답 중 오류가 발생하였습니다.",
    "IGW50011": "Connection 타임아웃 오류입니다.",
    "IGW50012": "Socket 타임아웃이 발생했습니다.",
    "IGW50020": "응답 데이터가 없습니다.",
    "IGW50025": "서버에서 일시적인 오류가 발생했습니다. 잠시 후 다시 시도해주세요.",
}

RETRYABLE = {"IGW42901", "IGW42902", "IGW42903", "IGW50011", "IGW50012", "IGW50025"}
TOKEN_EXPIRED = {"IGW40043", "IGW40044"}


class NHError(Exception):
    def __init__(self, code: str, detail: str = ""):
        self.code = code
        super().__init__(f"{code}: {ERRORS.get(code, '알 수 없는 오류')} {detail}".strip())

    @property
    def retryable(self) -> bool:
        return self.code in RETRYABLE


@dataclass
class Token:
    value: str
    issued_at: float
    lifetime: float = 24 * 3600

    def valid(self, now: float | None = None, margin: float = 600) -> bool:
        """만료 10분 전부터는 새로 발급받는다."""
        now = time.time() if now is None else now
        return now < self.issued_at + self.lifetime - margin


class NHBroker(Broker):
    """TODO: API가이드 확인 후 구현.

    순서: 토큰 -> 잔고·현재가(조회) -> 예약주문 -> 현금 매수·매도.
    """

    def __init__(self, *_, **__):
        raise NotImplementedError(
            "NH 연동은 API가이드(로그인 필요)의 URL·필드 확인 후 구현합니다. config/nh.yaml 참고."
        )

    def cash(self) -> float:  # pragma: no cover
        raise NotImplementedError

    def positions(self) -> dict[str, Position]:  # pragma: no cover
        raise NotImplementedError

    def last_price(self, ticker: str) -> float:  # pragma: no cover
        raise NotImplementedError

    def place(self, order: Order, dry_run: bool = True) -> str:  # pragma: no cover
        raise NotImplementedError
