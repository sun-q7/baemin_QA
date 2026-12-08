"""최종 핫픽스 TC 세트 구성.

- 필수 스모크는 AI 판단과 무관하게 '코드가' 항상 넣는다 (AI 가 빠뜨려도 핵심 동선은 확인됨).
- TC 의 단계와 기대 결과는 원본 Full TC 를 그대로 가져온다. AI 는 고르기만 하고 내용을 쓰지 않는다.
  → AI 가 기대 결과를 지어내는 문제가 구조적으로 생기지 않는다.
"""
from __future__ import annotations

from dataclasses import dataclass

from .models import PRIORITY_ORDER, AIResult, FullTcSuite, TestCase

CATEGORY_ORDER = {"fix_verification": 0, "impact_regression": 1, "smoke": 2}
CATEGORY_LABEL = {"fix_verification": "수정 확인", "impact_regression": "영향 범위 회귀", "smoke": "필수 스모크"}


@dataclass(frozen=True)
class PlanItem:
    tc: TestCase
    category: str        # fix_verification | impact_regression | smoke
    reason: str
    focus_point: str


@dataclass(frozen=True)
class HotfixPlan:
    items: tuple[PlanItem, ...]
    full_count: int
    full_minutes: float

    @property
    def minutes(self) -> float:
        return sum(i.tc.est_minutes for i in self.items)

    @property
    def auto_items(self) -> list[PlanItem]:
        return [i for i in self.items if i.tc.is_auto]

    @property
    def manual_items(self) -> list[PlanItem]:
        return [i for i in self.items if not i.tc.is_auto]


def build_plan(result: AIResult, suite: FullTcSuite) -> HotfixPlan:
    tcs = suite.by_id
    items: dict[str, PlanItem] = {}

    for s in result.selected_tcs:
        if s.tc_id in tcs and s.tc_id not in items:   # 검증에서 걸린 가짜 ID/중복은 계획에 넣지 않음
            items[s.tc_id] = PlanItem(tcs[s.tc_id], s.category, s.reason, s.focus_point)

    for tc in suite.smoke:
        if tc.id not in items:
            items[tc.id] = PlanItem(tc, "smoke", "필수 스모크 (AI 판단과 무관하게 항상 포함)",
                                    "핵심 동선이 정상인지 확인")

    ordered = sorted(items.values(), key=lambda i: (CATEGORY_ORDER[i.category],
                                                     PRIORITY_ORDER[i.tc.priority], i.tc.id))
    return HotfixPlan(tuple(ordered), len(suite.test_cases),
                      sum(t.est_minutes for t in suite.test_cases))
