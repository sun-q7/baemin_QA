"""공통 fixture.

- stub_server (session): 테스트 세션 동안 실제 HTTP 스텁 서버를 별도 스레드에서 1회 기동.
  외부 BASE_URL 환경변수가 있으면 서버를 띄우지 않고 그 주소를 대상으로 실행한다
  (→ 같은 테스트를 실제 개발/스테이징 서버에 그대로 돌릴 수 있는 구조).
- clean_state (autouse): 매 테스트 전에 데이터와 설정을 초기화 → 테스트 간 독립성 보장.
- product: 원하는 재고로 상품을 만들어 주는 팩토리. 상품 ID 는 테스트마다 고유.
"""
from __future__ import annotations

import os
import socket
import sys
import threading
import time
import uuid
from pathlib import Path

import pytest
import requests
import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tests.helpers.api_client import AdminApi, CartApi, OrderApi, StockApi, TestControlApi  # noqa: E402


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="session")
def base_url():
    external = os.getenv("BASE_URL")
    if external:
        yield external
        return

    from stub_server.app import app

    port = _free_port()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    url = f"http://127.0.0.1:{port}"
    deadline = time.time() + 10
    while time.time() < deadline:
        try:
            requests.post(f"{url}/__test/reset", timeout=1)
            break
        except requests.ConnectionError:
            time.sleep(0.05)
    else:
        pytest.exit("스텁 서버 기동 실패", returncode=1)

    yield url
    server.should_exit = True
    thread.join(timeout=5)


@pytest.fixture(scope="session")
def control(base_url) -> TestControlApi:
    return TestControlApi(base_url)


@pytest.fixture
def stock_api(base_url) -> StockApi:
    return StockApi(base_url)


@pytest.fixture
def order_api(base_url) -> OrderApi:
    return OrderApi(base_url)


@pytest.fixture
def cart_api(base_url) -> CartApi:
    return CartApi(base_url)


@pytest.fixture
def admin_api(base_url) -> AdminApi:
    return AdminApi(base_url)


@pytest.fixture(autouse=True)
def clean_state(control):
    control.reset()
    yield


@pytest.fixture
def product(control):
    """product(quantity=1) → 고유한 productId 를 가진 상품을 생성해 ID 반환."""

    def _create(quantity: int) -> str:
        product_id = f"p-{uuid.uuid4().hex[:8]}"
        res = control.seed_product(product_id, quantity)
        assert res.status_code == 201, f"테스트 데이터 준비 실패: {res.body}"
        return product_id

    return _create
