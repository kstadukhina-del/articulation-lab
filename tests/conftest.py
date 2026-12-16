import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


@pytest.fixture(autouse=True)
def isolated_data(tmp_path, monkeypatch):
    """Каждый тест работает со своей пустой базой и папкой записей."""
    monkeypatch.setenv("ARTLAB_DATA_DIR", str(tmp_path / "data"))
    yield tmp_path / "data"
