from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

os.environ["APP_ENV"] = "development"
os.environ["ENABLE_DEV_CONTROLS"] = "true"
os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/pytest.db"

import pytest
from fastapi.testclient import TestClient

from app.db import Base, engine
from app.main import app
from app.seed import seed


@pytest.fixture()
def client():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    seed()
    with TestClient(app) as c:
        yield c
