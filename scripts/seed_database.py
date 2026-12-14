from datetime import timedelta
from sqlalchemy import select
from backend.app.config import today
from backend.app.db import Customer, Interaction, Session, Subscription, Ticket, Usage
from backend.app.services import CustomerInput, save_customer

LEGACY_NAMES = """Aster Harbor|Birchline Systems|Cobalt Orchard|Driftwell Labs|Ember Vale|Fernlight Studio|Grove Beacon|Harbor Finch|Indigo Elm|Juniper Forge|Kestrel Field|Linden Atlas|Meadow Circuit|Northstar Loom|Ochre Peak|Pinewheel Works|Quartz Fern|Riverfold Cloud|Silver Larch|Timber Lane|Umber Finch|Vale Ledger|Willow Prism|Zephyr Thread""".split(
    "|"
)


# Fictional annual SaaS agreements in whole INR. Order also identifies legacy seed rows.
ACCOUNTS = [
    ("Neelkamal Gridworks", "Energy technology", 480_000),
    ("Sahyaparva Freight", "Logistics", 1_260_000),
    ("Kaveri Loomhouse", "Textiles", 3_600_000),
    ("Vindhya Circuit Labs", "Electronics", 540_000),
    ("Aravali Grainworks", "Agritech", 1_020_000),
    ("Malabar Tideware", "Maritime technology", 4_200_000),
    ("Konkan Orchard Systems", "Food processing", 360_000),
    ("Deccan Threadline", "Apparel", 1_440_000),
    ("Narmada Fleetcraft", "Transport", 2_880_000),
    ("Nilgiri Leafworks", "Tea processing", 420_000),
    ("Chambal Kilnworks", "Building materials", 960_000),
    ("Godavari Packcraft", "Packaging", 3_120_000),
    ("Satpura Harvest Labs", "Agritech", 600_000),
    ("Marudhar Cartworks", "Retail technology", 1_680_000),
    ("Brahmaputra Weaveworks", "Textiles", 2_640_000),
    ("Coromandel Reefware", "Marine logistics", 390_000),
    ("Udaygiri Toolcraft", "Industrial tooling", 1_140_000),
    ("Sutlej Coldchain Labs", "Cold-chain logistics", 4_800_000),
    ("Palash Meterworks", "Energy technology", 660_000),
    ("Tungabhadra Fieldware", "Farm equipment", 1_320_000),
    ("Sahyadri Batchworks", "Manufacturing", 3_840_000),
    ("Chinar Ledgercraft", "Accounting software", 450_000),
    ("Mahanadi Millware", "Industrial automation", 1_800_000),
    ("Vaigai Loombridge", "Apparel logistics", 3_240_000),
]
MANAGERS = [
    "Ananya Kulkarni",
    "Arjun Menon",
    "Meera Iyer",
    "Rohan Banerjee",
    "Farah Siddiqui",
    "Harpreet Kaur",
    "Kavya Reddy",
]


def seed(db):
    for i, (name, industry, annual_inr) in enumerate(ACCOUNTS):
        manager = MANAGERS[i % len(MANAGERS)]
        legacy = db.scalar(
            select(Customer).where(
                Customer.synthetic.is_(True), Customer.name == LEGACY_NAMES[i]
            )
        )
        if legacy:
            legacy.name, legacy.industry, legacy.csm = name, industry, manager
            sub = db.scalar(
                select(Subscription).where(Subscription.customer_id == legacy.id)
            )
            if sub:
                sub.value = annual_inr
            continue
        if db.scalar(select(Customer.id).where(Customer.name == name)):
            continue
        data = CustomerInput(
            name=name,
            industry=industry,
            contact=f"success{i + 1}@example.invalid",
            csm=manager,
            plan=["Growth", "Scale", "Enterprise"][i % 3],
            value=annual_inr,
            renewal=today() + timedelta(days=(i * 11 + 9) % 96),
        )
        c = save_customer(db, data, synthetic=True)
        for month in range(6):
            events = 600 + i * 70 + month * 35
            if month == 5 and i % 3 == 0:
                events //= 2
            db.add(
                Usage(
                    customer_id=c.id,
                    day=today() - timedelta(days=(5 - month) * 30),
                    events=events,
                    active_users=events // 21,
                )
            )
        for j, title in enumerate(
            ["Report export delay", "Workspace provisioning", "Dashboard sync"]
        ):
            db.add(
                Ticket(
                    customer_id=c.id,
                    title=title,
                    status="Open" if i % 4 == 0 or j == 0 else "Resolved",
                )
            )
        db.add(
            Interaction(
                customer_id=c.id,
                day=today() - timedelta(days=2 + (i * 3 + 16) % 24),
                note="Customer success check-in",
            )
        )


if __name__ == "__main__":
    with Session.begin() as db:
        seed(db)
