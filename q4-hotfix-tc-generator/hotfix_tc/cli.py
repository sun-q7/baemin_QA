"""실행 진입점.

python -m hotfix_tc --incident data/incidents/INC-001.json --replay replays/INC-001.good.json
python -m hotfix_tc --incident data/incidents/INC-001.json --replay replays/INC-001.good.json --verify-fault cancel_no_restore
python -m hotfix_tc --incident data/incidents/INC-001.json --live      # Claude API 호출 (인증 필요)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .analyzer import AnalysisFailed, ClaudeAnalyzer, ReplayAnalyzer
from .builder import build_plan
from .models import FullTcSuite
from .report import render
from .runner import dynamic_check
from .validator import validate

ROOT = Path(__file__).resolve().parents[1]

EXIT_OK, EXIT_REVIEW, EXIT_FAIL = 0, 2, 1


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="장애 정보로 핫픽스 검증 TC 를 생성하고 자동 검증합니다.")
    p.add_argument("--incident", type=Path, required=True, help="장애 정보 JSON")
    p.add_argument("--full-tc", type=Path, default=ROOT / "data" / "full_tc.json")
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--live", action="store_true", help="Claude API 호출")
    mode.add_argument("--replay", type=Path, help="저장된 AI 응답 재생 (API 키 불필요)")
    p.add_argument("--record", type=Path, help="--live 응답을 재생용 파일로 저장")
    p.add_argument("--model", default="claude-opus-5-5")
    p.add_argument("--verify-fault", help="문제 2 스텁에 이 장애를 주입해 수정 확인 TC 가 장애를 잡는지 실행 검증")
    p.add_argument("--out", type=Path, help="리포트 저장 경로 (기본: 표준 출력)")
    args = p.parse_args(argv)

    incident = json.loads(args.incident.read_text(encoding="utf-8"))
    suite = FullTcSuite.load(args.full_tc)
    analyzer = ClaudeAnalyzer(model=args.model, record_to=args.record) if args.live else ReplayAnalyzer(args.replay)

    try:
        analysis = analyzer.analyze(incident, suite)
    except AnalysisFailed as exc:
        print(f"[분석 실패] {exc}", file=sys.stderr)
        return EXIT_FAIL

    validation = validate(analysis.result, suite)
    plan = build_plan(analysis.result, suite)
    dynamic = dynamic_check(plan, args.verify_fault) if args.verify_fault else None

    report = render(incident, analysis, validation, plan, dynamic)
    if args.out:
        args.out.write_text(report, encoding="utf-8")
        print(f"리포트 저장: {args.out}")
    else:
        print(report)

    if validation.status == "FAIL" or (dynamic and not (dynamic.detects_incident and dynamic.hotfix_passed)):
        return EXIT_FAIL
    return EXIT_REVIEW if validation.status == "NEEDS_REVIEW" else EXIT_OK
