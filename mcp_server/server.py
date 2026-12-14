"""Local stdio only. All account reads are restricted to synthetic records."""

from mcp.server.fastmcp import FastMCP
from pydantic import Field
from typing import Annotated
from backend.app.tools import execute

server = FastMCP("SuccessPilot synthetic workspace")
CustomerID = Annotated[int, Field(gt=0)]


@server.tool()
def get_customer(customer_id: CustomerID) -> dict:
    """Read a synthetic customer profile without contact information."""
    return execute("get_customer", locals(), True)


@server.tool()
def list_high_risk_customers() -> list[dict]:
    """Rank synthetic accounts scoring at least sixty points."""
    return execute("list_high_risk_customers", {}, True)


@server.tool()
def calculate_customer_risk(customer_id: CustomerID) -> dict:
    """Calculate deterministic risk and show contributing evidence."""
    return execute("calculate_customer_risk", locals(), True)


@server.tool()
def get_upcoming_renewals(days: Annotated[int, Field(ge=0, le=365)] = 30) -> list[dict]:
    """Find synthetic contracts renewing within the requested horizon."""
    return execute("get_upcoming_renewals", locals(), True)


@server.tool()
def get_usage_metrics(customer_id: CustomerID) -> list[dict]:
    """Retrieve usage observations for a synthetic account."""
    return execute("get_usage_metrics", locals(), True)


@server.tool()
def search_playbook(
    query: Annotated[str, Field(min_length=2, max_length=400)],
) -> list[dict]:
    """Search indexed local playbooks and return cited passages."""
    return execute("search_playbook", locals(), True)


if __name__ == "__main__":
    server.run(transport="stdio")
