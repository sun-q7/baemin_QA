from __future__ import annotations

from ..config import TIMEOUTS
from ..locator import Locator
from .base_page import BasePage


class PaymentPage(BasePage):
    """주문/결제."""

    ANCHOR = Locator.id("payment_title", "결제 화면 제목")
    TOTAL = Locator.id("payment_total_amount", "최종 결제 금액")
    PAY_BUTTON = Locator.id("pay_button", "결제하기 버튼")   # 원본: textContains("결제") → '결제수단' 등과 혼동
    PAYMENT_IN_PROGRESS = Locator.id("payment_progress", "결제 진행 중 표시")

    @staticmethod
    def _payment_method(method_id: str) -> Locator:
        return Locator.accessibility(f"payment_method_{method_id}", f"결제수단 '{method_id}'")

    def select_payment_method(self, method_id: str) -> "PaymentPage":
        method = self._payment_method(method_id)
        self.tap_after_scroll(method)
        selected = self.wait.visible(method)
        assert selected.get_attribute("selected") == "true", f"결제수단 {method_id} 선택이 반영되지 않음"
        return self

    def total_amount(self) -> int:
        return self.price_of(self.TOTAL)

    def pay(self) -> "OrderStatusPage":
        self.tap_after_scroll(self.PAY_BUTTON)
        # 결제 버튼은 '딱 한 번만' 누른다. 실패해도 재시도 클릭하지 않음(이중 결제 위험).
        # 결제 진행 표시가 사라지고 주문 현황 화면이 뜰 때까지 '조건 기반'으로 기다린다.
        # (원본: Thread.sleep(5000))
        self.wait.gone(self.PAYMENT_IN_PROGRESS, timeout=TIMEOUTS.LONG)
        from .order_status_page import OrderStatusPage
        return OrderStatusPage(self.driver, self.wait)
