"""마크다운 리포트 (장애 대응 채널 공유 / QA 승인용)."""
from __future__ import annotations

from .analyzer import AnalysisOutput
from .builder import CATEGORY_LABEL, HotfixPlan
from .runner import DynamicCheck
from .validator import ValidationReport

STATUS_LABEL = {"PASS": "✅ PASS", "NEEDS_REVIEW": "⚠️ NEEDS_REVIEW (사람 확인 필요)", "FAIL": "❌ FAIL (사용 불가)"}
RUN_LABEL = {"passed": "✅ 통과", "failed": "❌ 실패", "not_run": "⏭️ 미실행"}


def _esc(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def render(incident: dict, analysis: AnalysisOutput, validation: ValidationReport,
           plan: HotfixPlan, dynamic: DynamicCheck | None = None) -> str:
    r = analysis.result
    ia = r.impact_analysis
    out: list[str] = []
    w = out.append

    w(f"# 핫픽스 검증 TC — {incident['incident_id']} {incident['title']}\n")
    w(f"- 분석: `{analysis.source}`")
    w(f"- AI 출력 자동 검증: **{STATUS_LABEL[validation.status]}**")
    if dynamic:
        w(f"- 장애 재현 검증: **{'✅ 선택한 수정 확인 TC 가 장애를 잡아냄' if dynamic.detects_incident else '❌ 선택한 수정 확인 TC 로는 장애를 잡지 못함'}**"
          f" (주입 장애: `{dynamic.fault}`)")
        w(f"- 핫픽스 후 자동화 TC: **{'✅ 전체 통과' if dynamic.hotfix_passed else '❌ 실패 있음'}**")
    w(f"- 규모: Full TC **{plan.full_count}개 / 약 {plan.full_minutes:.0f}분** → 핫픽스 TC **{len(plan.items)}개 / 약 {plan.minutes:.0f}분**"
      f" (자동 {len(plan.auto_items)} · 수동 {len(plan.manual_items)})")
    w("- 최종 확정: ⬜ QA 담당자 승인 대기\n")

    w("## 1. 영향 범위 분석 (AI)\n")
    w(f"**요약:** {ia.summary}\n")
    w(f"**원인 가설:** {ia.root_cause_hypothesis}\n")
    w("| 영향 도메인 | 확신도 | 근거 |\n|---|---|---|")
    for d in ia.affected_domains:
        w(f"| {d.domain} | {d.confidence} | {_esc(d.evidence)} |")
    if ia.unaffected_domains:
        w("\n| 영향 없음으로 판단 | 이유 |\n|---|---|")
        for d in ia.unaffected_domains:
            w(f"| {d.domain} | {_esc(d.reason)} |")
    if ia.unknowns:
        w("\n**확인되지 않은 정보 (사람이 확인 필요):**")
        for u in ia.unknowns:
            w(f"- {u}")

    w("\n## 2. AI 출력 자동 검증\n")
    if validation.issues:
        w("| 수준 | 코드 | 내용 |\n|---|---|---|")
        for i in validation.issues:
            w(f"| {i.level} | `{i.code}` | {_esc(i.message)} |")
    else:
        w("발견된 문제 없음.")

    if dynamic:
        w("\n## 3. 장애 재현 검증 (자동화 TC 실행)\n")
        w(f"핫픽스 전 상태를 재현하기 위해 스텁 서버에 `{dynamic.fault}` 장애를 주입하고 **수정 확인 TC** 를 실행했습니다. "
          "적어도 하나가 실패해야 이 TC 들로 수정 여부를 판단할 수 있습니다.\n")
        w("| TC | 장애 주입 상태 | 핫픽스 후 상태 |\n|---|---|---|")
        for tc_id in sorted(set(dynamic.fix_results) | set(dynamic.after_fix_results)):
            w(f"| {tc_id} | {RUN_LABEL.get(dynamic.fix_results.get(tc_id, ''), '-')} "
              f"| {RUN_LABEL.get(dynamic.after_fix_results.get(tc_id, ''), '-')} |")

    w(f"\n## {'4' if dynamic else '3'}. 핫픽스 검증 TC ({len(plan.items)}개)\n")
    w("| 순서 | 구분 | TC | 우선순위 | 수행 | 제목 | 이번 장애에서 확인할 점 |\n|---|---|---|---|---|---|---|")
    for n, item in enumerate(plan.items, 1):
        tc = item.tc
        w(f"| {n} | {CATEGORY_LABEL[item.category]} | {tc.id} | {tc.priority} | {'자동' if tc.is_auto else '수동'} "
          f"| {_esc(tc.title)} | {_esc(item.focus_point)} |")

    w("\n<details><summary>TC 상세 (원본 Full TC 의 단계·기대 결과 그대로)</summary>\n")
    for item in plan.items:
        tc = item.tc
        w(f"### {tc.id} {tc.title}")
        w(f"- 선택 이유: {item.reason}")
        w(f"- 사전 조건: {tc.preconditions}")
        w("- 단계: " + " → ".join(tc.steps))
        w("- 기대 결과: " + " / ".join(tc.expected) + "\n")
    w("</details>\n")

    w(f"## {'5' if dynamic else '4'}. 제외한 TC와 이유 (AI)\n")
    if r.excluded_tcs:
        w("| TC | 이유 |\n|---|---|")
        for e in r.excluded_tcs:
            w(f"| {e.tc_id} | {_esc(e.reason)} |")
    else:
        w("없음.")
    w("\n그 밖의 TC 는 영향 없음으로 판단한 도메인에 속해 이번 핫픽스 검증에서 제외되었습니다.")
    return "\n".join(out) + "\n"
