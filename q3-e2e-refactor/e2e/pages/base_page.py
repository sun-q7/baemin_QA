"""Page Object 공통 기반.

- 각 화면은 '이 화면임을 증명하는 고유 요소(ANCHOR)'를 가진다.
  생성 시 ANCHOR 가 보일 때까지 기다리므로, 화면 이동 메서드가 다음 Page 를 반환하는 순간
  '정말 그 화면에 도착했는가'가 자동으로 검증된다. (원본: 클릭 후 도착 확인 없음)
- 셀렉터는 각 Page 클래스 상단에만 둔다. 화면이 바뀌면 그 Page 만 고친다.
"""
from __future__ import annotations

from typing import ClassVar

from ..config import TIMEOUTS
from ..locator import Locator
from ..waits import Waiter

LOADING = Locator.id("loading_indicator", "공통 로딩 인디케이터")


class BasePage:
    ANCHOR: ClassVar[Locator]
    ANCHOR_TIMEOUT: ClassVar[float] = TIMEOUTS.DEFAULT

    def __init__(self, driver, waiter: Waiter):
        self.driver = driver
        self.wait = waiter
        self.wait.visible(self.ANCHOR, timeout=self.ANCHOR_TIMEOUT)
        self.wait_until_loaded()

    # ------------------------------------------------------------------ 공통 동작
    def wait_until_loaded(self, timeout: float | None = None) -> None:
        self.wait.gone(LOADING, timeout=timeout or TIMEOUTS.LONG)

    def tap(self, locator: Locator) -> None:
        self.wait.clickable(locator).click()

    def tap_after_scroll(self, locator: Locator) -> None:
        """화면 밖에 있을 수 있는 요소는 스크롤해서 찾은 뒤 누른다."""
        self.wait.visible(locator.scroll_into_view())
        self.tap(locator)

    def text_of(self, locator: Locator) -> str:
        return self.wait.visible(locator).text

    def price_of(self, locator: Locator) -> int:
        """'18,000원' → 18000"""
        digits = "".join(ch for ch in self.text_of(locator) if ch.isdigit())
        assert digits, f"{locator} 에서 금액을 읽을 수 없음"
        return int(digits)
