import os
import tempfile
import pytest
from fastapi.testclient import TestClient

_tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
os.environ["DB_PATH"] = _tmp.name

from app.main import app


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c