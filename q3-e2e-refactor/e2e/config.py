"""실행 환경 설정.

타임아웃과 접속 정보를 코드에 하드코딩하지 않고 환경변수로 조정한다.
(느린 CI 에뮬레이터 / 실기기 / 디바이스팜마다 값만 바꿔서 실행)
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _env_float(key: str, default: float) -> float:
    return float(os.getenv(key, default))


@dataclass(frozen=True)
class Timeouts:
    """대기 시간 등급. 단계마다 임의의 숫자를 쓰지 않고 의미 있는 등급으로만 사용한다."""
    SHORT: float = _env_float("E2E_TIMEOUT_SHORT", 3)      # 이미 떠 있어야 할 요소, 팝업 확인
    DEFAULT: float = _env_float("E2E_TIMEOUT_DEFAULT", 10)  # 일반 화면 전환
    LONG: float = _env_float("E2E_TIMEOUT_LONG", 30)        # 결제 → 주문 접수 등 서버 처리 대기
    POLL: float = _env_float("E2E_POLL_INTERVAL", 0.3)


TIMEOUTS = Timeouts()

APPIUM_SERVER_URL = os.getenv("APPIUM_SERVER_URL", "http://127.0.0.1:4723")
APP_PACKAGE = os.getenv("APP_PACKAGE", "com.example.delivery")       # 테스트 대상 앱 패키지
APP_ACTIVITY = os.getenv("APP_ACTIVITY", ".MainActivity")
DEEPLINK_SCHEME = os.getenv("DEEPLINK_SCHEME", "deliveryapp")
DEVICE_NAME = os.getenv("DEVICE_NAME", "Android Emulator")

TEST_API_BASE_URL = os.getenv("TEST_API_BASE_URL", "http://localhost:8080")  # 테스트 데이터 API
TEST_PAYMENT_METHOD_ID = os.getenv("TEST_PAYMENT_METHOD_ID", "sandbox-card")  # 실제 과금 없는 결제수단

ARTIFACT_DIR = Path(os.getenv("E2E_ARTIFACT_DIR", "artifacts"))


def rid(name: str) -> str:
    """resource-id 전체 이름. 예: rid("pay_button") -> "com.example.delivery:id/pay_button" """
    return f"{APP_PACKAGE}:id/{name}"
