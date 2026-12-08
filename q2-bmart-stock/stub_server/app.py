"""B마트 재고/주문 스텁 서버.

단순히 정해진 응답을 돌려주는 Mock 이 아니라 **재고 상태와 상품 단위 락을 실제로 가진** 서버다.
동시성 테스트가 "서버가 실제로 선착순 1건만 통과시키는가"를 검증하려면 서버가 상태를 가져야 하기 때문.

- 핸들러는 동기 함수(def)로 작성 → FastAPI 가 스레드풀에서 실행하므로 요청이 실제로 병렬 처리된다.
- 테스트 전용 엔드포인트(/__test/*)로 데이터 준비, 락 on/off, 처리 지연을 주입할 수 있다.
- 환경변수 STUB_FAULTS 로 '알려진 장애'를 주입할 수 있다 (문제 4: 핫픽스 TC 가 장애를 잡는지 검증용).
    cancel_no_restore : 주문 취소 시 재고가 복구되지 않는 장애
"""
from __future__ import annotations

import itertools
import os
import threading
import time
from dataclasses import dataclass, field

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, StrictInt

KNOWN_FAULTS = {"cancel_no_restore"}


def _faults_from_env() -> set[str]:
    faults = {f.strip() for f in os.getenv("STUB_FAULTS", "").split(",") if f.strip()}
    unknown = faults - KNOWN_FAULTS
    if unknown:
        raise ValueError(f"알 수 없는 장애 주입 값: {unknown} (가능: {KNOWN_FAULTS})")
    return faults


# ---------------------------------------------------------------- state
@dataclass
class Product:
    product_id: str
    quantity: int
    version: int = 1
    lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    @property
    def status(self) -> str:
        return "SOLD_OUT" if self.quantity == 0 else "ON_SALE"

    def to_dict(self) -> dict:
        return {
            "productId": self.product_id,
            "quantity": self.quantity,
            "status": self.status,
            "version": self.version,
        }


@dataclass
class Order:
    order_id: str
    customer_id: str
    product_id: str
    quantity: int
    status: str = "PAID"

    def to_dict(self) -> dict:
        return {
            "orderId": self.order_id,
            "customerId": self.customer_id,
            "productId": self.product_id,
            "quantity": self.quantity,
            "status": self.status,
        }


class _NoopLock:
    """락을 끈 상태(lockEnabled=false)를 흉내내기 위한 가짜 락."""

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class Store:
    def __init__(self) -> None:
        self.products: dict[str, Product] = {}
        self.orders: dict[str, Order] = {}
        self.order_seq = itertools.count(1)
        self.registry_lock = threading.Lock()  # products/orders dict 자체 보호
        self.lock_enabled = True
        self.processing_delay_ms = 0
        self.faults = _faults_from_env()

    def reset(self) -> None:
        with self.registry_lock:
            self.products.clear()
            self.orders.clear()
            self.order_seq = itertools.count(1)
            self.lock_enabled = True
            self.processing_delay_ms = 0
            self.faults = _faults_from_env()

    def product_lock(self, product: Product):
        return product.lock if self.lock_enabled else _NoopLock()

    def simulate_processing(self) -> None:
        """재고 확인 ~ 차감 사이의 결제 처리 시간을 흉내낸다. 레이스 컨디션 재현에 사용."""
        if self.processing_delay_ms:
            time.sleep(self.processing_delay_ms / 1000)


store = Store()
app = FastAPI(title="B마트 재고 스텁 서버")


# ---------------------------------------------------------------- errors
def error(status: int, code: str, message: str = "") -> JSONResponse:
    return JSONResponse(status_code=status, content={"code": code, "message": message})


@app.exception_handler(RequestValidationError)
def _validation_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    # FastAPI 기본 422 대신 명세대로 400 INVALID_REQUEST 로 통일
    return error(400, "INVALID_REQUEST", str(exc.errors()[0].get("msg", "")))


