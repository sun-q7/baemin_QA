"""자동화된 TC 실행 + 동적 검증.

AI 가 고른 '수정 확인 TC' 가 정말 이 장애를 잡을 수 있는지 실행해서 확인한다.
  1) 장애 재현 실행: 문제 2 스텁 서버에 장애를 주입(=핫픽스 전 상태)하고 수정 확인 TC 실행
     → 적어도 하나는 '실패'해야 한다. 모두 통과하면 그 TC 들로는 장애를 검증할 수 없다는 뜻.
  2) 수정 후 실행: 장애 없는 서버(=핫픽스 후 상태)에서 계획의 자동화 TC 전체 실행 → 모두 통과해야 배포 가능.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

from .builder import HotfixPlan

DEFAULT_Q2_DIR = Path(__file__).resolve().parents[2] / "q2-bmart-stock"
_KEY_IN_NAME = re.compile(r"test_(tc\d+)_")


def run_automated(keys: list[str], q2_dir: Path = DEFAULT_Q2_DIR, fault: str | None = None) -> dict[str, str]:
    """문제 2 pytest 에서 지정한 TC 만 실행. 반환: {"tc11": "passed" | "failed"}"""
    if not keys:
        return {}
    with tempfile.TemporaryDirectory() as tmp:
        junit = Path(tmp) / "result.xml"
        env = {**os.environ, "STUB_FAULTS": fault or ""}
        cmd = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
               "-k", " or ".join(sorted(set(keys))), f"--junitxml={junit}"]
        proc = subprocess.run(cmd, cwd=q2_dir, env=env, capture_output=True, text=True, timeout=600)
        if not junit.exists():
            raise RuntimeError(f"pytest 실행 실패:\n{proc.stdout}\n{proc.stderr}")
        results: dict[str, str] = {}
        for case in ET.parse(junit).getroot().iter("testcase"):
            m = _KEY_IN_NAME.search(case.get("name", ""))
            if not m:
                continue
            failed = any(child.tag in ("failure", "error") for child in case)
            key = m.group(1)
            # 파라미터 테스트는 하나라도 실패하면 실패
            results[key] = "failed" if failed or results.get(key) == "failed" else "passed"
    return {k: results.get(k, "not_run") for k in keys}


@dataclass
class DynamicCheck:
    fault: str
    fix_results: dict[str, str]        # 장애 주입 상태에서 수정 확인 TC 결과 {tc_id: status}
    after_fix_results: dict[str, str]  # 장애 없는 상태에서 계획의 자동화 TC 결과 {tc_id: status}

    @property
    def detects_incident(self) -> bool:
        return any(s == "failed" for s in self.fix_results.values())

    @property
    def hotfix_passed(self) -> bool:
        return bool(self.after_fix_results) and all(s == "passed" for s in self.after_fix_results.values())


def dynamic_check(plan: HotfixPlan, fault: str, q2_dir: Path = DEFAULT_Q2_DIR) -> DynamicCheck:
    fix_items = [i for i in plan.auto_items if i.category == "fix_verification"]
    key_to_id = {i.tc.automated_key: i.tc.id for i in plan.auto_items}

    with_fault = run_automated([i.tc.automated_key for i in fix_items], q2_dir, fault=fault)
    after_fix = run_automated([i.tc.automated_key for i in plan.auto_items], q2_dir, fault=None)

    return DynamicCheck(
        fault=fault,
        fix_results={key_to_id[k]: v for k, v in with_fault.items()},
        after_fix_results={key_to_id[k]: v for k, v in after_fix.items()},
    )
