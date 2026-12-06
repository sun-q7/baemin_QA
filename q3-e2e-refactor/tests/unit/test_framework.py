"""E2E 프레임워크 자체의 단위 테스트 (기기/Appium 서버 없이 실행).

E2E 인프라 코드(대기, 팝업 처리, 셀렉터)도 코드이므로 테스트한다.
특히 '원본처럼 NPE 가 아니라 원인이 담긴 메시지로 실패하는가'를 확인한다.
"""
import time

import pytest
from selenium.common.exceptions import NoSuchElementException

from e2e.locator import Locator
from e2e.popups import KnownPopup, PopupGuard
from e2e.soft_assert import soft_assertions
from e2e.waits import ElementWaitTimeout, Waiter


# ---------------------------------------------------------------- fakes
class FakeElement:
    def __init__(self, text="", displayed=True, enabled=True, on_click=None):
        self.text, self._displayed, self._enabled, self._on_click = text, displayed, enabled, on_click

    def is_displayed(self):
        return self._displayed

    def is_enabled(self):
        return self._enabled

    def click(self):
        if self._on_click:
            self._on_click()


class FakeDriver:
    """locator → (시작 시각 기준 등장 시점, 요소) 목록으로 '시간에 따라 바뀌는 화면'을 흉내낸다."""

    def __init__(self):
        self.t0 = time.monotonic()
        self.screen: dict[tuple[str, str], list[tuple[float, float, FakeElement]]] = {}

    def show(self, locator: Locator, element: FakeElement, after: float = 0, until: float = 1e9):
        self.screen.setdefault((locator.by, locator.value), []).append((after, until, element))

    def hide(self, locator: Locator):
        self.screen.pop((locator.by, locator.value), None)

    def find_elements(self, by, value):
        now = time.monotonic() - self.t0
        return [el for after, until, el in self.screen.get((by, value), []) if after <= now < until]

    def find_element(self, by, value):
        found = self.find_elements(by, value)
        if not found:
            raise NoSuchElementException(value)
        return found[0]


PAY = Locator.id("pay_button", "결제하기 버튼")
STATUS = Locator.id("order_status_label", "주문 상태 라벨")
LOADING = Locator.id("loading_indicator", "로딩")


# ---------------------------------------------------------------- Waiter
def test_요소가_늦게_나타나도_고정_sleep_없이_나타나는_즉시_반환한다():
    driver = FakeDriver()
    driver.show(PAY, FakeElement("결제하기"), after=0.4)

    started = time.monotonic()
    el = Waiter(driver).visible(PAY, timeout=5)

    assert el.text == "결제하기"
    assert time.monotonic() - started < 1.5, "조건 충족 즉시 반환해야 함 (최대 제한시간까지 기다리지 않음)"


def test_요소를_못찾으면_NPE가_아니라_무엇을_기다렸는지_알려주며_실패한다():
    with pytest.raises(ElementWaitTimeout) as exc:
        Waiter(FakeDriver()).visible(PAY, timeout=0.5)

    message = str(exc.value)
    assert "결제하기 버튼" in message and "pay_button" in message and "제한 0.5s" in message


def test_비활성_버튼은_클릭_가능_상태가_될_때까지_기다린다():
    driver = FakeDriver()
    driver.show(PAY, FakeElement(enabled=False), until=0.4)
    driver.show(PAY, FakeElement(enabled=True), after=0.4)

    assert Waiter(driver).clickable(PAY, timeout=3).is_enabled()


def test_상태_텍스트가_기대값이_될_때까지_기다린다():
    driver = FakeDriver()
    driver.show(STATUS, FakeElement("결제 처리 중"), until=0.5)
    driver.show(STATUS, FakeElement("접수 대기"), after=0.5)

    assert Waiter(driver).text_equals(STATUS, "접수 대기", timeout=3).text == "접수 대기"


def test_상태가_바뀌지_않으면_마지막으로_본_값을_알려주며_실패한다():
    driver = FakeDriver()
    driver.show(STATUS, FakeElement("결제 실패"))

    with pytest.raises(ElementWaitTimeout, match="마지막 값: '결제 실패'"):
        Waiter(driver).text_equals(STATUS, "접수 대기", timeout=0.5)


def test_로딩이_없으면_즉시_통과하고_있으면_사라질_때까지_기다린다():
    driver = FakeDriver()
    assert Waiter(driver).gone(LOADING, timeout=0.5)

    driver.show(LOADING, FakeElement(), until=0.4)
    started = time.monotonic()
    assert Waiter(driver).gone(LOADING, timeout=3)
    assert time.monotonic() - started >= 0.3


# ---------------------------------------------------------------- PopupGuard
def test_방해_팝업이_가리고_있으면_닫고_다시_시도해_성공한다():
    driver = FakeDriver()
    popup = KnownPopup("이벤트 팝업",
                       Locator.id("event_popup_container", "이벤트 팝업"),
                       Locator.id("event_popup_close", "닫기"))

    def close_popup():
        driver.hide(popup.container)
        driver.show(PAY, FakeElement("결제하기"))  # 팝업이 닫혀야 버튼이 보임

    driver.show(popup.container, FakeElement())
    driver.show(popup.close, FakeElement(on_click=close_popup))
    guard = PopupGuard(driver, popups=(popup,))

    el = Waiter(driver, guard).visible(PAY, timeout=0.5)

    assert el.text == "결제하기"
    assert guard.dismissed == ["이벤트 팝업"], "어떤 팝업을 닫았는지 기록되어야 함"


# ---------------------------------------------------------------- Locator
def test_정확한_텍스트_셀렉터는_부분일치가_아니며_따옴표를_이스케이프한다():
    loc = Locator.exact_text('"치킨" 할인', "배너")
    assert loc.value == 'new UiSelector().text("\\"치킨\\" 할인")'
    assert "textContains" not in loc.value


def test_스크롤_탐색_셀렉터는_UiScrollable로_감싼다():
    loc = Locator.accessibility("menu_42", "메뉴").scroll_into_view()
    assert loc.value == ('new UiScrollable(new UiSelector().scrollable(true))'
                         '.scrollIntoView(new UiSelector().description("menu_42"))')


# ---------------------------------------------------------------- SoftAssert
def test_소프트_검증은_틀린_항목을_모두_모아서_보고한다():
    with pytest.raises(AssertionError) as exc:
        with soft_assertions("주문 현황") as soft:
            soft.equal("접수 대기", "접수 대기", "상태")
            soft.equal(1, 2, "수량")
            soft.equal(18000, 39000, "금액")

    assert "검증 실패 2건" in str(exc.value)
    assert "수량" in str(exc.value) and "금액" in str(exc.value)
