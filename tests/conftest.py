from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.database import Database
from backend.main import create_app


@pytest.fixture()
def client(tmp_path: Path):
    db_file = tmp_path / "test_agent.db"
    db = Database(db_file)
    app = create_app(db_instance=db)
    with TestClient(app) as tc:
        yield tc
