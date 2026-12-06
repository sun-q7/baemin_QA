"""동시성 테스트

서버에 '결제 처리 지연'(processingDelayMs)을 주입해 재고 확인 ~ 차감 사이 구간을 일부러 넓힌다.
이렇게 해야 락이 없을 때의 레이스가 '가끔'이 아니라 '항상' 드러나고,
락이 있을 때 통과하는 것이 우연이 아님을 보장할 수 있다.
"""
import pytest

from tests.helpers.assertions import assert_error, assert_single_winner, assert_status, assert_stock
from tests.helpers.concurrency import run_simultaneously, run_staggered

PROCESSING_DELAY_MS = 50  # 결제 처리 시간 가정
REPEAT = 10               # 동시성 테스트는 1회 통과로 안심할 수 없으므로 반복


@pytest.fixture
def slow_payment(control):
    control.configure(processing_delay_ms=PROCESSING_DELAY_MS)


@pytest.mark.concurrency
@pytest.mark.usefixtures("slow_payment")
class TestConcurrency:

    @pytest.mark.parametrize("round_no", range(REPEAT))
    def test_tc20_재고1개에_2건_동시_결제시_1건만_성공(self, product, order_api, stock_api, round_no):
        pid = product(quantity=1)

        results = run_simultaneously([
            lambda: order_api.create(pid, customer_id="customer-A"),
            lambda: order_api.create(pid, customer_id="customer-B"),
        ])

        assert_single_winner(results)
        assert_stock(stock_api, pid, 0, status="SOLD_OUT")

    def test_tc21_수십ms_간격으로_도달하면_먼저_도착한_요청이_성공(self, product, order_api, stock_api):
        """A 가 결제 처리 중(50ms)일 때 B 가 30ms 뒤 도착 → B 는 A 의 처리를 기다린 뒤 품절 응답."""
        pid = product(quantity=1)

        res_a, res_b = run_staggered([
            lambda: order_api.create(pid, customer_id="customer-A"),
            lambda: order_api.create(pid, customer_id="customer-B"),
        ], interval_ms=30)

        assert_status(res_a, 201)
        assert res_a.body["customerId"] == "customer-A", "선착순: 먼저 도착한 A 가 성공해야 함"
        assert_error(res_b, 409, "SOLD_OUT")
        assert_stock(stock_api, pid, 0, status="SOLD_OUT")

    def test_tc22_재고N개에_M건_동시주문시_정확히_N건만_성공(self, product, order_api, stock_api, control):
        control.configure(processing_delay_ms=5)  # 20건 직렬화 시간 단축
        stock, requests_count = 5, 20
        pid = product(quantity=stock)

        results = run_simultaneously([
            (lambda i=i: order_api.create(pid, customer_id=f"customer-{i}"))
            for i in range(requests_count)
        ])

        success = [r for r in results if r.status_code == 201]
        sold_out = [r for r in results if r.status_code == 409 and r.body.get("code") == "SOLD_OUT"]
        assert len(success) == stock, f"성공 {stock}건 기대, 실제 {len(success)}건"
        assert len(sold_out) == requests_count - stock
        assert len({r.body["orderId"] for r in success}) == stock, "주문 ID 중복 발급"
        assert_stock(stock_api, pid, 0, status="SOLD_OUT")

    def test_tc23_주문과_취소가_동시에_섞여도_재고_정합성_유지(self, product, order_api, stock_api, control):
        control.configure(processing_delay_ms=5)
        pid = product(quantity=10)
        to_cancel = [order_api.create(pid, customer_id=f"pre-{i}").body["orderId"] for i in range(4)]
        assert_stock(stock_api, pid, 6)

        tasks = [(lambda oid=oid: order_api.cancel(oid)) for oid in to_cancel]
        tasks += [(lambda i=i: order_api.create(pid, customer_id=f"new-{i}")) for i in range(8)]
        results = run_simultaneously(tasks)

        cancels, orders = results[:4], results[4:]
        assert all(r.status_code == 200 for r in cancels), [r.body for r in cancels]
        ordered = sum(1 for r in orders if r.status_code == 201)
        # 재고 보존 법칙: 최종 재고 = 6 + 취소 4 - 신규 성공 주문
        assert_stock(stock_api, pid, 6 + 4 - ordered)
        assert ordered <= 10


@pytest.mark.concurrency
def test_tc24_락이_없는_서버라면_동시성_테스트가_초과판매를_잡아낸다(product, order_api, stock_api, control):
    """테스트의 검증력 확인 (테스트를 테스트하기).

    서버의 락을 끄면 두 요청이 모두 '재고 1'을 읽고 둘 다 성공 → 초과 판매.
    이때 TC-20 과 같은 검증 로직(assert_single_winner)이 실패해야 이 테스트 스위트가 실제 결함을 잡을 수 있다는 증거가 된다.
    """
    control.configure(lock_enabled=False, processing_delay_ms=PROCESSING_DELAY_MS)
    pid = product(quantity=1)

    results = run_simultaneously([
        lambda: order_api.create(pid, customer_id="customer-A"),
        lambda: order_api.create(pid, customer_id="customer-B"),
    ])

    assert sum(r.status_code == 201 for r in results) == 2, "락이 없으면 2건 모두 성공(초과 판매)해야 재현된 것"
    with pytest.raises(AssertionError, match="성공은 정확히 1건"):
        assert_single_winner(results)
