"""Claude 호출부 테스트.

실제 API 를 호출하지 않고(비용·키 불필요), 가짜 HTTP 전송 계층으로
'어떤 요청을 보내는지'와 '응답을 어떻게 처리하는지'를 검증한다.
"""
import json

import anthropic
import httpx2
import pytest

from hotfix_tc.analyzer import AnalysisFailed, ClaudeAnalyzer, ReplayAnalyzer
from tests.conftest import ROOT


def fake_client(response_body: dict, captured: list):
    def handler(request: httpx2.Request) -> httpx2.Response:
        captured.append(request)
        return httpx2.Response(200, json=response_body)

    return anthropic.Anthropic(api_key="test-key", max_retries=0,
                               http_client=httpx2.Client(transport=httpx2.MockTransport(handler)))


def message(text: str | None, stop_reason: str = "end_turn") -> dict:
    content = [{"type": "text", "text": text}] if text is not None else []
    return {
        "id": "msg_test", "type": "message", "role": "assistant", "model": "claude-opus-5-5",
        "content": content, "stop_reason": stop_reason, "stop_sequence": None,
        "usage": {"input_tokens": 100, "output_tokens": 50, "cache_read_input_tokens": 80},
    }


def test_요청_형식_모델_구조화출력_폴백_캐시(good_raw, suite, incident, tmp_path):
    captured = []
    record = tmp_path / "recorded.json"
    analyzer = ClaudeAnalyzer(client=fake_client(message(json.dumps(good_raw, ensure_ascii=False)), captured),
                              record_to=record)

    out = analyzer.analyze(incident, suite)

    body = json.loads(captured[0].content)
    assert body["model"] == "claude-opus-5-5"
    assert body["fallbacks"] == "default"
    assert "server-side-fallback-2026-07-01" in captured[0].headers["anthropic-beta"]
    assert body["output_config"]["effort"] == "high"
    assert body["output_config"]["format"]["type"] == "json_schema"
    assert body["system"][1]["cache_control"] == {"type": "ephemeral"}, "Full TC 블록은 캐시 대상"
    assert "INC-001" in body["messages"][0]["content"], "장애 정보는 user 메시지로 전달"

    assert out.result.selected_tcs[0].tc_id == "TC-11"
    assert out.meta["cache_read_input_tokens"] == 80
    assert json.loads(record.read_text(encoding="utf-8"))["result"] == good_raw, "기록된 응답은 그대로 재생 가능"


def test_모델이_거절하면_명확한_오류(suite, incident):
    analyzer = ClaudeAnalyzer(client=fake_client(message(None, stop_reason="refusal"), []))

    with pytest.raises(AnalysisFailed, match="거절"):
        analyzer.analyze(incident, suite)


def test_출력이_잘리면_명확한_오류(suite, incident):
    analyzer = ClaudeAnalyzer(client=fake_client(message('{"impact_', stop_reason="max_tokens"), []))

    with pytest.raises(AnalysisFailed, match="max_tokens"):
        analyzer.analyze(incident, suite)


def test_다른_장애의_재생_파일은_거절(suite, incident):
    with pytest.raises(AnalysisFailed, match="장애 ID"):
        ReplayAnalyzer(ROOT / "replays" / "INC-001.good.json").analyze({**incident, "incident_id": "INC-999"}, suite)
