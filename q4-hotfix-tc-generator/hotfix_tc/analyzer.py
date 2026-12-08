"""AI 영향 범위 분석 및 TC 선택.

- ClaudeAnalyzer : Claude API 호출 (구조화 출력으로 JSON 형식 보장)
- ReplayAnalyzer : 저장해 둔 응답을 재생. API 키 없이 데모/테스트/CI 에서 동일한 결과를 재현하기 위함.

두 경우 모두 결과를 '검증 전의 신뢰할 수 없는 출력'으로 돌려주고, 판단은 validator 가 한다.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from .models import AIResult, FullTcSuite
from .schema import build_output_schema

PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "system_prompt.md"
DEFAULT_MODEL = "claude-opus-5-5"


@dataclass
class AnalysisOutput:
    result: AIResult
    source: str                       # "claude:<model>" | "replay:<file>"
    meta: dict = field(default_factory=dict)


class Analyzer(Protocol):
    def analyze(self, incident: dict, suite: FullTcSuite) -> AnalysisOutput: ...


class AnalysisFailed(RuntimeError):
    pass


def _tc_catalog(suite: FullTcSuite) -> str:
    """Full TC 를 모델 입력용 JSON 으로 직렬화 (항상 같은 순서 → 프롬프트 캐시 재사용)."""
    rows = [{
        "id": t.id, "title": t.title, "domain": t.domain, "priority": t.priority,
        "execution": t.execution, "smoke": t.smoke,
        "steps": list(t.steps), "expected": list(t.expected),
    } for t in suite.test_cases]
    return json.dumps({"suite": suite.name, "test_cases": rows}, ensure_ascii=False, indent=1)


class ClaudeAnalyzer:
    def __init__(self, client=None, model: str = DEFAULT_MODEL, effort: str = "high",
                 record_to: Path | None = None):
        if client is None:
            import anthropic
            client = anthropic.Anthropic()  # ANTHROPIC_API_KEY 또는 `ant auth login` 프로필 사용
        self.client = client
        self.model = model
        self.effort = effort
        self.record_to = record_to

    def analyze(self, incident: dict, suite: FullTcSuite) -> AnalysisOutput:
        system_prompt = PROMPT_PATH.read_text(encoding="utf-8")
        response = self.client.beta.messages.create(
            model=self.model,
            max_tokens=16000,
            # 안전 분류기가 요청을 거절하면 서버가 다른 모델로 자동 재시도 (거절 범주별 기본 경로)
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            system=[
                {"type": "text", "text": system_prompt},
                # Full TC 는 장애마다 바뀌지 않으므로 캐시 → 반복 호출 비용/지연 절감
                {"type": "text", "text": "## Full TC 목록\n" + _tc_catalog(suite),
                 "cache_control": {"type": "ephemeral"}},
            ],
            messages=[{
                "role": "user",
                "content": "## 장애 정보\n" + json.dumps(incident, ensure_ascii=False, indent=1),
            }],
            output_config={
                "effort": self.effort,
                "format": {"type": "json_schema", "schema": build_output_schema(suite)},
            },
        )

        if response.stop_reason == "refusal":
            raise AnalysisFailed(f"모델이 요청을 거절했습니다: {response.stop_details}")
        if response.stop_reason == "max_tokens":
            raise AnalysisFailed("출력이 max_tokens 에서 잘렸습니다")

        text = next((b.text for b in response.content if b.type == "text"), None)
        if text is None:
            raise AnalysisFailed("응답에 텍스트 블록이 없습니다")
        data = json.loads(text)
        result = AIResult.model_validate(data)

        meta = {
            "model": response.model,
            "input_tokens": response.usage.input_tokens,
            "output_tokens": response.usage.output_tokens,
            "cache_read_input_tokens": getattr(response.usage, "cache_read_input_tokens", None),
        }
        if self.record_to:
            Path(self.record_to).write_text(json.dumps(
                {"_meta": {"source": "claude", **meta}, "result": data},
                ensure_ascii=False, indent=2), encoding="utf-8")
        return AnalysisOutput(result, f"claude:{response.model}", meta)


class ReplayAnalyzer:
    def __init__(self, path: Path):
        self.path = Path(path)

    def analyze(self, incident: dict, suite: FullTcSuite) -> AnalysisOutput:  # noqa: ARG002
        raw = json.loads(self.path.read_text(encoding="utf-8"))
        meta = raw.get("_meta", {})
        if meta.get("incident_id") and meta["incident_id"] != incident.get("incident_id"):
            raise AnalysisFailed(f"재생 파일의 장애 ID({meta['incident_id']})가 입력 장애와 다릅니다")
        # 스키마 검증: 형식이 틀린 응답은 여기서 바로 실패
        return AnalysisOutput(AIResult.model_validate(raw["result"]), f"replay:{self.path.name}", meta)
