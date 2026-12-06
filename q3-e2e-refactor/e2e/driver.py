"""Appium 드라이버 생성 및 공통 동작."""
from __future__ import annotations

from appium import webdriver
from appium.options.android import UiAutomator2Options

from . import config


def create_driver():
    options = UiAutomator2Options()
    options.device_name = config.DEVICE_NAME
    options.app_package = config.APP_PACKAGE
    options.app_activity = config.APP_ACTIVITY
    options.no_reset = False                      # 세션마다 앱 데이터 초기화 → 이전 테스트 상태(장바구니 등) 차단
    options.auto_grant_permissions = True         # 위치/알림 권한 팝업 제거
    options.disable_window_animation = True       # 애니메이션 중 터치 무시로 인한 flaky 제거
    options.new_command_timeout = 120

    driver = webdriver.Remote(config.APPIUM_SERVER_URL, options=options)
    driver.implicitly_wait(0)  # implicit wait 은 끄고 명시적 대기(Waiter)만 사용 → 대기 시간이 예측 가능
    return driver


def open_deeplink(driver, path: str) -> None:
    """딥링크로 특정 화면에 직접 진입. 예: open_deeplink(driver, "shop/123")"""
    driver.execute_script("mobile: deepLink", {
        "url": f"{config.DEEPLINK_SCHEME}://{path}",
        "package": config.APP_PACKAGE,
    })
