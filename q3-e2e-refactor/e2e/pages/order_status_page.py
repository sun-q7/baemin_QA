from __future__ import annotations

from dataclasses import dataclass

from ..config import TIMEOUTS
from ..locator import Locator
from .base_page import BasePage


class OrderStatus:
    """화면에 표시되는 주문 상태 문구."""
    WAITING = "접수 대기"
    ACCEPTED = "조리 중"


@dataclass(frozen=True)
class OrderSummary:
    order_no: str
    status: str
    shop_name: str
    menu_name: str
    quantity: int
    total_price: int


class OrderStatusPage(BasePage):
    """실시간 주문 현황.

    원본은 '접수 대기' 문구를 화면 '어디서든' 찾았다 → 이전 주문 목록에 남은 문구로도 통과(False Positive).
    여기서는 '이번 주문의 상태 영역'(resource-id)만 본다.
    """

    ANCHOR = Locator.id("order_status_header", "주문 현황 헤더")
    ANCHOR_TIMEOUT = TIMEOUTS.LONG  # 결제 승인 후 화면 전환은 서버 처리 시간을 포함
    ORDER_NO = Locator.id("order_number", "주문번호")
    STATUS = Locator.id("order_status_label", "주문 상태 라벨")
    SHOP_NAME = Locator.id("order_shop_name", "주문 가게명")
    MENU_NAME = Locator.id("order_menu_name", "주문 메뉴명")
    MENU_QUANTITY = Locator.id("order_menu_quantity", "주문 수량")
    TOTAL = Locator.id("order_total_amount", "주문 총액")

    def order_number(self) -> str:
        order_no = self.text_of(self.ORDER_NO).strip()
        assert order_no, "주문번호가 비어 있음"
        return order_no

    def wait_for_status(self, expected: str, timeout: float | None = None) -> "OrderStatusPage":
        self.wait.text_equals(self.STATUS, expected, timeout=timeout or TIMEOUTS.LONG)
        return self

    def summary(self) -> OrderSummary:
        return OrderSummary(
            order_no=self.order_number(),
            status=self.text_of(self.STATUS),
            shop_name=self.text_of(self.SHOP_NAME),
            menu_name=self.text_of(self.MENU_NAME),
            quantity=int("".join(c for c in self.text_of(self.MENU_QUANTITY) if c.isdigit())),
            total_price=self.price_of(self.TOTAL),
        )
