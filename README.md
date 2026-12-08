# 우아한형제들 QA 자동화 과제

| 문제 | 내용 | 위치 | 상태 |
|---|---|---|---|
| 1 | 테스트 자동화 전략 설계 | `docs/q1-strategy.md` | ⬜ 작성 예정 |
| 2 | B마트 재고 API 테스트 자동화 | [`q2-bmart-stock/`](q2-bmart-stock/README.md) | ✅ 구현 완료 (38 tests) |
| 3 | E2E 코드 리뷰 및 리팩토링 | [`docs/q3-review.md`](docs/q3-review.md), [`q3-e2e-refactor/`](q3-e2e-refactor/README.md) | ✅ 코드 완료 (단위 10 + E2E 1) / 리뷰 문서 다듬기 필요 |
| 4 | AI 활용 QA 도구 제안: 장애 대응 핫픽스 TC 생성기 | [`docs/q4-design.md`](docs/q4-design.md), [`q4-hotfix-tc-generator/`](q4-hotfix-tc-generator/README.md) | ✅ 프로토타입 완료 (15 tests) / 설계 문서 ✏️ 절 작성 필요 |

- 언어: Python 3.12+
- 주요 도구: pytest, FastAPI(스텁 서버), requests, Appium(UiAutomator2), Claude API(Anthropic SDK), GitHub Actions

## 빠른 실행

```bash
cd q2-bmart-stock && pip install -r requirements.txt && pytest
cd ../q3-e2e-refactor && pip install -r requirements.txt && pytest
cd ../q4-hotfix-tc-generator && pip install -r requirements.txt && pytest
```

## AI 도구 활용 내역

> ✏️ 실제 작업 과정에 맞게 계속 갱신하세요. 무엇을 AI에 맡겼고 **무엇을 직접 판단하거나 수정했는지**를 구분해 적는 것이 핵심입니다.

| 문제 | 사용 도구 | AI가 한 일 | 내가 판단하거나 수정한 일 |
|---|---|---|---|
| 2 | Claude Code | API 명세 초안, TC 목록 초안, 스텁 서버, fixture, 헬퍼, 테스트 코드 작성, 뮤테이션 검증 실행, CI 설정 | (예: 운영자 수정 충돌 정책을 version 기반으로 확정, TC 추가/삭제, 처리 지연 50ms 값의 근거 검토 ...) |
| 1 | | | |
| 3 | Claude Code | 원본 코드 문제점 분석 초안, Page Object 리팩토링 코드, 프레임워크 단위 테스트, Flaky 추적 순서 초안 작성 | (예: 문제점 목록 검토 및 추가, 직접 경험한 flaky 사례 반영 ...) |
| 4 | Claude Code | 아이디어 보완 의견, 프로토타입 코드(분석기, 검증기, 실행기, 리포트), 프롬프트 초안, 샘플 Full TC와 장애 시나리오, 재생용 예시 응답, 테스트, 설계 문서 초안 작성 | (예: 아이디어 제안과 방향 결정, 문제 정의 작성, 필수 스모크 범위 결정 ...) |
