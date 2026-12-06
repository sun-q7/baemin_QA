from __future__ import annotations

from ..locator import Locator
from ..test_data_api import Menu
from .base_page import BasePage


class ShopPage(BasePage):
    """가게 상세 (메뉴 목록)."""

    ANCHOR = Locator.id("shop_header", "가게 상세 헤더")
    SHOP_NAME = Locator.id("shop_name", "가게 이름")
    CART_BAR = Locator.id("cart_floating_bar", "하단 장바구니 바")
    CART_BAR_COUNT = Locator.id("cart_floating_count", "장바구니 담긴 수량")

    @staticmethod
    def _menu(menu: Menu) -> Locator:
        # 같은 resource-id 를 가진 메뉴 셀이 여러 개이므로, 메뉴 ID 를 담은 content-desc 로 특정한다.
        # (개발팀에 테스트용 contentDescription="menu_{id}" 부여를 요청 — README 참고)
        return Locator.accessibility(f"menu_{menu.menu_id}", f"메뉴 '{menu.name}'")

    def shop_name(self) -> str:
        return self.text_of(self.SHOP_NAME)

    def open_menu(self, menu: Menu) -> "MenuDetailPage":
        self.tap_after_scroll(self._menu(menu))
        from .menu_detail_page import MenuDetailPage
        return MenuDetailPage(self.driver, self.wait)

    def cart_item_count(self) -> int:
        return int(self.text_of(self.CART_BAR_COUNT))

    def go_to_cart(self) -> "CartPage":
        self.tap(self.CART_BAR)
        from .cart_page import CartPage
        return CartPage(self.driver, self.wait)
