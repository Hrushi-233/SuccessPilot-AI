"""Initialize a dedicated free-host PostgreSQL database once, without a remote shell."""

import os
from alembic import command
from alembic.config import Config
from sqlalchemy import select
from backend.app.auth import secret
from backend.app.config import DB_URL
from backend.app.db import Customer, Session, User
from scripts.create_user import create
from scripts.seed_database import seed


def initialize():
    with Session.begin() as db:
        if db.scalar(select(User.id).limit(1)) is not None:
            return
        name = os.getenv("FIRST_MANAGER_NAME", "").strip()
        password = os.getenv("FIRST_MANAGER_PASSWORD", "")
        if not name or len(name) > 120 or not 12 <= len(password.encode()) <= 72:
            raise RuntimeError(
                "Set FIRST_MANAGER_NAME and a 12–72 byte FIRST_MANAGER_PASSWORD"
            )
        if db.scalar(select(Customer.id).limit(1)) is None:
            seed(db)
    create(name, "manager", password)


if __name__ == "__main__":
    if not DB_URL.startswith("postgresql+psycopg://"):
        raise RuntimeError("Set DATABASE_URL to a dedicated PostgreSQL connection")
    secret()
    command.upgrade(Config("alembic.ini"), "head")
    initialize()
