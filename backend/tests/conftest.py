from __future__ import annotations

from pathlib import Path
import sys

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.logging_store import logging_store
from app.main import app
from app.state_store import state_store


@pytest.fixture(autouse=True)
def reset_runtime_state():
    state_store.reset()
    logging_store.reset()
    yield
    state_store.reset()
    logging_store.reset()


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)
