"""Claude 구조화 출력(Structured Outputs)용 JSON Schema.

TC ID 와 도메인을 Full TC 에 있는 값만 허용하는 enum 으로 만든다.
→ 모델이 존재하지 않는 TC ID 나 도메인을 '생성 단계에서부터' 만들 수 없게 한다.
(저장된 응답 재생이나 다른 모델을 쓸 때를 대비해 validator 에서 한 번 더 검사한다 — 이중 방어)
"""
from __future__ import annotations

from .models import FullTcSuite


def _obj(properties: dict, required: list[str] | None = None) -> dict:
    return {
        "type": "object",
        "properties": properties,
        "required": required or list(properties),
        "additionalProperties": False,
    }


def build_output_schema(suite: FullTcSuite) -> dict:
    tc_id = {"type": "string", "enum": [t.id for t in suite.test_cases]}
    domain = {"type": "string", "enum": suite.domains}
    text = {"type": "string"}

    return _obj({
        "impact_analysis": _obj({
            "summary": text,
            "root_cause_hypothesis": text,
            "affected_domains": {"type": "array", "items": _obj({
                "domain": domain,
                "confidence": {"type": "string", "enum": ["high", "medium", "low"]},
                "evidence": text,
            })},
            "unaffected_domains": {"type": "array", "items": _obj({
                "domain": domain,
                "reason": text,
            })},
            "unknowns": {"type": "array", "items": text},
        }),
        "selected_tcs": {"type": "array", "items": _obj({
            "tc_id": tc_id,
            "category": {"type": "string", "enum": ["fix_verification", "impact_regression"]},
            "reason": text,
            "focus_point": text,
        })},
        "excluded_tcs": {"type": "array", "items": _obj({
            "tc_id": tc_id,
            "reason": text,
        })},
    })
