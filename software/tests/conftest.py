import os
import sys
import sqlite3
import pytest


# IMPORTANT: must set token BEFORE importing src.main (main reads env at import time)
os.environ.setdefault("OPENCLAW_TASK_TOKEN", "test-openclaw-token")

# Ensure imports work regardless of pytest working directory.
# - `from src.*` requires `.../software` on sys.path
# - `from db.*` and `from models.*` require `.../software/src` on sys.path
_TEST_DIR = os.path.dirname(os.path.abspath(__file__))  # .../software/tests
_SOFTWARE_DIR = os.path.abspath(os.path.join(_TEST_DIR, ".."))  # .../software
_SRC_DIR = os.path.abspath(os.path.join(_SOFTWARE_DIR, "src"))  # .../software/src
for _p in (_SOFTWARE_DIR, _SRC_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)


def _get_db_path():
    # Reuse the project's DB location logic
    from src.db.sqlite_client import get_db_path

    return get_db_path()


def _clear_tables():
    db_path = _get_db_path()
    conn = sqlite3.connect(db_path)
    try:
        conn.execute("DELETE FROM sensor_data;")
        conn.execute("DELETE FROM growth_snapshots;")
        conn.execute("DELETE FROM alerts;")
        conn.execute("DELETE FROM action_logs;")
        conn.execute("DELETE FROM task_runs;")
        conn.execute("DELETE FROM cooldown_state;")
        conn.commit()
    finally:
        conn.close()


@pytest.fixture(scope="session")
def openclaw_token() -> str:
    return os.environ["OPENCLAW_TASK_TOKEN"]


@pytest.fixture(scope="function", autouse=True)
def clean_db_each_test():
    _clear_tables()
    yield


@pytest.fixture(scope="session")
def client():
    from fastapi.testclient import TestClient

    from src.main import app

    return TestClient(app)

