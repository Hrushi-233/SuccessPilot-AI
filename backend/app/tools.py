"""The same validated registry serves REST, Claude, LangGraph and local MCP."""

from typing import Annotated
from pydantic import BaseModel, ConfigDict, Field
from . import services as service
from .db import Session


class Args(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Account(Args):
    customer_id: Annotated[int, Field(gt=0)]


class Lookup(Args):
    query: str = Field(default="", max_length=120)


class Renewal(Args):
    days: int = Field(default=30, ge=0, le=365)


class Search(Args):
    query: str = Field(min_length=2, max_length=400)


class Outreach(Account):
    subject: str = Field(default="", max_length=180)
    body: str = Field(default="", max_length=4000)


REGISTRY = {
    "get_customer": (Account, "Read a customer profile by verified ID."),
    "list_customers": (
        Lookup,
        "Find accounts by partial company name. Empty query lists all accounts.",
    ),
    "get_usage_metrics": (
        Account,
        "Retrieve measured monthly activity and active users.",
    ),
    "get_support_tickets": (
        Account,
        "Retrieve actual customer support issues and statuses.",
    ),
    "calculate_customer_risk": (
        Account,
        "Calculate deterministic risk factors, points and missing information.",
    ),
    "list_high_risk_customers": (
        Args,
        "List accounts scoring at least 60, highest first.",
    ),
    "get_upcoming_renewals": (
        Renewal,
        "List active contracts renewing within the requested days.",
    ),
    "search_playbook": (
        Search,
        "Retrieve relevant policy passages with source citations.",
    ),
    "draft_outreach": (
        Outreach,
        "Propose one personalized email for human review. Has no delivery permissions.",
    ),
    "generate_customer_success_report": (
        Account,
        "Collect profile, support, engagement and risk evidence.",
    ),
}
MCP_READ = (
    "get_customer",
    "list_high_risk_customers",
    "calculate_customer_risk",
    "get_upcoming_renewals",
    "search_playbook",
    "get_usage_metrics",
)


def execute(name: str, arguments: dict, synthetic=False):
    if name not in REGISTRY:
        raise ValueError("Unknown tool")
    args = REGISTRY[name][0].model_validate(arguments)
    if name == "search_playbook":
        from .rag import search

        return search(args.query)
    with Session() as db:
        if isinstance(args, Account):
            c = service.details(db, args.customer_id)
            if synthetic and not c["synthetic"]:
                raise ValueError("Customer unavailable in synthetic workspace")
            if name == "draft_outreach":
                factor = next(
                    (f["evidence"] for f in c["risk"]["factors"]),
                    "your current onboarding goals",
                )
                if args.subject or args.body:
                    import json
                    import re

                    numbers = set(
                        re.findall(
                            r"(?<![A-Za-z])\d+(?:\.\d+)?",
                            args.subject + " " + args.body,
                        )
                    )
                    verified = set(re.findall(r"\d+(?:\.\d+)?", json.dumps(c)))
                    if numbers - verified:
                        raise ValueError(
                            "Draft includes a numeric claim absent from account evidence"
                        )
                return dict(
                    customer_id=c["id"],
                    subject=args.subject or f"Checking in with {c['name']}",
                    body=args.body
                    or f"Hello {c['name']} team,\n\nI'd like to review {factor} with you. Could we schedule a check-in and agree on a next step?\n\n{c['csm']}",
                    evidence=c["risk"],
                )
            return {
                "get_customer": service.summary(c),
                "get_usage_metrics": c["usage"],
                "get_support_tickets": c["tickets"],
                "calculate_customer_risk": c["risk"],
                "generate_customer_success_report": c,
            }.get(name)
        accounts = service.portfolio(db, synthetic)
        if name == "list_customers":
            return [
                service.summary(c)
                for c in accounts
                if args.query.casefold() in c["name"].casefold()
            ]
        if name == "get_upcoming_renewals":
            return service.upcoming(accounts, args.days)
        return sorted(
            [service.summary(c) for c in accounts if c["risk"]["score"] >= 60],
            key=lambda c: -c["risk"]["score"],
        )
