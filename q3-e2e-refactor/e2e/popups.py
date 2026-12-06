"""방해 팝업 처리.

운영 앱에서는 이벤트, 쿠폰, 공지, 업데이트 팝업이 수시로 바뀐다.
테스트 흐름 곳곳에 'if 팝업이면 닫기'를 흩뿌리지 않고 한곳에서 관리한다.
- 대기 실패 직전(Waiter) 과 테스트 시작 시 호출된다.
- 처리한 팝업은 로그로 남겨, 어떤 팝업이 테스트를 방해하는지 추적할 수 있게 한다.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass

from .locator import Locator

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class KnownPopup:
    name: str
    container: Locator
    close: Locator


DEFAULT_POPUPS: tuple[KnownPopup, ...] = (
    KnownPopup("이벤트/광고 팝업",
               Locator.id("event_popup_container", "이벤트 팝업"),
               Locator.id("event_popup_close", "이벤트 팝업 닫기")),
    KnownPopup("쿠폰 안내 바텀시트",
               Locator.id("coupon_sheet_container", "쿠폰 바텀시트"),
               Locator.id("coupon_sheet_dismiss", "쿠폰 바텀시트 닫기")),
    KnownPopup("앱 업데이트 안내",
               Locator.id("update_dialog", "업데이트 다이얼로그"),
               Locator.id("update_dialog_later", "업데이트 나중에")),
    # 런타임 권한은 driver 옵션 autoGrantPermissions 로 처리하므로 여기서는 제외
)


class PopupGuard:
    def __init__(self, driver, popups: tuple[KnownPopup, ...] = DEFAULT_POPUPS):
        self.driver = driver
        self.popups = popups
        self.dismissed: list[str] = []

    def dismiss_all(self) -> bool:
        """현재 떠 있는 알려진 팝업을 모두 닫는다. 하나라도 닫았으면 True."""
        closed_any = False
        for popup in self.popups:
            if self._is_shown(popup.container):
                buttons = self.driver.find_elements(popup.close.by, popup.close.value)
                if buttons:
                    buttons[0].click()
                    self.dismissed.append(popup.name)
                    log.warning("방해 팝업 닫음: %s", popup.name)
                    closed_any = True
        return closed_any

    def _is_shown(self, locator: Locator) -> bool:
        return any(e.is_displayed() for e in self.driver.find_elements(locator.by, locator.value))
