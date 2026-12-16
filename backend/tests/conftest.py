from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def database(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Every test gets its own database and mailbox folder, never the demo's."""
    path = tmp_path / "ops.db"
    monkeypatch.setenv("DB_PATH", str(path))
    monkeypatch.setenv("INBOX_DIR", str(tmp_path / "inbox"))
    return path
