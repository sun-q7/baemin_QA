# 문제 3. E2E 자동화 코드 리팩토링 (Python + Appium UiAutomator2)

- 원본 코드: [`original/OrderFlowTest.kt`](original/OrderFlowTest.kt)
- **문제점 분석, 리팩토링 요약, Flaky 추적 순서:** [`../docs/q3-review.md`](../docs/q3-review.md)

원본은 Kotlin + UIAutomator이지만, 과제 전체를 Python으로 통일하기 위해 **같은 UIAutomator 엔진을 Appium(UiAutomator2 드라이버)으로 호출하는 Python 코드**로 옮겼습니다. 설계(Page Object, 대기 전략, 검증 강화)는 언어와 무관하게 그대로 Kotlin에 적용할 수 있습니다.

## 실행 방법

```bash
cd q3-e2e-refactor
pip install -r requirements.txt
pytest                 # 프레임워크 단위 테스트 10개 실행, E2E는 skip (기기 불필요)
```

실제 기기에서 E2E를 실행하려면 Appium 서버, 에뮬레이터 또는 실기기, 테스트 데이터 API가 필요합니다.
```bash
RUN_E2E=1 APPIUM_SERVER_URL=http://127.0.0.1:4723 APP_PACKAGE=<패키지명> TEST_API_BASE_URL=<테스트 API> pytest -m e2e
```

## 구조

```
q3-e2e-refactor/
├── e2e/                        # E2E 프레임워크
│   ├── config.py               # 타임아웃 등급(SHORT/DEFAULT/LONG), 접속 정보 → 환경변수로 조정
│   ├── locator.py              # 셀렉터: resource-id > accessibility id > 정확한 텍스트. textContains 금지
│   ├── waits.py                # 조건 기반 대기. 시간 초과 시 원인이 담긴 예외(ElementWaitTimeout)
│   ├── popups.py               # 방해 팝업 일괄 처리 (대기 실패 직전 자동 정리 후 재시도)
│   ├── driver.py               # 드라이버 생성 (앱 초기화, 권한 자동 허용, 애니메이션 off), 딥링크
│   ├── artifacts.py            # 실패 시 스크린샷 / page source / logcat 저장
│   ├── test_data_api.py        # 테스트 데이터 준비, 정리, 서버 교차 검증 API
│   ├── soft_assert.py          # 여러 항목을 한 번에 검증하고 틀린 것을 모아 보고
│   └── pages/                  # Page Object
│       ├── base_page.py        # ANCHOR 요소로 화면 도착 자동 검증
│       ├── shop_page.py → menu_detail_page.py → cart_page.py → payment_page.py → order_status_page.py
└── tests/
    ├── conftest.py             # 사전 조건(로그인, 장바구니 비우기, 테스트 가게) / 후처리(주문 취소, 증거 저장)
    ├── test_order_flow.py      # 리팩토링된 주문 플로우 E2E
    └── unit/test_framework.py  # 프레임워크 단위 테스트 (가짜 드라이버, 기기 불필요)
```

## 원본과 리팩토링 코드 비교

```kotlin
// 원본
val payBtn = device.wait(Until.findObject(By.textContains("결제")), 3000)
payBtn.click()
Thread.sleep(5000)
val statusText = device.wait(Until.findObject(By.textContains("접수 대기")), 3000)
Assert.assertNotNull(statusText)
```

```python
# 리팩토링
status_page = payment.pay()                        # 결제하기 버튼(id)을 한 번만 누르고, 주문 현황 화면 도착까지 조건 대기
order_no = status_page.order_number()
created_orders.append(order_no)                    # 실패해도 정리되도록 즉시 등록
status_page.wait_for_status(OrderStatus.WAITING)   # '이번 주문 상태 라벨'이 '접수 대기'가 될 때까지
summary = status_page.summary()                    # 상태, 가게, 메뉴, 수량, 금액 소프트 검증
server_order = test_api.get_order(order_no)        # 서버 데이터와 교차 검증
```

## 프레임워크 단위 테스트

기기 없이 검증할 수 있는 부분은 가짜 드라이버로 테스트했습니다.

| 검증 내용 | 대응하는 원본 문제 |
|---|---|
| 요소가 늦게 나타나도 나타나는 **즉시** 반환한다 (고정 sleep 없음) | S2 |
| 못 찾으면 NPE가 아니라 **"결제하기 버튼(pay_button)을 0.5s 기다림"** 메시지로 실패한다 | S1 |
| 비활성 버튼은 활성화될 때까지 기다린다 | S4 |
| 상태 텍스트가 기대값이 될 때까지 기다리고, 실패 시 **마지막으로 본 값**을 알려준다 | R4 |
| 방해 팝업이 가리고 있으면 닫고 재시도한 뒤 무엇을 닫았는지 기록한다 | S5 |
| 셀렉터가 부분 일치(textContains)를 쓰지 않는다 | R1~R3 |
| 소프트 검증이 틀린 항목을 모두 모아 보고한다 | R5 |

## 개발팀에 요청할 테스트 용이성(Testability) 항목

E2E 안정성은 테스트 코드만으로 완성되지 않습니다. 이 코드는 아래 항목을 전제로 하며, 실제 도입 시 개발팀과 합의가 필요합니다.
1. 주요 요소에 **고정 resource-id** 부여 (문구가 바뀌어도 id는 유지)
2. 반복되는 리스트 셀(메뉴, 결제수단)에 **고유 contentDescription** 부여 (예: `menu_{menuId}`)
3. 테스트 빌드에서 **딥링크 진입**(가게 상세, 테스트 로그인) 허용
4. 테스트 환경 전용 **데이터 API**(가게, 계정 생성, 주문 조회와 취소)와 **샌드박스 결제수단**
5. 로딩 상태를 나타내는 공통 인디케이터 id
