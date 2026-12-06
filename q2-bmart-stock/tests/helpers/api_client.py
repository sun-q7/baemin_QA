"""API 클라이언트 래퍼.

테스트 코드에 URL/HTTP 세부사항이 흩어지지 않도록 엔드포인트별 클래스로 감싼다.
명세가 바뀌면 이 파일만 고치면 된다.
"""
from __future__ import annotations

from dataclasses import dataclass

import requests

DEFAULT_TIMEOUT = 5


@dataclass
class ApiResponse:
    status_code: int
    body: dict
    elapsed_ms: float

    @classmethod
    def of(cls, res: requests.Response) -> "ApiResponse":
        try:
            body = res.json()
        except ValueError:
            body = {"raw": res.text}
        return cls(res.status_code, body, res.elapsed.total_seconds() * 1000)


class _Base:
    def __init__(self, base_url: str, session: requests.Session | None = None):
        self.base_url = base_url.rstrip("/")
        # requests.Session 은 스레드 간 공유가 안전하지 않으므로 기본은 요청마다 새 연결
        self.http = session or requests

    def _get(self, path: str) -> ApiResponse:
        return ApiResponse.of(self.http.get(self.base_url + path, timeout=DEFAULT_TIMEOUT))

    def _post(self, path: str, json: dict | None = None) -> ApiResponse:
        return ApiResponse.of(self.http.post(self.base_url + path, json=json, timeout=DEFAULT_TIMEOUT))

    def _put(self, path: str, json: dict) -> ApiResponse:
        return ApiResponse.of(self.http.put(self.base_url + path, json=json, timeout=DEFAULT_TIMEOUT))


class StockApi(_Base):
    def get(self, product_id: str) -> ApiResponse:
        return self._get(f"/v1/products/{product_id}/stock")


class CartApi(_Base):
    def add(self, customer_id: str, product_id: str, quantity: int = 1) -> ApiResponse:
        return self._post(f"/v1/carts/{customer_id}/items",
                          {"productId": product_id, "quantity": quantity})


class OrderApi(_Base):
    def create(self, product_id: str, quantity=1, customer_id: str = "customer-1") -> ApiResponse:
        return self._post("/v1/orders",
                          {"customerId": customer_id, "productId": product_id, "quantity": quantity})

    def create_raw(self, payload: dict) -> ApiResponse:
        """명세를 벗어난 요청(필드 누락, 타입 오류)을 보낼 때 사용."""
        return self._post("/v1/orders", payload)

    def cancel(self, order_id: str) -> ApiResponse:
        return self._post(f"/v1/orders/{order_id}/cancel")


class AdminApi(_Base):
    def update_stock(self, product_id: str, quantity: int,
                     expected_version: int | None = None) -> ApiResponse:
        payload: dict = {"quantity": quantity}
        if expected_version is not None:
            payload["expectedVersion"] = expected_version
        return self._put(f"/admin/v1/products/{product_id}/stock", payload)


class TestControlApi(_Base):
    """스텁 서버 전용 제어 API (데이터 준비 / 환경 설정)."""
    __test__ = False  # pytest 가 테스트 클래스로 수집하지 않도록

    def reset(self) -> None:
        self._post("/__test/reset")

    def seed_product(self, product_id: str, quantity: int) -> ApiResponse:
        return self._post("/__test/products", {"productId": product_id, "quantity": quantity})

    def configure(self, *, lock_enabled: bool | None = None,
                  processing_delay_ms: int | None = None) -> ApiResponse:
        payload = {}
        if lock_enabled is not None:
            payload["lockEnabled"] = lock_enabled
        if processing_delay_ms is not None:
            payload["processingDelayMs"] = processing_delay_ms
        return self._post("/__test/config", payload)
