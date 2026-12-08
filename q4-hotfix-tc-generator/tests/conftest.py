import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from hotfix_tc.models import AIResult, FullTcSuite  # noqa: E402


@pytest.fixture(scope="session")
def suite() -> FullTcSuite:
    return FullTcSuite.load(ROOT / "data" / "full_tc.json")


@pytest.fixture(scope="session")
def incident() -> dict:
    return json.loads((ROOT / "data" / "incidents" / "INC-001.json").read_text(encoding="utf-8"))


def _load_result(name: str) -> dict:
    return json.loads((ROOT / "replays" / name).read_text(encoding="utf-8"))["result"]


@pytest.fixture
def good_raw() -> dict:
    return _load_result("INC-001.good.json")


@pytest.fixture
def good(good_raw) -> AIResult:
    return AIResult.model_validate(good_raw)


@pytest.fixture
def bad() -> AIResult:
    return AIResult.model_validate(_load_result("INC-001.bad.json"))
