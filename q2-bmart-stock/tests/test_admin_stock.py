"""운영자 재고 수동 수정"""
from tests.helpers.assertions import assert_error, assert_status, assert_stock


class TestAdminStock:
    def test_tc15_운영자_수정값이_즉시_반영된다(self, product, admin_api, stock_api):
        pid = product(quantity=5)

        assert_status(admin_api.update_stock(pid, 12), 200)

        assert_stock(stock_api, pid, 12)

    def test_tc16_재고를_0으로_수정하면_품절되고_주문이_막힌다(self, product, admin_api, order_api, stock_api):
        pid = product(quantity=5)

        admin_api.update_stock(pid, 0)

        assert_stock(stock_api, pid, 0, status="SOLD_OUT")
        assert_error(order_api.create(pid), 409, "SOLD_OUT")

    def test_tc17_품절_상품에_입고하면_다시_주문_가능(self, product, admin_api, order_api, stock_api):
        pid = product(quantity=0)

        admin_api.update_stock(pid, 2)

        assert_stock(stock_api, pid, 2, status="ON_SALE")
        assert_status(order_api.create(pid), 201)

    def test_tc18_운영자가_본_이후_주문이_들어오면_수정은_충돌로_거절된다(
            self, product, admin_api, order_api, stock_api):
        """운영자가 재고 5(version=v)를 보고 10으로 수정하려는 사이에 주문 1건이 들어온 상황.
        그대로 덮어쓰면 방금 팔린 1개가 사라져 초과 판매 위험 → 409 로 막고 최신 값을 다시 보게 한다."""
        pid = product(quantity=5)
        seen_version = stock_api.get(pid).body["version"]

        assert_status(order_api.create(pid), 201)  # 운영자가 입력하는 사이 주문 발생
        res = admin_api.update_stock(pid, 10, expected_version=seen_version)

        assert_error(res, 409, "VERSION_CONFLICT")
        assert_stock(stock_api, pid, 4)  # 주문 반영 값이 유지되어야 함

        # 최신 version 으로 재시도하면 성공
        latest = stock_api.get(pid).body["version"]
        assert_status(admin_api.update_stock(pid, 10, expected_version=latest), 200)
        assert_stock(stock_api, pid, 10)

    def test_tc19_음수_재고는_입력할_수_없다(self, product, admin_api, stock_api):
        pid = product(quantity=5)

        assert_error(admin_api.update_stock(pid, -1), 400, "INVALID_REQUEST")
        assert_stock(stock_api, pid, 5)
