"""AI 출력 검증기와 계획 생성기 테스트."""
import copy

import pytest
from pydantic import ValidationError

from hotfix_tc.builder import build_plan
from hotfix_tc.models import AIResult
from hotfix_tc.schema import build_output_schema
from hotfix_tc.validator import validate


def codes(report, level=None):
    return {i.code for i in report.issues if level is None or i.level == level}


# ---------------------------------------------------------------- validator
def test_좋은_응답은_오류없이_사람확인_대상만_경고한다(good, suite):
    report = validate(good, suite)

    assert report.errors == []
    assert report.status == "NEEDS_REVIEW"
    assert codes(report) == {"HIGH_PRIORITY_EXCLUDED"}


def test_나쁜_응답의_문제를_모두_잡아낸다(bad, suite):
    report = validate(bad, suite)

    assert report.status == "FAIL"
    assert {"UNKNOWN_TC", "UNKNOWN_DOMAIN", "SILENT_DROP"} <= codes(report, "ERROR")
    assert {"LOW_CONFIDENCE", "UNCLASSIFIED_DOMAIN", "MISSING_RATIONALE", "HIGH_PRIORITY_EXCLUDED"} <= codes(report, "WARN")
    dropped = {i.message.split("의 ")[1].split("(")[0] for i in report.errors if i.code == "SILENT_DROP"}
    assert dropped == {"TC-12", "TC-13", "TC-32"}


def test_수정확인_TC가_없으면_오류(good_raw, suite):
    raw = copy.deepcopy(good_raw)
    for s in raw["selected_tcs"]:
        s["category"] = "impact_regression"

    assert "NO_FIX_VERIFICATION" in codes(validate(AIResult.model_validate(raw), suite), "ERROR")


def test_수정확인_TC가_모두_수동이면_자동검증_불가_경고(good_raw, suite):
    raw = copy.deepcopy(good_raw)
    raw["selected_tcs"] = [s for s in raw["selected_tcs"] if s["tc_id"] not in ("TC-11", "TC-12")]
    raw["excluded_tcs"] += [{"tc_id": "TC-12", "reason": "테스트"}]

    assert "FIX_NOT_AUTOMATED" in codes(validate(AIResult.model_validate(raw), suite), "WARN")


def test_같은_TC를_선택과_제외에_동시에_넣으면_모순(good_raw, suite):
    raw = copy.deepcopy(good_raw)
    raw["excluded_tcs"].append({"tc_id": "TC-11", "reason": "모순"})
    raw["selected_tcs"].append(dict(raw["selected_tcs"][0]))

    assert {"CONTRADICTION", "DUPLICATE"} <= codes(validate(AIResult.model_validate(raw), suite), "ERROR")


def test_형식이_틀린_응답은_파싱_단계에서_거절된다(good_raw):
    raw = copy.deepcopy(good_raw)
    raw["selected_tcs"][0]["category"] = "nice_to_have"
    raw["selected_tcs"][1]["extra_field"] = "x"

    with pytest.raises(ValidationError):
        AIResult.model_validate(raw)


# ---------------------------------------------------------------- builder
def test_필수_스모크는_AI가_빠뜨려도_항상_포함된다(bad, suite):
    plan = build_plan(bad, suite)
    ids = [i.tc.id for i in plan.items]

    assert {t.id for t in suite.smoke} <= set(ids)
    assert "TC-34" not in ids, "존재하지 않는 TC 는 계획에 들어가면 안 됨"


def test_계획은_수정확인_회귀_스모크_순서이고_TC_내용은_원본_그대로다(good, suite):
    plan = build_plan(good, suite)
    order = [i.category for i in plan.items]

    assert order == sorted(order, key=["fix_verification", "impact_regression", "smoke"].index)
    for item in plan.items:
        assert item.tc is suite.by_id[item.tc.id]
    assert len(plan.items) < plan.full_count and plan.minutes < plan.full_minutes


# ---------------------------------------------------------------- schema
def test_출력_스키마는_Full_TC의_ID와_도메인만_허용한다(suite):
    schema = build_output_schema(suite)
    tc_enum = schema["properties"]["selected_tcs"]["items"]["properties"]["tc_id"]["enum"]
    domain_enum = (schema["properties"]["impact_analysis"]["properties"]["affected_domains"]
                   ["items"]["properties"]["domain"]["enum"])

    assert tc_enum == [t.id for t in suite.test_cases]
    assert set(domain_enum) == set(suite.domains)

    def walk(node):
        if node.get("type") == "object":
            assert node["additionalProperties"] is False
            assert set(node["required"]) == set(node["properties"])
            for child in node["properties"].values():
                walk(child)
        if node.get("type") == "array":
            walk(node["items"])

    walk(schema)
