"""품절 전환 · 주문 취소(재고 복구)"""
from tests.helpers.api_client import StockApi
from tests.helpers.assertions import assert_error, assert_status, assert_stock


class TestSoldOut:
    def test_tc08_마지막_재고_주문시_품절_전환(self, product, order_api, stock_api):
        pid = product(quantity=1)

        assert_status(order_api.create(pid), 201)

        assert_stock(stock_api, pid, 0, status="SOLD_OUT")

    def test_tc09_품절_상품_주문은_409이고_재고는_음수가_되지_않는다(self, product, order_api, stock_api):
        pid = product(quantity=0)

        assert_error(order_api.create(pid), 409, "SOLD_OUT")
        assert_stock(stock_api, pid, 0, status="SOLD_OUT")

    def test_tc10_품절은_다른_고객의_조회에도_즉시_반영된다(self, product, order_api, base_url):
        pid = product(quantity=1)
        # 다른 탭/다른 고객: 별도 세션(커넥션)으로 조회
        other_customer_view = StockApi(base_url)
        assert other_customer_view.get(pid).body["status"] == "ON_SALE"

        assert_status(order_api.create(pid, customer_id="customer-A"), 201)

        assert_stock(other_customer_view, pid, 0, status="SOLD_OUT")


class TestCancel:
    def test_tc11_주문_취소시_재고_복구(self, product, order_api, stock_api):
        pid = product(quantity=5)
        order_id = order_api.create(pid, quantity=2).body["orderId"]
        assert_stock(stock_api, pid, 3)

        res = order_api.cancel(order_id)

        assert_status(res, 200)
        assert res.body["status"] == "CANCELED"
        assert_stock(stock_api, pid, 5)

    def test_tc12_품절_상태에서_취소하면_판매중으로_복귀하고_즉시_구매_가능(self, product, order_api, stock_api):
        pid = product(quantity=1)
        order_id = order_api.create(pid, customer_id="customer-A").body["orderId"]
        assert_error(order_api.create(pid, customer_id="customer-B"), 409, "SOLD_OUT")

        assert_status(order_api.cancel(order_id), 200)

        assert_stock(stock_api, pid, 1, status="ON_SALE")
        assert_status(order_api.create(pid, customer_id="customer-B"), 201)
        assert_stock(stock_api, pid, 0, status="SOLD_OUT")

    def test_tc13_같은_주문을_두번_취소해도_재고는_한번만_복구(self, product, order_api, stock_api):
        pid = product(quantity=3)
        order_id = order_api.create(pid, quantity=1).body["orderId"]

        assert_status(order_api.cancel(order_id), 200)
        assert_error(order_api.cancel(order_id), 409, "ALREADY_CANCELED")

        assert_stock(stock_api, pid, 3)  # 4가 되면 재고 뻥튀기 버그

    def test_tc14_존재하지_않는_주문_취소시_404(self, order_api):
        assert_error(order_api.cancel("no-such-order"), 404, "ORDER_NOT_FOUND")
