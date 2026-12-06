"""명시적 대기 헬퍼.

원본의 문제
  - device.wait() 가 시간 초과 시 null 반환 → 다음 줄 .click() 에서 NPE (원인 불명)
  - Thread.sleep(5000) 고정 대기 → 느리면 실패, 빠르면 시간 낭비

개선
  - '조건'이 충족될 때까지만 기다린다 (보임 / 클릭 가능 / 사라짐 / 텍스트가 기대값이 됨)
  - 시간 초과 시 null 대신 ElementWaitTimeout 을 던지고, 메시지에
    '어떤 요소를, 어떤 조건으로, 몇 초 기다렸고, 마지막으로 본 상태가 무엇인지'를 담는다.
  - 시간 초과 직전 알려진 방해 팝업을 정리하고 한 번 더 시도한다.
"""
from __future__ import annotations

import logging
import time
from typing import Callable, TypeVar

from selenium.common.exceptions import (
    NoSuchElementException,
    StaleElementReferenceException,
    TimeoutException,
)
from selenium.webdriver.support.ui import WebDriverWait

from .config import TIMEOUTS
from .locator import Locator

log = logging.getLogger(__name__)
T = TypeVar("T")

_IGNORED = (NoSuchElementException, StaleElementReferenceException)


class ElementWaitTimeout(AssertionError):
    """요소 대기 실패. AssertionError 를 상속해 pytest 리포트에 '실패(F)'로 분류되도록 한다."""


class Waiter:
    def __init__(self, driver, popup_guard=None):
        self.driver = driver
        self.popup_guard = popup_guard

    # ------------------------------------------------------------------ core
    def _until(self, condition: Callable[[object], T], timeout: float, describe: Callable[[], str]) -> T:
        started = time.monotonic()
        try:
            return self._wait(condition, timeout)
        except TimeoutException:
            # 방해 팝업 때문에 가려진 것이라면 정리 후 짧게 한 번 더 시도
            if self.popup_guard and self.popup_guard.dismiss_all():
                try:
                    return self._wait(condition, TIMEOUTS.SHORT)
                except TimeoutException:
                    pass
            elapsed = time.monotonic() - started
            raise ElementWaitTimeout(f"{describe()} (대기 {elapsed:.1f}s / 제한 {timeout}s)") from None

    def _wait(self, condition, timeout):
        return WebDriverWait(self.driver, timeout, poll_frequency=TIMEOUTS.POLL,
                             ignored_exceptions=_IGNORED).until(condition)

    # ------------------------------------------------------------------ conditions
    def visible(self, locator: Locator, timeout: float | None = None):
        def cond(d):
            el = d.find_element(locator.by, locator.value)
            return el if el.is_displayed() else False

        return self._until(cond, timeout or TIMEOUTS.DEFAULT,
                           lambda: f"요소가 화면에 나타나지 않음: {locator}")

    def clickable(self, locator: Locator, timeout: float | None = None):
        def cond(d):
            el = d.find_element(locator.by, locator.value)
            return el if el.is_displayed() and el.is_enabled() else False

        return self._until(cond, timeout or TIMEOUTS.DEFAULT,
                           lambda: f"요소가 클릭 가능한 상태가 되지 않음(미노출 또는 비활성): {locator}")

    def gone(self, locator: Locator, timeout: float | None = None) -> bool:
        """로딩 인디케이터 등이 사라질 때까지 대기. 처음부터 없으면 즉시 통과."""

        def cond(d):
            elements = d.find_elements(locator.by, locator.value)
            return all(not e.is_displayed() for e in elements)

        return self._until(cond, timeout or TIMEOUTS.DEFAULT,
                           lambda: f"요소가 사라지지 않음: {locator}")

    def text_equals(self, locator: Locator, expected: str, timeout: float | None = None):
        """텍스트가 기대값과 '정확히' 같아질 때까지 대기. 실패 시 마지막으로 관찰한 값을 알려준다."""
        last_seen: list[str | None] = [None]

        def cond(d):
            el = d.find_element(locator.by, locator.value)
            last_seen[0] = el.text
            return el if el.text == expected else False

        return self._until(cond, timeout or TIMEOUTS.DEFAULT,
                           lambda: f"{locator} 텍스트가 '{expected}'가 되지 않음 (마지막 값: {last_seen[0]!r})")

    def present_now(self, locator: Locator) -> bool:
        """대기 없이 현재 존재 여부만 확인 (implicit wait 는 0 으로 설정되어 있어야 함)."""
        return any(e.is_displayed() for e in self.driver.find_elements(locator.by, locator.value))
