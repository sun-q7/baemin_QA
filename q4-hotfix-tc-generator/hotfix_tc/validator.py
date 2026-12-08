"""AI 출력 자동 검증 (정적 검사).

AI 가 고른 핫픽스 TC 를 그대로 믿지 않는다. 사람이 검토하기 전에 기계적으로 잡을 수 있는 문제를 먼저 걸러낸다.

ERROR (결과 사용 불가)          WARN (사람이 반드시 확인)
- 존재하지 않는 TC ID (지어냄)    - 영향 도메인의 HH/H TC 를 제외
- 존재하지 않는 도메인            - 수정 확인 TC 가 모두 수동 (자동 재현 불가)
- 중복 선택 / 선택과 제외에 동시   - 확신도 낮은 영향 도메인
- 수정 확인 TC 없음               - 설명(reason/focus) 누락
- 영향 도메인 TC 를 말없이 누락    - 영향도 미분류 도메인 (영향/무영향 어디에도 없음)
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from .models import AIResult, FullTcSuite


@dataclass(frozen=True)
class Issue:
    level: str   # ERROR | WARN
    code: str
    message: str


@dataclass
class ValidationReport:
    issues: list[Issue] = field(default_factory=list)

    def error(self, code: str, message: str) -> None:
        self.issues.append(Issue("ERROR", code, message))

    def warn(self, code: str, message: str) -> None:
        self.issues.append(Issue("WARN", code, message))

    @property
    def errors(self) -> list[Issue]:
        return [i for i in self.issues if i.level == "ERROR"]

    @property
    def warnings(self) -> list[Issue]:
        return [i for i in self.issues if i.level == "WARN"]

    @property
    def status(self) -> str:
        if self.errors:
            return "FAIL"
        return "NEEDS_REVIEW" if self.warnings else "PASS"


def validate(result: AIResult, suite: FullTcSuite) -> ValidationReport:
    report = ValidationReport()
    tcs = suite.by_id
    known_domains = set(suite.domains)

    selected_ids = [s.tc_id for s in result.selected_tcs]
    excluded_ids = [e.tc_id for e in result.excluded_tcs]

    # 1) 지어낸 TC ID / 도메인
    for tc_id in sorted(set(selected_ids + excluded_ids) - tcs.keys()):
        report.error("UNKNOWN_TC", f"Full TC 에 없는 TC ID: {tc_id} (AI 가 지어냈을 가능성)")
    analysis = result.impact_analysis
    for d in [x.domain for x in analysis.affected_domains] + [x.domain for x in analysis.unaffected_domains]:
        if d not in known_domains:
            report.error("UNKNOWN_DOMAIN", f"Full TC 에 없는 도메인: {d}")

    # 2) 중복 / 모순
    for tc_id, n in Counter(selected_ids).items():
        if n > 1:
            report.error("DUPLICATE", f"{tc_id} 가 {n}번 선택됨")
    for tc_id in sorted(set(selected_ids) & set(excluded_ids)):
        report.error("CONTRADICTION", f"{tc_id} 가 선택과 제외에 동시에 있음")
    affected = result.affected_domain_names
    unaffected = {d.domain for d in analysis.unaffected_domains}
    for d in sorted(affected & unaffected):
        report.error("CONTRADICTION", f"도메인 '{d}' 가 영향/무영향에 동시에 있음")

    # 3) 수정 확인 TC 존재
    fix = [s for s in result.selected_tcs if s.category == "fix_verification" and s.tc_id in tcs]
    if not fix:
        report.error("NO_FIX_VERIFICATION", "장애 수정을 직접 확인하는 TC(fix_verification)가 없음")
    elif not any(tcs[s.tc_id].is_auto for s in fix):
        report.warn("FIX_NOT_AUTOMATED", "수정 확인 TC 가 모두 수동 → 장애 재현 여부를 자동으로 검증할 수 없음")

    # 4) 말없는 누락: 영향 도메인의 TC 는 선택 / 제외(사유) / 필수 스모크 중 하나여야 함
    accounted = set(selected_ids) | set(excluded_ids) | {t.id for t in suite.smoke}
    for tc in suite.in_domains(affected):
        if tc.id not in accounted:
            report.error("SILENT_DROP",
                         f"영향 도메인 '{tc.domain}' 의 {tc.id}({tc.priority}) 가 선택도 제외 사유도 없이 빠짐")

    # 5) 사람 확인이 필요한 판단
    for e in result.excluded_tcs:
        tc = tcs.get(e.tc_id)
        if tc and tc.domain in affected and tc.priority in ("HH", "H"):
            report.warn("HIGH_PRIORITY_EXCLUDED",
                        f"영향 도메인의 {tc.priority} TC {tc.id} 제외 — 사유 확인 필요: {e.reason}")
    for d in analysis.affected_domains:
        if d.confidence == "low":
            report.warn("LOW_CONFIDENCE", f"확신도 낮은 영향 도메인 '{d.domain}': {d.evidence}")
    for d in sorted(known_domains - affected - unaffected):
        report.warn("UNCLASSIFIED_DOMAIN", f"도메인 '{d}' 의 영향 여부 판단이 없음")
    for s in result.selected_tcs:
        if not s.reason.strip() or not s.focus_point.strip():
            report.warn("MISSING_RATIONALE", f"{s.tc_id} 의 선택 이유 또는 확인 포인트가 비어 있음")
    for e in result.excluded_tcs:
        if not e.reason.strip():
            report.warn("MISSING_RATIONALE", f"{e.tc_id} 의 제외 이유가 비어 있음")

    return report