# ---------------------------------------------------------------- schemas
class OrderRequest(BaseModel):
    customerId: str = Field(min_length=1)
    productId: str = Field(min_length=1)
    quantity: StrictInt = Field(ge=1)


class CartItemRequest(BaseModel):
    productId: str = Field(min_length=1)
    quantity: StrictInt = Field(ge=1)


class AdminStockRequest(BaseModel):
    quantity: StrictInt = Field(ge=0)
    expectedVersion: StrictInt | None = None


class SeedProductRequest(BaseModel):
    productId: str
    quantity: StrictInt = Field(ge=0)


class ConfigRequest(BaseModel):
    lockEnabled: bool | None = None
    processingDelayMs: StrictInt | None = Field(default=None, ge=0)


# ---------------------------------------------------------------- public API
@app.get("/v1/products/{product_id}/stock")
def get_stock(product_id: str):
    product = store.products.get(product_id)
    if product is None:
        return error(404, "PRODUCT_NOT_FOUND")
    return product.to_dict()


@app.post("/v1/carts/{customer_id}/items")
def add_cart_item(customer_id: str, req: CartItemRequest):
    product = store.products.get(req.productId)
    if product is None:
        return error(404, "PRODUCT_NOT_FOUND")
    # 장바구니 담기 시점에는 재고를 차감하지 않는다 (조회만)
    return {"customerId": customer_id, "productId": req.productId,
            "quantity": req.quantity, "stock": product.to_dict()}


@app.post("/v1/orders", status_code=201)
def create_order(req: OrderRequest):
    product = store.products.get(req.productId)
    if product is None:
        return error(404, "PRODUCT_NOT_FOUND")

    with store.product_lock(product):
        available = product.quantity           # 1) 재고 확인
        store.simulate_processing()            # 2) 결제 처리 (지연 주입 지점)
        if available < req.quantity:
            return error(409, "SOLD_OUT", f"available={available}")
        product.quantity = available - req.quantity  # 3) 차감 (read-modify-write)
        product.version += 1
        order = Order(f"o-{next(store.order_seq)}", req.customerId, req.productId, req.quantity)
        store.orders[order.order_id] = order

    return order.to_dict()


@app.post("/v1/orders/{order_id}/cancel")
def cancel_order(order_id: str):
    order = store.orders.get(order_id)
    if order is None:
        return error(404, "ORDER_NOT_FOUND")
    product = store.products[order.product_id]

    with store.product_lock(product):
        if order.status == "CANCELED":
            return error(409, "ALREADY_CANCELED")
        order.status = "CANCELED"
        if "cancel_no_restore" not in store.faults:  # 장애 주입 시 재고 복구 누락
            product.quantity += order.quantity
            product.version += 1

    return {"orderId": order.order_id, "status": order.status}


# ---------------------------------------------------------------- admin API
@app.put("/admin/v1/products/{product_id}/stock")
def admin_update_stock(product_id: str, req: AdminStockRequest):
    product = store.products.get(product_id)
    if product is None:
        return error(404, "PRODUCT_NOT_FOUND")

    with store.product_lock(product):
        if req.expectedVersion is not None and req.expectedVersion != product.version:
            return error(409, "VERSION_CONFLICT",
                         f"expected={req.expectedVersion}, actual={product.version}")
        product.quantity = req.quantity
        product.version += 1
        return product.to_dict()


# ---------------------------------------------------------------- test-only API
@app.post("/__test/reset")
def test_reset():
    store.reset()
    return {"ok": True}


@app.post("/__test/products", status_code=201)
def test_seed_product(req: SeedProductRequest):
    with store.registry_lock:
        product = Product(req.productId, req.quantity)
        store.products[req.productId] = product
    return product.to_dict()


@app.post("/__test/config")
def test_config(req: ConfigRequest):
    if req.lockEnabled is not None:
        store.lock_enabled = req.lockEnabled
    if req.processingDelayMs is not None:
        store.processing_delay_ms = req.processingDelayMs
    return {"lockEnabled": store.lock_enabled, "processingDelayMs": store.processing_delay_ms}
