from __future__ import annotations

from ..locator import Locator
from .base_page import BasePage


class CartPage(BasePage):
    """장바구니."""

    ANCHOR = Locator.id("cart_title", "장바구니 제목")
    MENU_TOTAL = Locator.id("cart_menu_total", "메뉴 금액 합계")
    DELIVERY_FEE = Locator.id("cart_delivery_fee", "배달팁")
    ORDER_TOTAL = Locator.id("cart_order_total", "총 결제 예정 금액")
    ORDER_BUTTON = Locator.id("cart_order_button", "주문하기 버튼")  # 원본: textContains("주문하기")

    def menu_total(self) -> int:
        return self.price_of(self.MENU_TOTAL)

    def delivery_fee(self) -> int:
        return self.price_of(self.DELIVERY_FEE)

    def order_total(self) -> int:
        return self.price_of(self.ORDER_TOTAL)

    def proceed_to_payment(self) -> "PaymentPage":
        self.tap_after_scroll(self.ORDER_BUTTON)
        from .payment_page import PaymentPage
        return PaymentPage(self.driver, self.wait)
