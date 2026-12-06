"""E2E fixture.

사전 조건(원본에 없음)
  - 매 테스트 새 드라이버 세션 + 앱 데이터 초기화 (driver.py: no_reset=False)
  - 테스트 전용 계정으로 로그인, 장바구니 비우기
  - 항상 영업 중인 테스트 전용 가게를 API 로 준비 → 딥링크로 직접 진입
후처리(원본에 없음)
  - 테스트 중 생성된 주문은 성공/실패와 무관하게 항상 취소
  - 실패 시 스크린샷 / page source / logcat 자동 저장
"""
from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from e2e import config as e2e_config  # noqa: E402
from e2e.artifacts import save_failure_artifacts  # noqa: E402
from e2e.driver import create_driver, open_deeplink  # noqa: E402
from e2e.pages import ShopPage  # noqa: E402
from e2e.popups import PopupGuard  # noqa: E402
from e2e.test_data_api import TestDataApi  # noqa: E402
from e2e.waits import Waiter  # noqa: E402

log = logging.getLogger(__name__)


# ---------------------------------------------------------------- 실행 여부 제어
def pytest_collection_modifyitems(config, items):  # noqa: ARG001
    """기기/Appium 서버가 없는 환경(CI 기본)에서는 e2e 를 건너뛰고 unit 만 실행."""
    if os.getenv("RUN_E2E") == "1":
        return
    skip = pytest.mark.skip(reason="RUN_E2E=1 일 때만 실행 (Appium 서버 + 기기 필요)")
    for item in items:
        if "e2e" in item.keywords:
            item.add_marker(skip)



@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):  # noqa: ARG001
    outcome = yield
    report = outcome.get_result()
    setattr(item, f"rep_{report.when}", report)


# ---------------------------------------------------------------- 데이터
@pytest.fixture(scope="session")
def test_api() -> TestDataApi:
    return TestDataApi()


@pytest.fixture(scope="session")
def test_shop(test_api):
    shop = test_api.create_open_shop()
    yield shop
    test_api.delete_shop(shop)


@pytest.fixture
def test_user(test_api):
    user = test_api.create_user()
    test_api.clear_cart(user)
    return user


@pytest.fixture
def created_orders(test_api):
    """테스트가 만든 주문번호를 등록하면, 테스트 결과와 무관하게 끝날 때 취소한다."""
    orders: list[str] = []
    yield orders
    for order_no in orders:
        try:
            test_api.cancel_order(order_no)
        except Exception as exc:  # noqa: BLE001
            log.error("주문 정리 실패 %s: %s", order_no, exc)


# ---------------------------------------------------------------- 드라이버
@pytest.fixture
def driver(request):
    drv = create_driver()
    yield drv
    failed = any(getattr(request.node, f"rep_{w}", None) and getattr(request.node, f"rep_{w}").failed
                 for w in ("setup", "call"))
    if failed:
        path = save_failure_artifacts(drv, e2e_config.ARTIFACT_DIR, request.node.name)
        log.error("실패 증거 저장: %s", path)
    drv.quit()


@pytest.fixture
def popup_guard(driver) -> PopupGuard:
    return PopupGuard(driver)


@pytest.fixture
def waiter(driver, popup_guard) -> Waiter:
    return Waiter(driver, popup_guard)


@pytest.fixture
def logged_in(driver, test_user):
    open_deeplink(driver, f"test-login?token={test_user.login_token}")
    return test_user


@pytest.fixture
def shop_page(driver, waiter, popup_guard, logged_in, test_shop) -> ShopPage:  # noqa: ARG001
    """홈 노출 순서(운영 상황에 따라 바뀜)에 의존하지 않도록 딥링크로 테스트 가게에 직접 진입."""
    open_deeplink(driver, f"shop/{test_shop.shop_id}")
    popup_guard.dismiss_all()
    return ShopPage(driver, waiter)
