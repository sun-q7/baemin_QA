# 문제 2. B마트 재고 API 명세 (초안) & 테스트 케이스 목록

> 🔶 표시는 **지원자가 직접 확정해야 하는 정책 결정**입니다. 현재는 초안 값으로 구현되어 있습니다.

## 1. 도메인 모델

| 필드 | 타입 | 설명 |
|---|---|---|
| `productId` | string | 상품 ID |
| `quantity` | int (≥ 0) | 현재 판매 가능 재고 |
| `status` | `ON_SALE` \| `SOLD_OUT` | `quantity == 0` 이면 `SOLD_OUT` |
| `version` | int | 재고가 바뀔 때마다 1 증가 (운영자 수정 충돌 감지용) |

주문 상태: `PAID`(결제 완료, 재고 차감됨) → `CANCELED`(취소, 재고 복구됨)

## 2. 공개 API

### `GET /v1/products/{productId}/stock` — 재고 조회
| 상황 | 코드 | 바디 |
|---|---|---|
| 정상 | 200 | `{productId, quantity, status, version}` |
| 상품 없음 | 404 | `{code: "PRODUCT_NOT_FOUND"}` |

- 캐시 없이 항상 최신 값 반환 → "다른 탭에서 조회 중인 고객에게도 즉시 반영" 요구를 API 레벨에서 보장

### `POST /v1/orders` — 주문 생성(결제 완료 = 재고 차감)
요청: `{ "customerId": "c-1", "productId": "p-1", "quantity": 1 }`

| 상황 | 코드 | 바디 |
|---|---|---|
| 정상 | 201 | `{orderId, customerId, productId, quantity, status: "PAID"}` |
| 수량 ≤ 0, 필드 누락/타입 오류 | 400 | `{code: "INVALID_REQUEST"}` |
| 상품 없음 | 404 | `{code: "PRODUCT_NOT_FOUND"}` |
| 재고 부족 / 품절 | 409 | `{code: "SOLD_OUT"}` |

- 🔶 **재고보다 많은 수량 주문 시 부분 차감 없이 전체 거절(409)** — 부분 주문은 허용하지 않음
- 동일 상품에 대한 동시 주문은 **상품 단위 락**으로 직렬화 → 먼저 락을 잡은 요청이 성공(선착순), 이후 요청은 `SOLD_OUT`

### `POST /v1/orders/{orderId}/cancel` — 주문 취소(재고 복구)
| 상황 | 코드 | 바디 |
|---|---|---|
| 정상 | 200 | `{orderId, status: "CANCELED"}` |
| 주문 없음 | 404 | `{code: "ORDER_NOT_FOUND"}` |
| 이미 취소됨 | 409 | `{code: "ALREADY_CANCELED"}` (재고 재복구 없음) |

### `POST /v1/carts/{customerId}/items` — 장바구니 담기 (규칙표 1행 검증용)
요청: `{ "productId": "p-1", "quantity": 1 }` → 200, 재고 변동 없음. 응답에 현재 재고 정보를 포함.

## 3. 운영자 API

### `PUT /admin/v1/products/{productId}/stock` — 재고 수동 수정
요청: `{ "quantity": 10, "expectedVersion": 3 }` (`expectedVersion` 은 선택)

| 상황 | 코드 |
|---|---|
| 정상 | 200, 수정된 재고 |
| 음수 수량 | 400 `INVALID_REQUEST` |
| `expectedVersion` 불일치 (그 사이 주문 등으로 재고가 바뀜) | 409 `VERSION_CONFLICT` |

- 🔶 **수정 중 주문 발생 시 처리 순서 정책(초안)**
  1. 운영자 수정과 주문은 **같은 상품 락**으로 직렬화된다 → 중간 상태가 섞이지 않음.
  2. 운영자 수정은 **절대값 덮어쓰기**다.
  3. 운영자가 화면에서 본 재고(version) 이후에 주문이 들어와 값이 바뀌었다면, `expectedVersion` 으로 감지해 **409로 거절 → 운영자가 최신 값을 보고 다시 입력**한다. (주문을 덮어써서 초과 판매가 생기는 것을 방지)

## 4. 테스트 전용 API (스텁 서버에만 존재)
| API | 용도 |
|---|---|
| `POST /__test/reset` | 모든 상품/주문 초기화 |
| `POST /__test/products` `{productId, quantity}` | 테스트 데이터 준비 |
| `POST /__test/config` `{lockEnabled, processingDelayMs}` | 락 on/off, 결제 처리 지연 주입 (동시성 재현용) |

---

## 5. 테스트 케이스 목록

| ID | 분류 | 시나리오 | 기대 결과 |
|---|---|---|---|
| TC-01 | 조회 | 재고 5개 상품 조회 | 200, quantity=5, ON_SALE |
| TC-02 | 조회 | 존재하지 않는 상품 조회 | 404 PRODUCT_NOT_FOUND |
| TC-03 | 장바구니 | 장바구니에 담기 | 재고 변동 없음 |
| TC-04 | 주문 | 재고 5개에 2개 주문 | 201 PAID, 재고 3 |
| TC-05 | 주문 | 재고 2개에 3개 주문 | 409 SOLD_OUT, 재고 2 유지 |
| TC-06 | 주문 | 수량 0 / 음수 / 문자열 / 누락 | 400, 재고 유지 |
| TC-07 | 주문 | 존재하지 않는 상품 주문 | 404 |
| TC-08 | 품절 | 마지막 1개 주문 | 재고 0, SOLD_OUT 전환 |
| TC-09 | 품절 | 품절 상품 주문 | 409 SOLD_OUT, 재고 음수 안 됨 |
| TC-10 | 품절 | 품절 전환 즉시 다른 고객 조회에 반영 | 별도 세션 조회에서도 SOLD_OUT |
| TC-11 | 복구 | 주문 취소 | 200 CANCELED, 재고 원복 |
| TC-12 | 복구 | 품절 상태에서 취소 | ON_SALE 복귀, 다른 고객 즉시 구매 성공 |
| TC-13 | 복구 | 같은 주문 2회 취소 | 2번째 409, 재고 **한 번만** 복구 |
| TC-14 | 복구 | 존재하지 않는 주문 취소 | 404 |
| TC-15 | 운영자 | 재고 수동 수정 즉시 반영 | 조회 값 = 입력 값 |
| TC-16 | 운영자 | 재고 0으로 수정 | SOLD_OUT, 주문 409 |
| TC-17 | 운영자 | 품절 상품 재고 입고 | ON_SALE, 주문 성공 |
| TC-18 | 운영자 | 조회 후 주문 발생 → 이전 version 으로 수정 | 409 VERSION_CONFLICT, 재고 유지 |
| TC-19 | 운영자 | 음수 재고 입력 | 400 |
| **TC-20** | **동시성** | 재고 1개, 2건 **동시** 출발 (Barrier) × 반복 | 성공 1 / SOLD_OUT 1, 재고 0 |
| **TC-21** | **동시성** | 재고 1개, 2건 **30ms 간격** 도착 | 먼저 온 A 성공, B SOLD_OUT |
| TC-22 | 동시성 | 재고 N개, 요청 M건(M>N) | 성공 정확히 N, 재고 0, 음수 없음 |
| TC-23 | 동시성 | 주문과 취소가 동시에 섞여도 재고 합계 정합성 | 최종 재고 = 초기 - 성공 + 취소 |
| TC-24 | 검증력 | **락을 끈 서버**에서 TC-20 검증 로직 실행 | 검증이 실패해야 함 (초과 판매 탐지) |
