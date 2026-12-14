"""Ephemeral loopback-only browser fixture. Discards its database on exit."""

import os
import secrets
import tempfile
from pathlib import Path


def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        os.environ.update(
            DATA_DIR=folder,
            DATABASE_URL="sqlite:///" + (Path(folder) / "browser.db").as_posix(),
            JWT_SECRET=secrets.token_hex(32),
            AI_MODE="mock",
            EMAIL_MODE="simulated",
            REFERENCE_DATE="2026-04-01",
        )
        from alembic import command
        from alembic.config import Config
        from backend.app.db import Session
        from scripts.create_user import create
        from scripts.seed_database import seed
        import uvicorn

        command.upgrade(Config("alembic.ini"), "head")
        with Session.begin() as db:
            seed(db)
        create("browser-fixture", "manager", "ephemeral-browser-passphrase")
        uvicorn.run("backend.app.main:app", host="127.0.0.1", port=8079)


if __name__ == "__main__":
    main()
