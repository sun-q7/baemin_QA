"""전체 흐름 테스트: 재생 → 검증 → 계획 → 문제 2 스텁에 장애 주입 실행 → 리포트.

문제 2 테스트 스위트를 하위 프로세스로 실제 실행하므로 수 초가 걸린다.
"""
from hotfix_tc.cli import EXIT_FAIL, EXIT_REVIEW, main
from tests.conftest import ROOT

INCIDENT = str(ROOT / "data" / "incidents" / "INC-001.json")


def test_좋은_응답은_장애를_재현하고_핫픽스후_통과하며_사람검토로_넘어간다(tmp_path):
    out = tmp_path / "report.md"

    code = main(["--incident", INCIDENT, "--replay", str(ROOT / "replays" / "INC-001.good.json"),
                 "--verify-fault", "cancel_no_restore", "--out", str(out)])

    report = out.read_text(encoding="utf-8")
    assert code == EXIT_REVIEW
    assert "선택한 수정 확인 TC 가 장애를 잡아냄" in report
    assert "| TC-11 | ❌ 실패 | ✅ 통과 |" in report
    assert "핫픽스 TC **12개" in report


def test_나쁜_응답은_정적검증과_장애재현_모두_실패한다(tmp_path):
    out = tmp_path / "report.md"

    code = main(["--incident", INCIDENT, "--replay", str(ROOT / "replays" / "INC-001.bad.json"),
                 "--verify-fault", "cancel_no_restore", "--out", str(out)])

    report = out.read_text(encoding="utf-8")
    assert code == EXIT_FAIL
    assert "선택한 수정 확인 TC 로는 장애를 잡지 못함" in report
    assert "| TC-14 | ✅ 통과 | ✅ 통과 |" in report, "TC-14 는 장애가 있어도 통과 → 장애를 검증하지 못하는 선택"
