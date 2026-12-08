# 문제 2. B마트 재고 API 테스트 자동화

## 실행 방법

```bash
cd q2-bmart-stock
pip install -r requirements.txt
pytest                      # 전체 (38개, 약 3초)
pytest -m concurrency       # 동시성 테스트만
```

- 스텁 서버는 테스트 시작 시 자동으로 기동됩니다. 별도로 서버를 띄울 필요가 없습니다.
- 스텁 서버만 따로 띄워 보고 싶다면 `uvicorn stub_server.app:app --port 8000` → `http://localhost:8000/docs`

- API 명세와 TC 목록: [`../docs/q2-api-spec.md`](../docs/q2-api-spec.md)

## 왜 Mock 라이브러리 대신 직접 만든 스텁 서버인가

`responses`나 기본 WireMock 스텁은 **미리 정해 둔 응답을 그대로 돌려줄 뿐**입니다.
"재고 1개에 2건 동시 요청 → 1건 성공 / 1건 품절"을 이런 Mock으로 테스트하면, 결국 내가 넣어 둔 응답을 내가 확인하는 셈이 되어 아무것도 검증하지 못합니다.

그래서 스텁 서버를 다음과 같이 직접 만들었습니다.
- **재고와 주문 상태를 실제로 보관합니다.**
- **상품 단위 락으로 동시 요청을 직렬화합니다.**
- 요청을 실제 HTTP로 병렬 처리합니다. 동기 핸들러가 스레드풀에서 실행됩니다.
- 테스트 전용 엔드포인트(`/__test/*`)로 데이터 준비, 락 on/off, 결제 처리 지연을 주입할 수 있습니다.

## 디렉토리 구조

```
q2-bmart-stock/
├── stub_server/app.py          # 상태를 가진 스텁 서버 (FastAPI)
└── tests/
    ├── conftest.py             # fixture: 서버 기동, 상태 초기화, 상품 팩토리
    ├── helpers/
    │   ├── api_client.py       # 엔드포인트별 API 래퍼 (StockApi, OrderApi, ...)
    │   ├── assertions.py       # 도메인 검증 헬퍼 (assert_stock, assert_single_winner, ...)
    │   └── concurrency.py      # 병렬 실행기 (동시 출발 / 간격 출발)
    ├── test_stock_and_order.py # TC-01~07  조회 · 장바구니 · 주문
    ├── test_sold_out_and_cancel.py # TC-08~14  품절 전환 · 취소 복구
    ├── test_admin_stock.py     # TC-15~19  운영자 수정
    └── test_concurrency.py     # TC-20~24  동시성
```

## 테스트 코드 구조 설계

> ✏️ 이 절은 초안입니다. 본인의 말로 다시 써 주세요.

### 1. Fixture: 테스트 독립성 확보
| fixture | scope | 역할 |
|---|---|---|
| `base_url` | session | 빈 포트에 스텁 서버를 1회 기동합니다. `BASE_URL` 환경변수가 있으면 그 서버를 대상으로 실행합니다. |
| `clean_state` | function, autouse | 매 테스트 전에 데이터와 설정을 초기화합니다. 실행 순서와 무관하게 결과가 같아야 하기 때문입니다. |
| `product` | function | `product(quantity=1)`처럼 원하는 재고의 상품을 만듭니다. ID는 UUID로 매번 고유하게 붙입니다. |
| `slow_payment` | function | 동시성 테스트용으로 결제 처리 지연 50ms를 주입합니다. |

### 2. 데이터 준비
- 테스트 데이터는 **각 테스트 안에서 필요한 만큼만** 만듭니다. 공유 데이터에 의존하지 않습니다.
- 테스트 본문은 Given / When / Then 순서로 작성해서, 테스트 하나만 읽어도 어떤 상황인지 알 수 있게 했습니다.

### 3. API 클라이언트 래퍼
- URL과 HTTP 세부사항은 `api_client.py`에만 둡니다. 명세가 바뀌면 이 파일 하나만 고치면 됩니다.
- 명세를 벗어난 요청(필드 누락, 타입 오류)은 `create_raw()`로 분리해서, 일부러 잘못 보내는 요청임을 드러냈습니다.

### 4. 검증 헬퍼
- `assert_stock()`: 응답 값만 믿지 않고 **서버를 다시 조회해 최종 상태를 검증**합니다.
- `assert_single_winner()`: 동시성 결과 검증 로직을 한곳에 모아 TC-20과 TC-24가 같은 로직을 씁니다.
- 실패 메시지에는 항상 "기대값 / 실제값 / 응답 body"를 넣어 CI 로그만 보고도 원인을 알 수 있게 했습니다.

### 5. 동시성 테스트 설계
| 기법 | 이유 |
|---|---|
| `threading.Barrier`로 동시 출발 | 스레드 생성 시점 차이 때문에 요청이 사실상 순차 실행되는 것을 막습니다. |
| 서버에 처리 지연 50ms 주입 | 재고 확인 ~ 차감 구간을 넓혀, 락이 없으면 **항상** 레이스가 나도록 만듭니다. 그래서 테스트 통과가 우연이 아니게 됩니다. |
| 10회 반복 (parametrize) | 동시성 버그는 확률적이므로 1회 통과로는 안심할 수 없습니다. |
| `run_staggered(interval_ms=30)` | 문제의 "수십 ms 간격으로 도달" 조건을 그대로 재현합니다. |
| TC-24: 락을 끈 서버로 검증 | **테스트를 테스트합니다.** 검증 로직이 실제 초과 판매를 잡아내는지 확인합니다. |

## 테스트 검증력 확인 결과 (뮤테이션 테스트)

스텁 서버의 락을 기본값 OFF로 바꿔 "동시성 버그가 있는 서버"를 만든 뒤 동시성 테스트를 실행했습니다.

```
pytest -m concurrency
→ 13 failed, 1 passed   (TC-20 x10, TC-21, TC-22, TC-23 실패 / TC-24는 원래 락 OFF 시나리오라 통과)
```

락을 정상으로 되돌린 뒤 전체 스위트를 5회 반복 실행해 5회 모두 38개가 통과했습니다. flaky한 테스트는 없었습니다.

## 장애 주입 (문제 4 연계)

`STUB_FAULTS=cancel_no_restore pytest` 로 "주문 취소 시 재고가 복구되지 않는" 장애를 스텁 서버에 주입할 수 있습니다.
이때 TC-11, 12, 13, 23이 실패합니다. 문제 4 도구는 이 기능으로 AI가 고른 핫픽스 TC가 실제로 장애를 잡는지 검증합니다.

## 한계 및 확장 방향
- 스텁은 단일 프로세스 메모리 락입니다. 실제 서비스는 여러 서버 인스턴스에 DB를 쓰므로 DB 락(`SELECT ... FOR UPDATE`), 조건부 UPDATE(`WHERE quantity >= ?`), Redis 분산 락 등으로 보장해야 합니다. 테스트 코드는 `BASE_URL`만 바꾸면 그대로 재사용할 수 있습니다.
- 결제 재시도로 인한 중복 주문을 막는 멱등성 키(`Idempotency-Key`) 테스트는 다음 확장 후보입니다.
- "다른 탭에 즉시 반영"은 API 레벨(캐시 없는 최신 값)까지만 검증했습니다. 푸시나 WebSocket 반영은 UI/E2E 레이어의 몫입니다.
