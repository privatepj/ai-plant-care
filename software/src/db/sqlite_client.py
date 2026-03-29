import os
import sqlite3
from pathlib import Path


def get_db_path() -> str:
    """
    Default DB path: software/data/plantcare.db
    Allow override via PLANTCARE_DB_PATH.
    """
    override = os.getenv("PLANTCARE_DB_PATH")
    if override:
        return override

    # software/src/db/sqlite_client.py -> software/src/db -> software/src -> software
    software_dir = Path(__file__).resolve().parents[2]
    data_dir = software_dir / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    return str(data_dir / "plantcare.db")


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn

