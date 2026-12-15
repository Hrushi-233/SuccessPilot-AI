from datetime import UTC, date, datetime
from sqlalchemy.types import TypeDecorator

from sqlalchemy import (
    JSON,
    Date,
    DateTime,
    ForeignKey,
    String,
    UniqueConstraint,
    create_engine,
    event,
)
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    mapped_column,
    relationship,
    sessionmaker,
)

from .config import DB_URL, now

engine = create_engine(DB_URL, pool_pre_ping=True, hide_parameters=True)
if DB_URL.startswith("sqlite"):

    @event.listens_for(engine, "connect")
    def configure_sqlite(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA busy_timeout=10000")


Session = sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


class UTCDateTime(TypeDecorator):
    """SQLite drops timezone offsets; normalize all reads to aware UTC values."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("An aware UTC timestamp is required")
        return value.astimezone(UTC)

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        return (
            value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
        )


class Record(Base):
    __abstract__ = True
    id: Mapped[int] = mapped_column(primary_key=True)
    created: Mapped[datetime] = mapped_column(UTCDateTime(), default=now)


class User(Record):
    __tablename__ = "users"
    name: Mapped[str] = mapped_column(unique=True)
    password: Mapped[str]
    role: Mapped[str]
    session_version: Mapped[int] = mapped_column(default=0)


class Customer(Record):
    __tablename__ = "customers"
    subscription: Mapped["Subscription"] = relationship(viewonly=True)
    readings: Mapped[list["Usage"]] = relationship(viewonly=True, order_by="Usage.id")
    contacts: Mapped[list["Interaction"]] = relationship(
        viewonly=True, order_by="Interaction.id"
    )
    issues: Mapped[list["Ticket"]] = relationship(viewonly=True, order_by="Ticket.id")
    name: Mapped[str] = mapped_column(unique=True)
    industry: Mapped[str]
    contact: Mapped[str]
    csm: Mapped[str]
    synthetic: Mapped[bool] = mapped_column(default=False)


def customer_key():
    return mapped_column(ForeignKey("customers.id"), index=True)


class Subscription(Record):
    __tablename__ = "subscriptions"
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), unique=True)
    plan: Mapped[str]
    value: Mapped[int]
    renewal: Mapped[date] = mapped_column(Date)


class Usage(Record):
    __tablename__ = "usage_metrics"
    customer_id: Mapped[int] = customer_key()
    day: Mapped[date]
    events: Mapped[int]
    active_users: Mapped[int]


class Ticket(Record):
    __tablename__ = "support_tickets"
    customer_id: Mapped[int] = customer_key()
    title: Mapped[str]
    status: Mapped[str]


class Interaction(Record):
    __tablename__ = "interactions"
    customer_id: Mapped[int] = customer_key()
    day: Mapped[date]
    note: Mapped[str]


class Assessment(Record):
    __tablename__ = "risk_assessments"
    customer_id: Mapped[int] = customer_key()
    result: Mapped[dict] = mapped_column(JSON)


class Workflow(Record):
    __tablename__ = "workflows"
    thread: Mapped[str] = mapped_column(String(64), unique=True)
    owner: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    status: Mapped[str]
    mode: Mapped[str]
    result: Mapped[dict | None] = mapped_column(JSON)


class Draft(Record):
    __tablename__ = "outreach_drafts"
    thread: Mapped[str] = mapped_column(ForeignKey("workflows.thread"), unique=True)
    customer_id: Mapped[int] = customer_key()
    subject: Mapped[str]
    body: Mapped[str]
    version: Mapped[int] = mapped_column(default=1)
    state: Mapped[str]
    provider_id: Mapped[str | None]


class Approval(Record):
    __tablename__ = "approvals"
    __table_args__ = (UniqueConstraint("draft_id", "version"),)
    draft_id: Mapped[int] = mapped_column(ForeignKey("outreach_drafts.id"))
    version: Mapped[int]
    decision: Mapped[str]
    reviewer: Mapped[int | None] = mapped_column(ForeignKey("users.id"))


class Audit(Record):
    __tablename__ = "audit_logs"
    actor: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    thread: Mapped[str | None] = mapped_column(index=True)
    event: Mapped[str]
    request_id: Mapped[str | None]


class Trace(Record):
    __tablename__ = "agent_traces"
    thread: Mapped[str] = mapped_column(ForeignKey("workflows.thread"), index=True)
    name: Mapped[str]
    status: Mapped[str]
    ms: Mapped[float]
    details: Mapped[dict] = mapped_column(JSON, default=dict)


class Evaluation(Record):
    __tablename__ = "evaluations"
    owner: Mapped[int] = mapped_column(ForeignKey("users.id"))
    report: Mapped[dict] = mapped_column(JSON)


class Feedback(Record):
    __tablename__ = "feedback"
    owner: Mapped[int] = mapped_column(ForeignKey("users.id"))
    category: Mapped[str]
    message: Mapped[str]
