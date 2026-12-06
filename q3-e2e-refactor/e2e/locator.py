"""셀렉터 정의.

원칙: resource-id > accessibility id(content-desc) > 정확한 텍스트(최후의 수단)
- textContains 는 사용하지 않는다. 화면 어디에나 같은 단어가 있을 수 있어 엉뚱한 요소를 잡는다.
- 모든 Locator 는 사람이 읽을 수 있는 이름(desc)을 가진다 → 실패 메시지에 그대로 출력된다.
"""
from __future__ import annotations

from dataclasses import dataclass

from appium.webdriver.common.appiumby import AppiumBy

from .config import rid

# UiAutomator2 드라이버의 UiSelector 탐색 전략. (Appium Python Client 의 상수는 deprecated 표시가 있어 문자열로 지정)
ANDROID_UIAUTOMATOR = "-android uiautomator"


def _quote(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


@dataclass(frozen=True)
class Locator:
    by: str
    value: str
    desc: str
    ui_selector: str  # UiScrollable 로 스크롤 탐색할 때 쓰는 UiSelector 표현

    @classmethod
    def id(cls, name: str, desc: str) -> "Locator":
        full = rid(name)
        return cls(AppiumBy.ID, full, desc, f'new UiSelector().resourceId("{_quote(full)}")')

    @classmethod
    def accessibility(cls, content_desc: str, desc: str) -> "Locator":
        return cls(AppiumBy.ACCESSIBILITY_ID, content_desc, desc,
                   f'new UiSelector().description("{_quote(content_desc)}")')

    @classmethod
    def exact_text(cls, text: str, desc: str) -> "Locator":
        """id 가 없는 시스템 다이얼로그 등에만 사용. 부분 일치가 아닌 '정확히 일치'."""
        selector = f'new UiSelector().text("{_quote(text)}")'
        return cls(ANDROID_UIAUTOMATOR, selector, desc, selector)

    def scroll_into_view(self) -> "Locator":
        """화면 밖에 있을 수 있는 요소를, 스크롤하며 찾는 Locator 로 변환."""
        expr = (f"new UiScrollable(new UiSelector().scrollable(true))"
                f".scrollIntoView({self.ui_selector})")
        return Locator(ANDROID_UIAUTOMATOR, expr, f"{self.desc}(스크롤 탐색)", self.ui_selector)

    def __str__(self) -> str:
        return f"'{self.desc}' [{self.by}={self.value}]"
