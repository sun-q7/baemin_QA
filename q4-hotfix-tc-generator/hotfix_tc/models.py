"""데이터 모델.

- TestCase / FullTcSuite: 입력 Full TC
- AIResult 이하: AI(LLM) 출력 형식. 검증 전에는 '믿을 수 없는 입력'으로 취급한다.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

PRIORITY_ORDER = {"HH": 0, "H": 1, "M": 2, "L": 3}


# ---------------------------------------------------------------- Full TC
@dataclass(frozen=True)
class TestCase:
    __test__ = False  # pytest 수집 대상 아님

    id: str
    title: str
    domain: str
    priority: str
    execution: str              # auto | manual
    automated_key: str | None   # 문제 2 pytest 테스트 식별자 (예: "tc11")
    smoke: bool                 # 어떤 장애든 항상 수행하는 필수 동선
    est_minutes: float
    preconditions: str
    steps: tuple[str, ...]
    expected: tuple[str, ...]

    @property
    def is_auto(self) -> bool:
        return self.execution == "auto" and bool(self.automated_key)


@dataclass(frozen=True)
class FullTcSuite:
    name: str
    test_cases: tuple[TestCase, ...]

    @classmethod
    def load(cls, path: Path) -> "FullTcSuite":
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        tcs = tuple(
            TestCase(
                id=t["id"], title=t["title"], domain=t["domain"], priority=t["priority"],
                execution=t["execution"], automated_key=t.get("automated_key"), smoke=t["smoke"],
                est_minutes=t["est_minutes"], preconditions=t["preconditions"],
                steps=tuple(t["steps"]), expected=tuple(t["expected"]),
            )
            for t in raw["test_cases"]
        )
        ids = [t.id for t in tcs]
        if len(ids) != len(set(ids)):
            raise ValueError("Full TC 에 중복 ID 가 있습니다")
        return cls(raw.get("suite", Path(path).stem), tcs)

    @property
    def by_id(self) -> dict[str, TestCase]:
        return {t.id: t for t in self.test_cases}

    @property
    def domains(self) -> list[str]:
        return sorted({t.domain for t in self.test_cases})

    @property
    def smoke(self) -> list[TestCase]:
        return [t for t in self.test_cases if t.smoke]

    def in_domains(self, domains: set[str]) -> list[TestCase]:
        return [t for t in self.test_cases if t.domain in domains]


# ---------------------------------------------------------------- AI 출력
class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class DomainImpact(_Strict):
    domain: str
    confidence: Literal["high", "medium", "low"]
    evidence: str


class UnaffectedDomain(_Strict):
    domain: str
    reason: str


class ImpactAnalysis(_Strict):
    summary: str
    root_cause_hypothesis: str
    affected_domains: list[DomainImpact]
    unaffected_domains: list[UnaffectedDomain]
    unknowns: list[str]


class SelectedTC(_Strict):
    tc_id: str
    category: Literal["fix_verification", "impact_regression"]
    reason: str
    focus_point: str


class ExcludedTC(_Strict):
    tc_id: str
    reason: str


class AIResult(_Strict):
    impact_analysis: ImpactAnalysis
    selected_tcs: list[SelectedTC]
    excluded_tcs: list[ExcludedTC]

    @property
    def affected_domain_names(self) -> set[str]:
        return {d.domain for d in self.impact_analysis.affected_domains}
