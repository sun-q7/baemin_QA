"""테스트 데이터 준비/정리/교차검증용 백엔드 API 클라이언트.

원본은 운영 데이터('치킨' 가게, '후라이드' 메뉴)에 의존해서
가게 영업 종료 · 메뉴 품절 · 야간 실행 시 테스트와 무관한 이유로 실패했다.

→ 테스트 전용 가게/메뉴/계정을 API 로 만들어 쓰고, 끝나면 정리한다.
→ 화면에 보이는 결과를 서버 데이터와 교차 검증한다.

※ 아래 엔드포인트는 '테스트 환경에 이런 API 가 있다'고 가정한 것. 실제 도입 시 서버팀과 합의 필요.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import requests

from .config import TEST_API_BASE_URL

TIMEOUT = 10


@dataclass(frozen=True)
class Menu:
    menu_id: str
    name: str
    price: int


@dataclass(frozen=True)
class TestShop:
    __test__ = False
    shop_id: str
    name: str
    delivery_fee: int
    menus: tuple[Menu, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class TestUser:
    __test__ = False
    user_id: str
    login_token: str


@dataclass(frozen=True)
class ServerOrder:
    order_no: str
    status: str
    shop_id: str
    items: tuple[tuple[str, int], ...]  # (menu_id, quantity)
    total_price: int


class TestDataApi:
    __test__ = False

    def __init__(self, base_url: str = TEST_API_BASE_URL):
        self.base_url = base_url.rstrip("/")
        self.http = requests.Session()

    def _call(self, method: str, path: str, **kwargs) -> dict:
        res = self.http.request(method, self.base_url + path, timeout=TIMEOUT, **kwargs)
        res.raise_for_status()
        return res.json() if res.content else {}

    # ---------------------------------------------------------------- 준비
    def create_user(self) -> TestUser:
        body = self._call("POST", "/test/users", json={"withDefaultAddress": True})
        return TestUser(body["userId"], body["loginToken"])

    def clear_cart(self, user: TestUser) -> None:
        self._call("DELETE", f"/test/users/{user.user_id}/cart")

    def create_open_shop(self) -> TestShop:
        """항상 영업 중, 품절 없음, 배달팁 고정인 테스트 전용 가게."""
        body = self._call("POST", "/test/shops", json={
            "alwaysOpen": True,
            "deliveryFee": 3000,
            "menus": [{"name": "[E2E] 후라이드치킨", "price": 18000}],
        })
        menus = tuple(Menu(m["menuId"], m["name"], m["price"]) for m in body["menus"])
        return TestShop(body["shopId"], body["name"], body["deliveryFee"], menus)

    # ---------------------------------------------------------------- 검증
    def get_order(self, order_no: str) -> ServerOrder:
        body = self._call("GET", f"/test/orders/{order_no}")
        return ServerOrder(
            order_no=body["orderNo"],
            status=body["status"],
            shop_id=body["shopId"],
            items=tuple((i["menuId"], i["quantity"]) for i in body["items"]),
            total_price=body["totalPrice"],
        )

    # ---------------------------------------------------------------- 정리
    def cancel_order(self, order_no: str) -> None:
        self._call("POST", f"/test/orders/{order_no}/cancel")

    def delete_shop(self, shop: TestShop) -> None:
        self._call("DELETE", f"/test/shops/{shop.shop_id}")
