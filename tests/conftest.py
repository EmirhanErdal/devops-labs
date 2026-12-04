import shutil
from pathlib import Path

import pytest

from app import create_app

SAMPLE = Path(__file__).resolve().parents[1] / "data" / "users.csv"


@pytest.fixture
def client(tmp_path):
    data = tmp_path / "users.csv"
    shutil.copy(SAMPLE, data)
    app = create_app(str(data))
    app.testing = True
    return app.test_client()
