import os
from datetime import UTC, date, datetime
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")
FREE_HOST = os.getenv("SUCCESSPILOT_FREE") == "1"
DATA = Path(os.getenv("DATA_DIR", ROOT / ".runtime")).resolve()
DATA.mkdir(parents=True, exist_ok=True)
DB_URL = os.getenv("DATABASE_URL", "sqlite:///" + (DATA / "customers.db").as_posix())
if DB_URL.startswith(("postgres://", "postgresql://")):
    DB_URL = "postgresql+psycopg://" + DB_URL.split("://", 1)[1]


def today() -> date:
    value = os.getenv("REFERENCE_DATE")
    return date.fromisoformat(value) if value else datetime.now(UTC).date()


def now() -> datetime:
    return datetime.now(UTC)
