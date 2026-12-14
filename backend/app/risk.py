"""Demo retention rules. Missing evidence contributes zero and produces a warning."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass(frozen=True)
class Rules:
    renewal_days: int = 30
    decline_pct: int = 30
    ticket_count: int = 3
    inactive_days: int = 14


def assess(
    as_of: date,
    renewal: date | None,
    previous: int | None,
    current: int | None,
    tickets: int,
    last_contact: date | None,
    rules: Rules = Rules(),
) -> dict:
    factors, warnings = [], []

    def add(label, points, evidence):
        factors.append(dict(label=label, points=points, evidence=evidence))

    if not renewal:
        warnings.append("Subscription unavailable")
    elif renewal < as_of:
        warnings.append("Subscription expired")
    elif (renewal - as_of).days <= rules.renewal_days:
        add("Renewal approaching", 30, f"Renewal on {renewal.isoformat()}")
    if not previous or current is None:
        warnings.append("Usage comparison unavailable")
    else:
        decline = Decimal(previous - current) * 100 / previous
        if decline > rules.decline_pct:
            add(
                "Usage decline",
                35,
                f"{previous} → {current} events ({decline:.1f}% decline)",
            )
    if tickets >= rules.ticket_count:
        add("Unresolved tickets", 20, f"{tickets} unresolved tickets")
    if not last_contact or last_contact > as_of:
        warnings.append("Engagement history unavailable")
    elif (as_of - last_contact).days >= rules.inactive_days:
        add("Engagement gap", 15, f"Last engagement on {last_contact.isoformat()}")
    score = sum(f["points"] for f in factors)
    category = (
        "High Risk" if score >= 60 else "Needs Attention" if score >= 30 else "Healthy"
    )
    return dict(score=score, category=category, factors=factors, warnings=warnings)
