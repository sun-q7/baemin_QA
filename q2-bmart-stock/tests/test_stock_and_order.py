"""재고 조회 · 장바구니 · 주문 생성 (정상/예외 케이스)"""
import pytest

from tests.helpers.assertions import assert_error, assert_status, assert_stock


class TestStockQuery:
    def test_tc01_재고_조회_정상(self, product, stock_api):
        pid = product(quantity=5)

        res = stock_api.get(pid)

        assert_status(res, 200)
        assert res.body["productId"] == pid
        assert res.body["quantity"] == 5
        assert res.body["status"] == "ON_SALE"

    def test_tc02_존재하지_않는_상품_조회시_404(self, stock_api):
        assert_error(stock_api.get("no-such-product"), 404, "PRODUCT_NOT_FOUND")


class TestCart:
    def test_tc03_장바구니_담기는_재고를_차감하지_않는다(self, product, cart_api, stock_api):
        pid = product(quantity=3)

        res = cart_api.add("customer-1", pid, quantity=2)

        assert_status(res, 200)
        assert res.body["stock"]["quantity"] == 3, "장바구니 응답에 현재 재고가 노출되어야 함"
        assert_stock(stock_api, pid, 3)


class TestCreateOrder:
    def test_tc04_주문시_주문수량만큼_재고_차감(self, product, order_api, stock_api):
        pid = product(quantity=5)

        res = order_api.create(pid, quantity=2)

        assert_status(res, 201)
        assert res.body["status"] == "PAID"
        assert res.body["orderId"]
        assert res.body["quantity"] == 2
        assert_stock(stock_api, pid, 3)

    def test_tc05_재고보다_많은_수량은_전체_거절되고_재고는_유지(self, product, order_api, stock_api):
        pid = product(quantity=2)

        res = order_api.create(pid, quantity=3)

        assert_error(res, 409, "SOLD_OUT")
        assert_stock(stock_api, pid, 2)  # 부분 차감되지 않았는지

    @pytest.mark.parametrize("payload_override", [
        pytest.param({"quantity": 0}, id="quantity_zero"),
        pytest.param({"quantity": -1}, id="quantity_negative"),
        pytest.param({"quantity": "1"}, id="quantity_string"),
        pytest.param({"quantity": 1.5}, id="quantity_float"),
        pytest.param({"quantity": None}, id="quantity_missing"),
        pytest.param({"productId": None}, id="product_id_missing"),
    ])
    def test_tc06_잘못된_요청은_400이고_재고는_유지(self, product, order_api, stock_api, payload_override):
        """None 값은 해당 필드를 요청에서 제거(누락)하는 의미."""
        pid = product(quantity=5)
        payload = {"customerId": "customer-1", "productId": pid, "quantity": 1, **payload_override}
        payload = {k: v for k, v in payload.items() if v is not None}

        res = order_api.create_raw(payload)

        assert_error(res, 400, "INVALID_REQUEST")
        assert_stock(stock_api, pid, 5)

    def test_tc07_존재하지_않는_상품_주문시_404(self, order_api):
        assert_error(order_api.create("no-such-product"), 404, "PRODUCT_NOT_FOUND")
