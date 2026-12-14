"""Initial schema. Frozen DDL is generated from the initial table definitions below."""

from alembic import op
import sqlalchemy as sa

revision = "0001"
down_revision = None


def upgrade():
    for name, fields in TABLES:
        op.create_table(
            name,
            sa.Column("id", sa.Integer, primary_key=True),
            sa.Column("created", sa.DateTime(timezone=True), nullable=False),
            *fields,
        )


def downgrade():
    for name, _ in reversed(TABLES):
        op.drop_table(name)


def col(name, kind=sa.String, *, fk=None, unique=False, optional=False, index=False):
    args = [sa.ForeignKey(fk)] if fk else []
    return sa.Column(name, kind, *args, unique=unique, nullable=optional, index=index)


def cid(unique=False):
    return col("customer_id", sa.Integer, fk="customers.id", index=True, unique=unique)


def owner(name="owner", optional=False):
    return col(name, sa.Integer, fk="users.id", optional=optional, index=True)


TABLES = [
    (
        "users",
        [
            col("name", unique=True),
            col("password"),
            col("role"),
            col("session_version", sa.Integer),
        ],
    ),
    (
        "customers",
        [
            col("name", unique=True),
            col("industry"),
            col("contact"),
            col("csm"),
            col("synthetic", sa.Boolean),
        ],
    ),
    (
        "subscriptions",
        [cid(True), col("plan"), col("value", sa.Integer), col("renewal", sa.Date)],
    ),
    (
        "usage_metrics",
        [
            cid(),
            col("day", sa.Date),
            col("events", sa.Integer),
            col("active_users", sa.Integer),
        ],
    ),
    ("support_tickets", [cid(), col("title"), col("status")]),
    ("interactions", [cid(), col("day", sa.Date), col("note")]),
    ("risk_assessments", [cid(), col("result", sa.JSON)]),
    (
        "workflows",
        [
            col("thread", sa.String(64), unique=True),
            owner(),
            col("status"),
            col("mode"),
            col("result", sa.JSON, optional=True),
        ],
    ),
    (
        "outreach_drafts",
        [
            col("thread", sa.String(64), fk="workflows.thread", unique=True),
            cid(),
            col("subject"),
            col("body"),
            col("version", sa.Integer),
            col("state"),
            col("provider_id", optional=True),
        ],
    ),
    (
        "approvals",
        [
            col("draft_id", sa.Integer, fk="outreach_drafts.id"),
            col("version", sa.Integer),
            col("decision"),
            owner("reviewer", True),
            sa.UniqueConstraint("draft_id", "version"),
        ],
    ),
    (
        "audit_logs",
        [
            owner("actor", True),
            col("thread", optional=True, index=True),
            col("event"),
            col("request_id", optional=True),
        ],
    ),
    (
        "agent_traces",
        [
            col("thread", sa.String(64), fk="workflows.thread", index=True),
            col("name"),
            col("status"),
            col("ms", sa.Float),
            col("details", sa.JSON),
        ],
    ),
    ("evaluations", [owner(), col("report", sa.JSON)]),
    ("feedback", [owner(), col("category"), col("message")]),
]
