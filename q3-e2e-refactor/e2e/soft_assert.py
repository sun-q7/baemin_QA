"""소프트 검증: 여러 항목을 모두 확인한 뒤 실패한 것을 한꺼번에 보고한다.

E2E 는 한 번 실행에 비용이 크므로, 첫 번째 불일치에서 멈추지 않고
'주문번호/상태/메뉴/금액 중 무엇이 틀렸는지'를 한 번의 실행으로 모두 알 수 있게 한다.
"""
from __future__ import annotations

from contextlib import contextmanager


class SoftAssert:
    def __init__(self) -> None:
        self.failures: list[str] = []

    def equal(self, actual, expected, what: str) -> None:
        if actual != expected:
            self.failures.append(f"- {what}: 기대 {expected!r}, 실제 {actual!r}")

    def true(self, condition: bool, what: str) -> None:
        if not condition:
            self.failures.append(f"- {what}")


@contextmanager
def soft_assertions(title: str):
    soft = SoftAssert()
    yield soft
    if soft.failures:
        raise AssertionError(f"{title} 검증 실패 {len(soft.failures)}건\n" + "\n".join(soft.failures))
