"""실패 증거 수집: 스크린샷 + 화면 계층(XML) + logcat.

CI 에서 실패했을 때 '그 순간 화면에 무엇이 떠 있었는지'를 재현 없이 확인하기 위함.
수집 자체가 실패해도 원래 테스트 실패를 가리지 않도록 예외를 삼킨다.
"""
from __future__ import annotations

import logging
import re
from datetime import datetime
from pathlib import Path

log = logging.getLogger(__name__)


def save_failure_artifacts(driver, base_dir: Path, test_name: str) -> Path:
    safe_name = re.sub(r"[^\w가-힣.-]+", "_", test_name)[:120]
    out = base_dir / f"{datetime.now():%Y%m%d-%H%M%S}_{safe_name}"
    out.mkdir(parents=True, exist_ok=True)

    collectors = {
        "screenshot.png": lambda p: driver.get_screenshot_as_file(str(p)),
        "page_source.xml": lambda p: p.write_text(driver.page_source, encoding="utf-8"),
        "logcat.txt": lambda p: p.write_text(
            "\n".join(e.get("message", "") for e in driver.get_log("logcat")), encoding="utf-8"),
    }
    for filename, collect in collectors.items():
        try:
            collect(out / filename)
        except Exception as exc:  # noqa: BLE001 - 증거 수집 실패가 테스트 결과를 덮으면 안 됨
            log.warning("증거 수집 실패(%s): %s", filename, exc)
    return out
