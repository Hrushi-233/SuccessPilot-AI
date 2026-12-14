from datetime import date

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import now, today
from .db import Customer, Interaction, Subscription, Ticket, Usage
from .risk import assess


class CustomerInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=120)
    industry: str = Field(min_length=1, max_length=80)
    contact: str = Field(pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$", max_length=254)
    csm: str = Field(min_length=1, max_length=80)
    plan: str = Field(min_length=1, max_length=40)
    value: int = Field(ge=0, le=100000000)
    renewal: date


def save_customer(db: Session, data: CustomerInput, customer=None, synthetic=False):
    if customer is None:
        customer = Customer(synthetic=synthetic)
        db.add(customer)
    for key in ("name", "industry", "contact", "csm"):
        setattr(customer, key, getattr(data, key))
    db.flush()
    sub = db.scalar(select(Subscription).where(Subscription.customer_id == customer.id))
    if sub is None:
        sub = Subscription(customer_id=customer.id)
        db.add(sub)
    sub.plan, sub.value, sub.renewal = data.plan, data.value, data.renewal
    db.flush()
    return customer


def get_customer(db, customer_id):
    customer = db.get(Customer, customer_id)
    if not customer:
        raise ValueError("Customer not found")
    return customer


def rows(db, model, cid):
    return db.scalars(
        select(model).where(model.customer_id == cid).order_by(model.id)
    ).all()


def details(db, cid, private=False):
    c = get_customer(db, cid)
    sub = db.scalar(select(Subscription).where(Subscription.customer_id == cid))
    usage = sorted(rows(db, Usage, cid), key=lambda u: u.day)
    history = rows(db, Interaction, cid)
    tickets = rows(db, Ticket, cid)
    as_of = today()
    observed = [u for u in usage if u.day <= as_of]
    risk = assess(
        as_of,
        sub.renewal if sub else None,
        observed[-2].events if len(observed) >= 2 else None,
        observed[-1].events if observed else None,
        sum(t.status != "Resolved" for t in tickets),
        max((h.day for h in history if h.day <= as_of), default=None),
    )
    result = dict(
        id=c.id,
        name=c.name,
        industry=c.industry,
        csm=c.csm,
        synthetic=c.synthetic,
        as_of=str(as_of),
        plan=sub.plan if sub else None,
        value=sub.value if sub else None,
        currency="INR",
        renewal=str(sub.renewal) if sub else None,
        risk=dict(customer_id=cid, assessed_at=now().isoformat(), **risk),
        usage=[
            dict(day=str(u.day), events=u.events, active_users=u.active_users)
            for u in usage
        ],
        tickets=[dict(id=t.id, title=t.title, status=t.status) for t in tickets],
        interactions=[
            dict(id=h.id, day=str(h.day), note=h.note)
            for h in sorted(history, key=lambda h: (h.day, h.id), reverse=True)
        ],
    )
    if private:
        result["contact"] = c.contact
    return result


def portfolio(db, synthetic=False):
    ids = select(Customer.id).order_by(Customer.id)
    if synthetic:
        ids = ids.where(Customer.synthetic.is_(True))
    return [details(db, cid) for cid in db.scalars(ids)]


def summary(c):
    return {
        k: c[k]
        for k in (
            "id",
            "name",
            "industry",
            "csm",
            "plan",
            "value",
            "currency",
            "renewal",
            "risk",
            "synthetic",
        )
    }


def upcoming(accounts, days=30):
    return [
        summary(c)
        for c in accounts
        if c["renewal"]
        and 0 <= (date.fromisoformat(c["renewal"]) - today()).days <= days
    ]
