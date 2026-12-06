"""주문 플로우 E2E (원본 testOrderFlow 리팩토링)

원본과 비교한 핵심 차이
  - 이름이 '무엇을 기대하는지'를 말한다
  - 운영 데이터가 아닌 테스트 전용 가게/메뉴/계정/결제수단 사용
  - 고정 sleep 없음, 셀렉터는 Page Object 안에만
  - assertNotNull 1개 → 주문번호/상태/가게/메뉴/수량/금액 + 서버 교차 검증
  - 생성한 주문은 항상 정리
"""
import pytest

from e2e.config import TEST_PAYMENT_METHOD_ID
from e2e.pages import OrderStatus
from e2e.soft_assert import soft_assertions

SERVER_STATUS_WAITING = "WAITING_ACCEPTANCE"


@pytest.mark.e2e
def test_결제를_완료하면_주문이_접수대기_상태로_생성된다(shop_page, test_shop, test_api, created_orders):
    # Given
    menu = test_shop.menus[0]
    quantity = 2
    expected_total = menu.price * quantity + test_shop.delivery_fee
    assert shop_page.shop_name() == test_shop.name, "의도한 테스트 가게에 진입하지 못함"

    # When: 메뉴 선택 → 장바구니 → 결제
    menu_page = shop_page.open_menu(menu)
    assert menu_page.title() == menu.name, "다른 메뉴 상세가 열림"
    cart = menu_page.set_quantity(quantity).add_to_cart().go_to_cart()

    with soft_assertions("장바구니 금액") as soft:
        soft.equal(cart.menu_total(), menu.price * quantity, "메뉴 합계")
        soft.equal(cart.delivery_fee(), test_shop.delivery_fee, "배달팁")
        soft.equal(cart.order_total(), expected_total, "총 금액")

    payment = cart.proceed_to_payment().select_payment_method(TEST_PAYMENT_METHOD_ID)
    assert payment.total_amount() == expected_total, "결제 화면 금액이 장바구니와 다름"
    status_page = payment.pay()

    order_no = status_page.order_number()
    created_orders.append(order_no)  # 아래 검증이 실패해도 주문이 정리되도록 '즉시' 등록

    # Then 1: 화면 — 이번 주문의 상태 영역이 '접수 대기'가 될 때까지 조건 대기 (sleep 없음)
    status_page.wait_for_status(OrderStatus.WAITING)
    summary = status_page.summary()
    with soft_assertions("주문 현황 화면") as soft:
        soft.equal(summary.status, OrderStatus.WAITING, "주문 상태")
        soft.equal(summary.shop_name, test_shop.name, "가게명")
        soft.equal(summary.menu_name, menu.name, "메뉴명")
        soft.equal(summary.quantity, quantity, "수량")
        soft.equal(summary.total_price, expected_total, "총 금액")

    # Then 2: 서버 — 화면만 바뀌고 실제 주문은 생성되지 않은 버그를 잡기 위한 교차 검증
    server_order = test_api.get_order(order_no)
    with soft_assertions("서버 주문 데이터") as soft:
        soft.equal(server_order.status, SERVER_STATUS_WAITING, "서버 주문 상태")
        soft.equal(server_order.shop_id, test_shop.shop_id, "가게 ID")
        soft.equal(server_order.items, ((menu.menu_id, quantity),), "주문 항목")
        soft.equal(server_order.total_price, expected_total, "결제 금액")
