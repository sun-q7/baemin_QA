from __future__ import annotations

from ..locator import Locator
from .base_page import BasePage


class MenuDetailPage(BasePage):
    """메뉴 상세 (수량 선택, 장바구니 담기)."""

    ANCHOR = Locator.id("menu_detail_title", "메뉴 상세 제목")
    TITLE = ANCHOR
    QUANTITY = Locator.id("quantity_value", "선택 수량")
    PLUS = Locator.id("quantity_plus", "수량 + 버튼")
    ADD_TO_CART = Locator.id("add_to_cart_button", "장바구니 담기 버튼")

    def title(self) -> str:
        return self.text_of(self.TITLE)

    def set_quantity(self, quantity: int) -> "MenuDetailPage":
        assert quantity >= 1
        for expected in range(2, quantity + 1):
            self.tap(self.PLUS)
            # 연타 시 일부 터치가 무시되는 것을 막기 위해 매 탭마다 반영을 확인
            self.wait.text_equals(self.QUANTITY, str(expected))
        return self

    def add_to_cart(self) -> "ShopPage":
        self.tap(self.ADD_TO_CART)
        from .shop_page import ShopPage
        return ShopPage(self.driver, self.wait)
