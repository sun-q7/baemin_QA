"""도메인 검증 헬퍼.

실패 메시지에 '무엇을 기대했고 실제로 무엇이 왔는지'를 항상 담아 CI 로그만 보고도 원인을 알 수 있게 한다.
"""
from __future__ import annotations

from collections import Counter

from .api_client import ApiResponse, StockApi


def assert_status(res: ApiResponse, expected: int) -> None:
    assert res.status_code == expected, (
        f"HTTP {expected} 기대, 실제 {res.status_code} / body={res.body}"
    )


def assert_error(res: ApiResponse, status: int, code: str) -> None:
    assert_status(res, status)
    assert res.body.get("code") == code, f"에러 코드 {code} 기대, 실제 {res.body}"


def assert_stock(stock_api: StockApi, product_id: str, quantity: int, status: str | None = None) -> dict:
    """서버에서 재고를 다시 조회해 수량/상태를 검증한다. (응답 값만 믿지 않고 최종 상태를 확인)"""
    res = stock_api.get(product_id)
    assert_status(res, 200)
    expected_status = status or ("SOLD_OUT" if quantity == 0 else "ON_SALE")
    assert res.body["quantity"] == quantity, (
        f"[{product_id}] 재고 {quantity} 기대, 실제 {res.body['quantity']}"
    )
    assert res.body["status"] == expected_status, (
        f"[{product_id}] 상태 {expected_status} 기대, 실제 {res.body['status']}"
    )
    return res.body


def assert_single_winner(results: list[ApiResponse]) -> ApiResponse:
    """동시 주문 결과가 '정확히 1건 성공(201), 나머지 전부 품절(409 SOLD_OUT)'인지 검증."""
    codes = Counter(r.status_code for r in results)
    detail = [(r.status_code, r.body.get("code") or r.body.get("orderId")) for r in results]
    assert codes[201] == 1, f"성공은 정확히 1건이어야 함. 결과={detail}"
    losers = [r for r in results if r.status_code != 201]
    assert all(r.status_code == 409 and r.body.get("code") == "SOLD_OUT" for r in losers), (
        f"실패 건은 모두 409 SOLD_OUT 이어야 함. 결과={detail}"
    )
    return next(r for r in results if r.status_code == 201)
