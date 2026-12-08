# 문제 4. 장애 대응 핫픽스 TC 생성기 (프로토타입)

운영 장애가 발생하면 **AI가 장애 정보로 영향 범위를 분석**하고, **Full TC에서 핵심만 골라 핫픽스 검증 TC 세트**를 만듭니다.
AI의 결과는 그대로 쓰지 않고 **자동으로 검증**한 뒤 QA 담당자가 승인합니다.

- 설계 문서: [`../docs/q4-design.md`](../docs/q4-design.md)
- 예시 리포트: [좋은 AI 응답](examples/INC-001.good.report.md) · [문제 있는 AI 응답](examples/INC-001.bad.report.md)

## 실행 방법

```bash
cd q4-hotfix-tc-generator
pip install -r requirements.txt -r ../q2-bmart-stock/requirements.txt
pytest                                   # 테스트 15개 (API 키 불필요)
```

**저장된 AI 응답으로 실행 (API 키 불필요)**
```bash
python -m hotfix_tc --incident data/incidents/INC-001.json \
  --replay replays/INC-001.good.json --verify-fault cancel_no_restore
```

**Claude API로 실제 분석**
```bash
ant auth login        # 또는 ANTHROPIC_API_KEY 환경변수 설정
python -m hotfix_tc --incident data/incidents/INC-001.json --live \
  --record replays/INC-001.live.json --verify-fault cancel_no_restore
```

| 옵션 | 설명 |
|---|---|
| `--live` / `--replay <파일>` | Claude API 호출 / 저장된 응답 재생 |
| `--record <파일>` | `--live` 응답을 재생용으로 저장 |
| `--verify-fault <장애>` | 문제 2 스텁 서버에 장애를 주입해 선택된 TC가 장애를 잡는지 실행 검증 |
| `--out <파일>` | 마크다운 리포트 저장 |

종료 코드: `0` 통과 · `2` 사람 확인 필요 · `1` 사용 불가

## 동작 구조

```
장애 정보(증상, 에러 로그, 최근 배포, 원인, 핫픽스 변경 파일) + Full TC(우선순위, 도메인 태그)
   │
   ▼
[1] AI 분석 (analyzer.py) ── Claude, 구조화 출력(JSON Schema)
   │   · 영향 도메인과 근거·확신도, 영향 없는 도메인과 이유, 모르는 정보
   │   · 선택 TC: 수정 확인 / 영향 범위 회귀 + 선택 이유 + 확인 포인트
   │   · 제외 TC: 영향 도메인인데 뺀 TC와 이유
   ▼
[2] 정적 검증 (validator.py) ── AI 출력을 믿지 않고 기계적으로 검사
   │   ERROR: 지어낸 TC/도메인, 중복·모순, 수정 확인 TC 없음, 말없는 누락
   │   WARN : 영향 도메인 HH/H 제외, 낮은 확신도, 미분류 도메인, 이유 누락
   ▼
[3] 계획 생성 (builder.py)
   │   · 필수 스모크는 AI와 무관하게 코드가 항상 추가
   │   · TC 단계·기대 결과는 원본 그대로 (AI는 고르기만 함)
   ▼
[4] 동적 검증 (runner.py) ── 선택적
   │   · 장애 주입(핫픽스 전 상태)에서 수정 확인 TC 실행 → 하나라도 실패해야 장애를 잡는 선택
   │   · 장애 없는 상태(핫픽스 후)에서 계획의 자동화 TC 전체 실행 → 모두 통과해야 배포 가능
   ▼
[5] 리포트 (report.py) → QA 담당자 승인
```

## AI를 믿지 않기 위한 장치

| 위험 | 대응 | 위치 |
|---|---|---|
| 존재하지 않는 TC ID를 지어냄 | ① 출력 스키마에서 TC ID를 Full TC 값만 허용하는 enum으로 제한 ② 검증기에서 다시 검사 | `schema.py`, `validator.py` |
| 기대 결과를 지어냄 | AI는 TC를 **고르기만** 하고, 단계·기대 결과는 원본 Full TC에서 그대로 가져옴 | `builder.py` |
| 중요한 TC를 말없이 빠뜨림 | 영향 도메인의 모든 TC는 선택하거나 제외 이유를 적어야 함. 없으면 `SILENT_DROP` 오류 | `validator.py` |
| 핵심 동선을 빠뜨림 | 필수 스모크는 코드가 항상 추가 | `builder.py` |
| 고른 TC로는 장애를 못 잡음 | 장애를 주입한 상태에서 실행해 실제로 실패하는지 확인 | `runner.py` |
| 최종 판단 | 리포트는 항상 "QA 담당자 승인 대기" 상태로 끝남 | `report.py` |

## Claude API 사용 방식

- 모델 `claude-opus-5-5`, `effort: high`
- **구조화 출력**(`output_config.format`, JSON Schema): 항상 형식이 맞는 JSON을 받음
- **프롬프트 캐싱:** Full TC는 장애마다 같으므로 system 블록에 캐시 지정 → 반복 호출 시 비용과 지연 감소
- **거절 시 자동 대체 모델**(`fallbacks: "default"`): 안전 분류기가 요청을 거절하면 서버가 다른 모델로 재시도
- 거절(`refusal`)이나 출력 잘림(`max_tokens`)은 명확한 오류로 처리
- 프롬프트: [`prompts/system_prompt.md`](prompts/system_prompt.md)

## 테스트

| 파일 | 내용 |
|---|---|
| `test_validator_and_builder.py` | 좋은/나쁜 응답 판정, 각 오류 규칙, 스모크 강제 포함, 원본 내용 유지, 스키마 제약 |
| `test_analyzer.py` | 가짜 HTTP로 Claude 요청 형식(모델, 구조화 출력, 대체 모델, 캐시) 확인, 거절·잘림 처리, 재생 파일 검증 |
| `test_end_to_end.py` | 문제 2 스텁에 장애를 주입해 전체 흐름 실행 |

## 한계와 확인하지 못한 것

- **실제 Claude API 호출은 아직 해 보지 않았습니다.** 작성 환경에 API 인증 정보가 없어, 요청 형식은 가짜 HTTP 전송 계층으로만 검증했습니다. `--live` 실행 결과는 다를 수 있습니다.
- `replays/`의 두 응답은 **직접 작성한 예시**입니다. 실제 모델 응답이 아닙니다. `--live --record`로 실제 응답을 저장해 바꿀 수 있습니다.
- Full TC(33개), 장애 INC-001은 과제용 샘플입니다. 실제 규모에서는 TC 메타데이터(도메인, 관련 서비스) 품질이 결과를 좌우합니다.
- 동적 검증은 자동화된 TC만 가능합니다. 수동 TC(UI)는 사람이 수행합니다.
- 장애 주입은 문제 2 스텁 서버에서 재현 가능한 장애(`cancel_no_restore`)로 한정됩니다.
