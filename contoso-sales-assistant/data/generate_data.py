"""Deterministic generator for the Contoso Cloud Solutions synthetic sales universe.

Usage:
    python data/generate_data.py           # (re)write data/*.json
    python data/generate_data.py --check   # verify files on disk match a fresh generation

Everything is synthetic. The output is byte-identical on every run: a fixed seed,
fixed reference date, sorted output and stable JSON formatting.

The generated records are sales-system facts (profiles, CRM fields, documented
stakeholder roles, activity summaries). The generator never computes or stores
risk scores, priorities, recommendations or similar interpretations.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
from datetime import date, timedelta
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(DATA_DIR))

import seed_hero as hero  # noqa: E402
from seed_scenarios import SCENARIOS  # noqa: E402

SEED = 24017
REFERENCE_DATE = date(2026, 11, 16)
RECORDS_AS_OF = "2026-11-16T17:00:00Z"
CURRENCY = "USD"

STAGES = ["Prospecting", "Qualification", "Discovery", "Solution Design", "Proposal",
          "Negotiation", "Closed Won", "Closed Lost"]
OPEN_STAGES = STAGES[:6]
PROBABILITY = {"Prospecting": 10, "Qualification": 20, "Discovery": 30, "Solution Design": 40,
               "Proposal": 60, "Negotiation": 80, "Closed Won": 100, "Closed Lost": 0}

# --------------------------------------------------------------------------- sellers

SELLERS = [
    ("SELLER-1001", "Marisol Reyes", "Strategic Account Director", "Financial Services and Insurance", "North America - East"),
    ("SELLER-1002", "Devon Clarke", "Enterprise Account Executive", "Healthcare and Life Sciences", "North America - Central"),
    ("SELLER-1003", "Hana Sato", "Enterprise Account Executive", "Retail and Consumer Goods", "North America - Central"),
    ("SELLER-1004", "Owen Fitzgerald", "Account Executive", "Media, Education and Professional Services", "North America - East"),
    ("SELLER-1005", "Leila Haddad", "Enterprise Account Executive", "Energy, Utilities and Telecommunications", "North America - West"),
    ("SELLER-1006", "Marcus Bell", "Account Executive", "Logistics, Distribution and Hospitality", "North America - West"),
    ("SELLER-1007", "Avery Patel", "Enterprise Account Executive", "Manufacturing and Industrial", "North America - Central"),
    ("SELLER-1008", "Nina Kowalski", "Senior Account Executive", "Technology and Software", "North America - West"),
]
SELLER_MANAGER = {
    "North America - East": "Helen Park",
    "North America - Central": "Gabriel Stone",
    "North America - West": "Victor Lindqvist",
}
SELLER_START = {"SELLER-1001": "2017-03-06", "SELLER-1002": "2020-09-14", "SELLER-1003": "2021-01-11",
                "SELLER-1004": "2023-05-22", "SELLER-1005": "2019-07-08", "SELLER-1006": "2022-02-28",
                "SELLER-1007": "2018-10-01", "SELLER-1008": "2019-04-15"}

# --------------------------------------------------------------------------- products

PRODUCTS = [
    ("PRD-1001", "AI Factory Platform", "Platform", "Annual subscription", "Enterprise", 380000,
     "Managed platform for building, deploying and operating AI models across cloud and edge."),
    ("PRD-1002", "Vision Quality Inspection", "Application", "Annual subscription", "Plant", 45000,
     "Computer-vision defect detection for production lines, deployed on edge inference nodes."),
    ("PRD-1003", "Predictive Maintenance", "Application", "Annual subscription", "Site", 40000,
     "Equipment failure prediction from sensor and historian data."),
    ("PRD-1004", "Industrial Data Connectors", "Integration", "Annual subscription", "Connector", 20000,
     "Prebuilt connectors for historians, manufacturing execution systems and ERP."),
    ("PRD-1005", "Edge Inference Node", "Hardware", "One-time", "Node", 4000,
     "Ruggedized edge compute node for low-latency model inference."),
    ("PRD-1006", "Document Intelligence", "Application", "Annual subscription", "Region", 90000,
     "Extraction, classification and summarization for business documents."),
    ("PRD-1007", "Customer Service AI", "Application", "Annual subscription", "100 agents", 60000,
     "AI assistance for customer service messaging, routing and agent support."),
    ("PRD-1008", "Demand Forecasting", "Application", "Annual subscription", "Business unit", 70000,
     "Machine-learning demand forecasts for planning and replenishment."),
    ("PRD-1009", "Analytics Lakehouse", "Data Platform", "Annual subscription", "Environment", 50000,
     "Governed lakehouse for analytics, reporting and model training data."),
    ("PRD-1010", "Secure AI Landing Zone", "Infrastructure", "Annual subscription", "Environment", 30000,
     "Preconfigured network, identity and policy foundation for AI workloads."),
    ("PRD-1011", "Advanced Security and Compliance Pack", "Security", "Annual subscription", "Enterprise", 25000,
     "Customer-managed keys, extended audit logging and compliance reporting."),
    ("PRD-1012", "Managed GPU Capacity", "Infrastructure", "Annual subscription", "GPU node", 48000,
     "Reserved, managed GPU nodes for model training and inference."),
    ("SVC-2001", "Implementation Services", "Services", "Fixed fee", "Engagement", None,
     "Scoped deployment, integration and go-live services. Fee set per statement of work."),
    ("SVC-2002", "Cloud Migration Services", "Services", "Fixed fee", "Engagement", None,
     "Scoped data and workload migration services. Fee set per statement of work."),
    ("SVC-2003", "Premier Success Plan", "Support", "Annual subscription", "Enterprise", 40000,
     "Designated customer success manager, priority support and quarterly business reviews."),
]
PRODUCT_NAME = {p[0]: p[1] for p in PRODUCTS}
LIST_PRICE = {p[0]: p[5] for p in PRODUCTS}

# --------------------------------------------------------------------------- accounts

# name, industry, subIndustry, city, state, areaCode, ownerSellerId, group
ACCOUNTS = [
    ("Adatum Corporation", "Technology and Software", "Enterprise software", "San Jose", "California", "408", "SELLER-1008", "tech"),
    ("Alpine Ski House", "Hospitality and Travel", "Resorts and recreation", "Denver", "Colorado", "303", "SELLER-1006", "hosp"),
    ("Bellows College", "Education", "Higher education", "Boston", "Massachusetts", "617", "SELLER-1004", "media"),
    ("Best For You Organics Company", "Consumer Goods", "Packaged foods", "Portland", "Oregon", "503", "SELLER-1003", "retail"),
    ("City Power & Light", "Energy and Utilities", "Electric utility", "Sacramento", "California", "916", "SELLER-1005", "energy"),
    ("Coho Winery", "Consumer Goods", "Beverages", "Napa", "California", "707", "SELLER-1003", "retail"),
    ("Consolidated Messenger", "Logistics and Distribution", "Parcel delivery", "Memphis", "Tennessee", "901", "SELLER-1006", "hosp"),
    ("Fabrikam Inc", "Advanced Manufacturing", "Industrial electronics", "Milwaukee", "Wisconsin", "414", "SELLER-1007", "mfg"),
    ("First Up Consultants", "Professional Services", "Management consulting", "Chicago", "Illinois", "312", "SELLER-1004", "media"),
    ("Fourth Coffee", "Retail", "Specialty coffee retail", "Seattle", "Washington", "206", "SELLER-1003", "retail"),
    ("Humongous Insurance", "Insurance", "Property and casualty insurance", "Hartford", "Connecticut", "860", "SELLER-1001", "fin"),
    ("Northstar Manufacturing", "Advanced Manufacturing", "Precision components and industrial assemblies", "Grand Rapids", "Michigan", "616", "SELLER-1007", "mfg"),
    ("Lamna Healthcare Company", "Healthcare", "Hospital network", "Minneapolis", "Minnesota", "612", "SELLER-1002", "health"),
    ("Litware Inc", "Technology and Software", "Security software", "Raleigh", "North Carolina", "919", "SELLER-1008", "tech"),
    ("Lucerne Publishing", "Media and Publishing", "Book and journal publishing", "New York", "New York", "212", "SELLER-1004", "media"),
    ("Margie's Travel", "Hospitality and Travel", "Travel services", "Phoenix", "Arizona", "602", "SELLER-1006", "hosp"),
    ("Munson's Pickles and Preserves Farm", "Food Manufacturing", "Packaged food production", "Lancaster", "Pennsylvania", "717", "SELLER-1007", "mfg"),
    ("Nod Publishers", "Media and Publishing", "Educational publishing", "Philadelphia", "Pennsylvania", "215", "SELLER-1004", "media"),
    ("Proseware Inc", "Technology and Software", "Developer tools", "Austin", "Texas", "512", "SELLER-1008", "tech"),
    ("Relecloud", "Technology and Software", "Cloud consumer services", "Seattle", "Washington", "206", "SELLER-1008", "tech"),
    ("School of Fine Art", "Education", "Arts education", "Providence", "Rhode Island", "401", "SELLER-1004", "media"),
    ("Southridge Video", "Media and Publishing", "Video streaming", "Los Angeles", "California", "213", "SELLER-1004", "media"),
    ("Tailspin Toys", "Retail", "Toy retail and e-commerce", "Columbus", "Ohio", "614", "SELLER-1003", "retail"),
    ("Tailwind Traders", "Retail", "Home improvement retail", "Atlanta", "Georgia", "404", "SELLER-1003", "retail"),
    ("Trey Research", "Life Sciences", "Genomics research", "San Diego", "California", "619", "SELLER-1002", "health"),
    ("VanArsdel Ltd", "Advanced Manufacturing", "Industrial equipment", "Cleveland", "Ohio", "216", "SELLER-1007", "mfg"),
    ("Wide World Importers", "Logistics and Distribution", "Wholesale distribution", "Long Beach", "California", "562", "SELLER-1006", "hosp"),
    ("Wingtip Toys", "Retail", "Specialty toy retail", "Minneapolis", "Minnesota", "612", "SELLER-1003", "retail"),
    ("Woodgrove Bank", "Financial Services", "Retail and commercial banking", "Charlotte", "North Carolina", "704", "SELLER-1001", "fin"),
    ("Fabrikam Fiber", "Telecommunications", "Broadband and fiber services", "Denver", "Colorado", "720", "SELLER-1005", "energy"),
]
HERO_INDEX = 11  # Northstar Manufacturing is the 12th account (ACC-10012)

GROUP_PROFILE = {
    "mfg": {
        "initiatives": ["Plant digitization program", "Reduce unplanned equipment downtime",
                        "Consolidate plant data into a common platform"],
        "tech": ["Manufacturing execution system at each site", "Process historians", "Cloud ERP"],
        "footprint": "{n} production sites in North America",
    },
    "fin": {
        "initiatives": ["Modernize fraud and risk analytics", "Digitize customer servicing",
                        "Strengthen regulatory reporting"],
        "tech": ["Core banking or policy administration platform", "Enterprise data warehouse",
                 "Customer relationship management system"],
        "footprint": "{n} regional operations centers",
    },
    "health": {
        "initiatives": ["Reduce clinical documentation burden", "Expand research data platform",
                        "Improve revenue cycle efficiency"],
        "tech": ["Electronic health record or laboratory information system", "On-premises data warehouse",
                 "Enterprise single sign-on"],
        "footprint": "{n} hospitals, clinics or research sites",
    },
    "retail": {
        "initiatives": ["Improve forecast accuracy for seasonal demand", "Personalize digital commerce",
                        "Automate customer service"],
        "tech": ["Point-of-sale platform", "E-commerce platform", "Cloud ERP"],
        "footprint": "{n} distribution centers supporting store and online channels",
    },
    "energy": {
        "initiatives": ["Predictive maintenance for field assets", "Modernize customer care",
                        "Network and grid analytics"],
        "tech": ["Asset management system", "SCADA historian", "Customer information system"],
        "footprint": "{n} regional service territories",
    },
    "hosp": {
        "initiatives": ["Improve guest and customer service response times", "Optimize capacity and routing",
                        "Automate document processing"],
        "tech": ["Booking or transportation management system", "Contact center platform", "Cloud ERP"],
        "footprint": "{n} operating locations",
    },
    "media": {
        "initiatives": ["Automate content and document workflows", "Improve student or customer engagement",
                        "Modernize analytics"],
        "tech": ["Content or learning management system", "Customer relationship management system",
                 "Cloud productivity suite"],
        "footprint": "{n} campuses or offices",
    },
    "tech": {
        "initiatives": ["Scale AI model development", "Unify product analytics", "Reduce infrastructure cost"],
        "tech": ["Public cloud infrastructure", "Data warehouse", "Developer platform"],
        "footprint": "{n} engineering hubs",
    },
}

# Opportunity templates per industry group: (name, solutionAreas, line items)
# line item: (productId, (qtyLow, qtyHigh) or None for services, termYears or None)
TEMPLATES = {
    "mfg": [
        ("Predictive Maintenance Rollout", ["Predictive Maintenance", "Industrial Data Integration", "Services"],
         [("PRD-1003", (2, 6), 3), ("PRD-1004", (1, 3), 3), ("SVC-2001", None, None)]),
        ("Vision Inspection Expansion", ["Vision Quality Inspection", "Edge Computing", "Services"],
         [("PRD-1002", (1, 3), 3), ("PRD-1005", (6, 20), None), ("SVC-2001", None, None)]),
        ("Plant Data Platform", ["Data Platform", "Industrial Data Integration", "Services"],
         [("PRD-1009", (1, 1), 3), ("PRD-1004", (2, 4), 3), ("SVC-2002", None, None)]),
    ],
    "fin": [
        ("Document Intelligence for Operations", ["Document Intelligence", "Services"],
         [("PRD-1006", (1, 3), 3), ("PRD-1011", (1, 1), 3), ("SVC-2001", None, None)]),
        ("Contact Center AI", ["Customer Service AI", "Services"],
         [("PRD-1007", (3, 8), 3), ("SVC-2001", None, None)]),
    ],
    "health": [
        ("Research Analytics Lakehouse", ["Data Platform", "Services"],
         [("PRD-1009", (1, 2), 3), ("PRD-1010", (1, 1), 3), ("SVC-2002", None, None)]),
        ("Patient Communications AI", ["Customer Service AI", "Services"],
         [("PRD-1007", (2, 5), 3), ("SVC-2001", None, None)]),
    ],
    "retail": [
        ("Demand Forecasting Program", ["Demand Forecasting", "Data Platform", "Services"],
         [("PRD-1008", (1, 3), 3), ("PRD-1009", (1, 1), 3), ("SVC-2001", None, None)]),
        ("Customer Service AI Deployment", ["Customer Service AI", "Services"],
         [("PRD-1007", (2, 6), 3), ("SVC-2001", None, None)]),
        ("Retail Analytics Modernization", ["Data Platform", "Services"],
         [("PRD-1009", (1, 2), 3), ("SVC-2002", None, None)]),
    ],
    "energy": [
        ("Field Asset Predictive Maintenance", ["Predictive Maintenance", "Industrial Data Integration", "Services"],
         [("PRD-1003", (3, 8), 3), ("PRD-1004", (1, 2), 3), ("SVC-2001", None, None)]),
        ("Customer Care AI", ["Customer Service AI", "Services"],
         [("PRD-1007", (3, 8), 3), ("SVC-2001", None, None)]),
        ("Network Analytics Platform", ["Data Platform", "Services"],
         [("PRD-1009", (1, 2), 3), ("SVC-2002", None, None)]),
    ],
    "hosp": [
        ("Customer Messaging AI", ["Customer Service AI", "Services"],
         [("PRD-1007", (1, 4), 3), ("SVC-2001", None, None)]),
        ("Capacity Forecasting", ["Demand Forecasting", "Services"],
         [("PRD-1008", (1, 2), 3), ("SVC-2001", None, None)]),
        ("Shipping Document Automation", ["Document Intelligence", "Services"],
         [("PRD-1006", (1, 2), 3), ("SVC-2001", None, None)]),
    ],
    "media": [
        ("Content Document Intelligence", ["Document Intelligence", "Services"],
         [("PRD-1006", (1, 2), 3), ("SVC-2001", None, None)]),
        ("Engagement Analytics Platform", ["Data Platform", "Services"],
         [("PRD-1009", (1, 1), 3), ("SVC-2002", None, None)]),
        ("Service Desk AI", ["Customer Service AI", "Services"],
         [("PRD-1007", (1, 3), 3), ("SVC-2001", None, None)]),
    ],
    "tech": [
        ("AI Model Training Capacity", ["AI Infrastructure", "AI Platform"],
         [("PRD-1012", (4, 12), 3), ("PRD-1010", (1, 1), 3)]),
        ("AI Platform Standardization", ["AI Platform", "Security", "Services"],
         [("PRD-1001", (1, 1), 3), ("PRD-1011", (1, 1), 3), ("SVC-2001", None, None)]),
        ("Product Analytics Lakehouse", ["Data Platform", "Services"],
         [("PRD-1009", (1, 2), 3), ("SVC-2002", None, None)]),
    ],
}

FIRST_NAMES = ["Adrian", "Beatriz", "Caleb", "Delia", "Emeka", "Farah", "Gavin", "Helena", "Isaac", "Joanna",
               "Kofi", "Lena", "Mateo", "Nora", "Oliver", "Paloma", "Quentin", "Rosa", "Stefan", "Tamsin",
               "Umar", "Vera", "Wesley", "Ximena", "Yusuf", "Zara", "Andre", "Bianca", "Cyrus", "Daria",
               "Elias", "Fiona", "Gideon", "Hollis", "Ines", "Julian", "Keira", "Lucas", "Maren", "Nikhil"]
LAST_NAMES = ["Abbott", "Barros", "Castellano", "Dunmore", "Eriksen", "Ferreira", "Galloway", "Hartley",
              "Iqbal", "Jansen", "Kaplan", "Lindholm", "Mercer", "Novak", "Oyelaran", "Pruitt", "Quigley",
              "Rasmussen", "Sorensen", "Thorne", "Underwood", "Valdez", "Whitford", "Yamada", "Zielinski",
              "Ashby", "Bramwell", "Corrigan", "Delacroix", "Ellison"]

ROLE_POOL = {
    "exec": [("Chief Information Officer", "Information Technology"),
             ("Chief Operating Officer", "Operations"),
             ("Chief Digital Officer", "Digital")],
    "tech": [("Director, Enterprise Architecture", "Information Technology"),
             ("Vice President, Data and Analytics", "Data and Analytics"),
             ("Director, IT Applications", "Information Technology")],
    "business": [("Director, Operations", "Operations"), ("Senior Manager, Customer Service", "Customer Service")],
    "proc": [("Procurement Manager", "Procurement")],
    "fin": [("Vice President, Finance", "Finance")],
    "sec": [("Manager, Information Security", "Information Security")],
}
ROLE_BUYING = {"exec": ("Executive Sponsor", True), "tech": ("Technical Evaluator", False),
               "business": ("Business User", False), "proc": ("Procurement", False),
               "fin": ("Economic Buyer", True), "sec": ("Security Reviewer", False)}

CONTOSO_TEAM = {
    "SELLER-1001": [{"name": "Jordan Lee", "role": "Solution Architect"}, {"name": "Rowan Ellis", "role": "Sales Engineer"}],
    "SELLER-1002": [{"name": "Imani Brooks", "role": "Solution Architect"}, {"name": "Rowan Ellis", "role": "Sales Engineer"}],
    "SELLER-1003": [{"name": "Imani Brooks", "role": "Solution Architect"}, {"name": "Casey Nguyen", "role": "Sales Engineer"}],
    "SELLER-1004": [{"name": "Theo Grant", "role": "Solution Architect"}, {"name": "Rowan Ellis", "role": "Sales Engineer"}],
    "SELLER-1005": [{"name": "Theo Grant", "role": "Solution Architect"}, {"name": "Casey Nguyen", "role": "Sales Engineer"}],
    "SELLER-1006": [{"name": "Theo Grant", "role": "Solution Architect"}, {"name": "Casey Nguyen", "role": "Sales Engineer"}],
    "SELLER-1007": [{"name": "Jordan Lee", "role": "Solution Architect"}, {"name": "Casey Nguyen", "role": "Sales Engineer"}],
    "SELLER-1008": [{"name": "Imani Brooks", "role": "Solution Architect"}, {"name": "Casey Nguyen", "role": "Sales Engineer"}],
}

LOST_REASONS = ["No decision", "Selected another vendor", "Project cancelled", "Budget not approved"]
COMPETITOR_CHOICES = [[], [], [], ["Status quo"], ["In-house build"], ["Competing vendor (name not disclosed)"]]

# Stage mix for the 50 filler opportunities.
FILLER_STAGE_MIX = (["Prospecting"] * 5 + ["Qualification"] * 6 + ["Discovery"] * 7 + ["Solution Design"] * 8
                    + ["Proposal"] * 7 + ["Negotiation"] * 5 + ["Closed Won"] * 7 + ["Closed Lost"] * 5)


# --------------------------------------------------------------------------- helpers

def iso(d: date | None) -> str | None:
    return d.isoformat() if d else None


def parse(s: str | None) -> date | None:
    return date.fromisoformat(s) if s else None


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower().replace("'", "")).strip("-")


def email_for(full_name: str, domain: str) -> str:
    local = ".".join(re.sub(r"[^a-z]", "", part.lower()) for part in full_name.split())
    return f"{local}@{domain}"


def money(v: float) -> int:
    return int(round(v))


class Ids:
    def __init__(self):
        self.contact = 30000
        self.phone = 0

    def next_contact(self) -> str:
        self.contact += 1
        return f"CON-{self.contact}"

    def next_phone(self, area: str) -> str:
        self.phone = (self.phone % 100) + 1
        return f"({area}) 555-01{self.phone - 1:02d}"


# --------------------------------------------------------------------------- generation

def build_sellers():
    out = []
    for sid, name, title, focus, region in SELLERS:
        out.append({
            "sellerId": sid, "fullName": name, "title": title, "industryFocus": focus,
            "salesRegion": region, "salesManager": SELLER_MANAGER[region],
            "email": email_for(name, "contoso.example.com"), "startDate": SELLER_START[sid],
        })
    return out


def build_products():
    out = []
    for pid, name, category, pricing, unit, price, desc in PRODUCTS:
        out.append({"productId": pid, "name": name, "category": category, "pricingModel": pricing,
                    "unitOfMeasure": unit, "listPriceUsd": price, "description": desc, "status": "Active"})
    return out


def line_items_from_spec(spec_items):
    items = []
    for n, li in enumerate(spec_items, start=1):
        years = li["termYears"]
        total = li["quantity"] * li["unitPrice"] * (years or 1)
        items.append({"lineNumber": n, "productId": li["productId"], "quantity": li["quantity"],
                      "unitPrice": li["unitPrice"], "termYears": years, "lineTotal": total,
                      "notes": li.get("notes")})
    return items


def make_configuration(opp_id, spec):
    items = line_items_from_spec(spec["lineItems"])
    return {
        "configurationId": "CFG-" + opp_id.split("-")[1],
        "opportunityId": opp_id,
        "configurationVersion": spec["configurationVersion"],
        "lastUpdatedDate": spec["lastUpdatedDate"],
        "termMonths": spec["termMonths"],
        "currency": CURRENCY,
        "scopeSummary": spec["scopeSummary"],
        "lineItems": items,
        "totalAmount": sum(i["lineTotal"] for i in items),
    }


def filler_stage_dates(rng, stage):
    """Return (createdDate, stageHistory, closedDate) for a filler opportunity."""
    if stage in OPEN_STAGES:
        k = OPEN_STAGES.index(stage)
        span = rng.randint(25 + 18 * k, 70 + 35 * k)
        created = REFERENCE_DATE - timedelta(days=span)
        current_entered = REFERENCE_DATE - timedelta(days=rng.randint(3, max(3, min(40, span // (k + 1)))))
        if k == 0:
            entered = [created]
        else:
            total = (current_entered - created).days
            mids = sorted(rng.sample(range(1, total), k - 1)) if k > 1 else []
            entered = [created] + [created + timedelta(days=m) for m in mids] + [current_entered]
        path = OPEN_STAGES[: k + 1]
        closed = None
    else:
        created = REFERENCE_DATE - timedelta(days=rng.randint(170, 430))
        closed = created + timedelta(days=rng.randint(75, 150))
        if closed > REFERENCE_DATE - timedelta(days=7):
            closed = REFERENCE_DATE - timedelta(days=7)
        last_open = 5 if stage == "Closed Won" else rng.randint(2, 5)
        path = OPEN_STAGES[: last_open + 1] + [stage]
        total = (closed - created).days
        mids = sorted(rng.sample(range(1, total), last_open))
        entered = [created] + [created + timedelta(days=m) for m in mids] + [closed]
    history = []
    for i, st in enumerate(path):
        exited = entered[i + 1] if i + 1 < len(path) else None
        history.append({"stage": st, "enteredDate": iso(entered[i]), "exitedDate": iso(exited)})
    return created, history, closed


def reached(history, stage):
    return any(h["stage"] == stage for h in history)


def entered_date(history, stage):
    for h in history:
        if h["stage"] == stage:
            return parse(h["enteredDate"])
    return None


def filler_statuses(rng, stage, history):
    idx = {s: i for i, s in enumerate(STAGES)}
    last_open = max(idx[h["stage"]] for h in history if h["stage"] in OPEN_STAGES)
    lost = stage == "Closed Lost"
    if last_open <= 1:
        tech = "Not Started"
    elif last_open == 2:
        tech = rng.choice(["Not Started", "In Progress"])
    elif last_open == 3:
        tech = rng.choice(["In Progress", "In Progress", "Completed"])
    else:
        tech = "Completed"
    if last_open <= 2:
        sec = "Not Started"
    elif last_open == 3:
        sec = rng.choice(["Not Started", "In Review", "Not Required"])
    elif last_open == 4:
        sec = rng.choice(["In Review", "Approved", "Not Required"])
    else:
        sec = rng.choice(["Approved", "Not Required"])
    if last_open < 3:
        prop = "Not Started"
    elif last_open == 3:
        prop = rng.choice(["Not Started", "In Preparation"])
    elif last_open == 4:
        prop = "Under Customer Review"
    else:
        prop = rng.choice(["Under Customer Review", "Accepted"])
    if stage == "Closed Won":
        prop = "Accepted"
    if lost:
        if last_open >= 4:
            prop = "Declined"
        elif prop == "In Preparation":
            prop = "Not Started"
        if tech == "In Progress":
            tech = "Not Started" if last_open < 3 else "Completed"
        if sec == "In Review":
            sec = "Not Started"
    return tech, sec, prop


def forecast_for(rng, stage):
    if stage in ("Prospecting", "Qualification"):
        return "Pipeline"
    if stage in ("Discovery", "Solution Design"):
        return rng.choice(["Pipeline", "Pipeline", "Best Case"])
    if stage == "Proposal":
        return rng.choice(["Best Case", "Best Case", "Commit"])
    if stage == "Negotiation":
        return "Commit"
    if stage == "Closed Won":
        return "Closed"
    return "Omitted"


NEXT_STEPS = {
    "Prospecting": "Introductory meeting with {exec}.",
    "Qualification": "Qualification call to confirm scope and timeline with {exec}.",
    "Discovery": "Discovery workshop follow-up with {tech}.",
    "Solution Design": "Solution design review with {tech}.",
    "Proposal": "Proposal review meeting with {exec}.",
    "Negotiation": "Contract terms call with {proc}.",
}


def build():
    rng = random.Random(SEED)
    ids = Ids()

    sellers = build_sellers()
    products = build_products()
    seller_name = {s["sellerId"]: s["fullName"] for s in sellers}

    scenario_by_account = {s["account"]: s for s in SCENARIOS}

    accounts, contacts, opportunities, configurations, maps, activities = [], [], [], [], [], []
    used_names = {c["fullName"] for c in hero.CONTACTS}
    for s in SCENARIOS:
        used_names |= {c["fullName"] for c in s["contacts"]}

    # Assign filler opportunity IDs: all IDs not reserved by hand-authored records.
    reserved = {hero.HERO_OPPORTUNITY["opportunityId"], hero.HISTORICAL_OPPORTUNITY["opportunityId"]}
    reserved |= {s["opportunity"]["opportunityId"] for s in SCENARIOS}
    free_ids = [f"OPP-{n}" for n in range(24001, 24061) if f"OPP-{n}" not in reserved]
    stage_mix = FILLER_STAGE_MIX[:]
    rng.shuffle(stage_mix)
    assert len(free_ids) == len(stage_mix) == 50

    pending_activities = []  # (accountId, opportunityId, sellerId, contactKeyMap, raw activity)

    for a_index, (name, industry, sub, city, state, area, owner, group) in enumerate(ACCOUNTS):
        account_id = f"ACC-{10001 + a_index}"
        domain = f"{slug(name)}.example.com"
        location = f"{city}, {state}"
        key_to_id: dict[str, str] = {}
        account_contacts = []

        def add_contact(key, full_name, title, department, loc, reports_to, status="Active"):
            cid = ids.next_contact()
            key_to_id[key] = cid
            account_contacts.append({
                "contactId": cid, "accountId": account_id, "fullName": full_name, "title": title,
                "department": department, "email": email_for(full_name, domain),
                "phone": ids.next_phone(area), "location": loc, "reportsToKey": reports_to,
                "status": status,
            })

        is_hero = a_index == HERO_INDEX
        scenario = scenario_by_account.get(name)

        if is_hero:
            for c in hero.CONTACTS:
                add_contact(c["key"], c["fullName"], c["title"], c["department"], c["location"], c["reportsTo"])
        if scenario:
            for c in scenario["contacts"]:
                add_contact(c["key"], c["fullName"], c["title"], c["department"], c["location"],
                            c["reportsTo"], c.get("status", "Active"))

        # Filler contacts by role.
        filler_roles: list[str] = []
        if not is_hero:
            filler_roles = ["exec", "tech"]
            if not scenario:
                extras = ["business", "proc", "fin", "sec"]
                rng.shuffle(extras)
                filler_roles += extras[: rng.randint(1, 2)]
        role_key = {}
        for role in filler_roles:
            while True:
                full = f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"
                if full not in used_names:
                    used_names.add(full)
                    break
            title, dept = rng.choice(ROLE_POOL[role])
            key = f"filler-{role}"
            role_key[role] = key
            add_contact(key, full, title, dept, location, None)
        if "tech" in role_key and "exec" in role_key:
            for c in account_contacts:
                if c["contactId"] == key_to_id[role_key["tech"]]:
                    c["reportsToKey"] = role_key["exec"]

        for c in account_contacts:
            rk = c.pop("reportsToKey")
            c["reportsToContactId"] = key_to_id[rk] if rk else None
        contacts.extend(account_contacts)
        contact_name = {k: next(c["fullName"] for c in account_contacts if c["contactId"] == v)
                        for k, v in key_to_id.items()}

        # ----------------------------------------------------------- opportunities
        account_opps = []

        def add_opportunity(opp, config_spec, smap, raw_activities, estimated=None):
            opp = dict(opp)
            opp_id = opp["opportunityId"]
            cfg = make_configuration(opp_id, config_spec) if config_spec else None
            if cfg:
                configurations.append(cfg)
                amount = cfg["totalAmount"]
            else:
                amount = estimated
            record = {
                "opportunityId": opp_id, "accountId": account_id, "name": opp["name"],
                "ownerSellerId": owner, "type": opp["type"], "stage": opp["stage"], "amount": amount,
                "currency": CURRENCY, "probability": opp["probability"],
                "forecastCategory": opp["forecastCategory"], "createdDate": opp["createdDate"],
                "closeDate": opp["closeDate"], "lastActivityDate": None, "leadSource": opp["leadSource"],
                "summary": opp["summary"], "nextStep": opp["nextStep"], "nextStepDate": opp["nextStepDate"],
                "solutionAreas": opp["solutionAreas"],
                "configurationId": cfg["configurationId"] if cfg else None,
                "technicalEvaluationStatus": opp["technicalEvaluationStatus"],
                "securityReviewStatus": opp["securityReviewStatus"],
                "proposalStatus": opp["proposalStatus"],
                "proposalDeliveredDate": opp["proposalDeliveredDate"],
                "competitors": opp["competitors"], "stageHistory": opp["stageHistory"],
                "closedDate": opp.get("closedDate"), "closeReason": opp.get("closeReason"),
            }
            account_opps.append(record)
            maps.append({
                "opportunityId": opp_id, "lastUpdatedDate": smap["lastUpdatedDate"],
                "lastUpdatedBySellerId": owner,
                "stakeholders": [
                    {"contactId": key_to_id[s["contact"]], "buyingRole": s["buyingRole"],
                     "isDecisionMaker": s["isDecisionMaker"], "relationshipStatus": s["relationshipStatus"],
                     "addedDate": s["addedDate"], "notes": s["notes"]}
                    for s in smap["stakeholders"]
                ],
            })
            for act in raw_activities:
                pending_activities.append((account_id, opp_id, owner, dict(key_to_id), act))

        if is_hero:
            add_opportunity(hero.HISTORICAL_OPPORTUNITY, hero.HISTORICAL_CONFIGURATION,
                            hero.HISTORICAL_STAKEHOLDER_MAP, hero.HISTORICAL_ACTIVITIES)
            add_opportunity(hero.HERO_OPPORTUNITY, hero.HERO_CONFIGURATION,
                            hero.HERO_STAKEHOLDER_MAP,
                            [dict(a, opportunity="OPP-24017") for a in hero.HERO_ACTIVITIES])
        if scenario:
            add_opportunity(scenario["opportunity"], scenario["configuration"], scenario["stakeholderMap"],
                            scenario["activities"], scenario.get("estimatedAmount"))

        n_filler = 0 if is_hero else (1 if scenario else 2)
        templates = TEMPLATES[group][:]
        rng.shuffle(templates)
        for t_index in range(n_filler):
            opp_id = free_ids.pop(0)
            stage = stage_mix.pop(0)
            tname, areas, spec = templates[t_index % len(templates)]
            created, history, closed = filler_stage_dates(rng, stage)
            tech_status, sec_status, prop_status = filler_statuses(rng, stage, history)
            term_years = 3
            line_specs = []
            for pid, qty_range, years in spec:
                if qty_range is None:
                    qty, price = 1, rng.randint(8, 50) * 5000
                else:
                    qty, price = rng.randint(*qty_range), LIST_PRICE[pid]
                line_specs.append({"productId": pid, "quantity": qty, "unitPrice": price,
                                   "termYears": years if qty_range is not None else None, "notes": None})
            est_total = sum(li["quantity"] * li["unitPrice"] * (li["termYears"] or 1) for li in line_specs)
            proposal_entered = entered_date(history, "Proposal")
            delivered = proposal_entered + timedelta(days=rng.randint(0, 3)) if proposal_entered else None
            if delivered and closed and delivered > closed:
                delivered = closed
            sd_entered = entered_date(history, "Solution Design")
            has_config = sd_entered is not None
            config_spec = None
            if has_config:
                last_updated = delivered or (sd_entered + timedelta(days=rng.randint(7, 25)))
                cap = closed or REFERENCE_DATE - timedelta(days=1)
                if last_updated > cap:
                    last_updated = cap
                config_spec = {"configurationVersion": "1.0" if delivered else "0.1",
                               "lastUpdatedDate": iso(last_updated), "termMonths": term_years * 12,
                               "scopeSummary": f"{tname} for {name}.", "lineItems": line_specs}
            if stage in OPEN_STAGES:
                k = OPEN_STAGES.index(stage)
                close_date = REFERENCE_DATE + timedelta(days=rng.randint(*[(60, 200), (45, 180), (40, 160),
                                                                         (30, 140), (20, 90), (10, 60)][k]))
                next_step_date = REFERENCE_DATE + timedelta(days=rng.randint(1, 21))
                fmt = {"exec": contact_name[role_key["exec"]], "tech": contact_name[role_key["tech"]],
                       "proc": contact_name.get(role_key.get("proc", ""), contact_name[role_key["exec"]])}
                next_step = NEXT_STEPS[stage].format(**fmt)
            else:
                close_date, next_step_date, next_step = closed, None, None
            area_words = ", ".join(PRODUCT_NAME[li["productId"]] for li in line_specs)
            opp = {
                "opportunityId": opp_id, "name": tname, "type": "Expansion" if a_index % 3 == 0 else "New Business",
                "stage": stage, "probability": PROBABILITY[stage], "forecastCategory": forecast_for(rng, stage),
                "createdDate": iso(created), "closeDate": iso(close_date),
                "leadSource": rng.choice(["Inbound", "Outbound", "Partner referral", "Marketing event",
                                          "Existing customer"]),
                "summary": f"{tname}: {area_words}. {term_years}-year term.",
                "nextStep": next_step, "nextStepDate": iso(next_step_date), "solutionAreas": areas,
                "technicalEvaluationStatus": tech_status, "securityReviewStatus": sec_status,
                "proposalStatus": prop_status, "proposalDeliveredDate": iso(delivered),
                "competitors": rng.choice(COMPETITOR_CHOICES), "stageHistory": history,
                "closedDate": iso(closed),
                "closeReason": ("Selected Contoso" if stage == "Closed Won" else
                                rng.choice(LOST_REASONS) if stage == "Closed Lost" else None),
            }
            estimated = None if has_config else int(round(est_total, -4))
            smap_roles = ["exec", "tech"]
            for role in ("business", "fin", "proc", "sec"):
                if role in role_key and (role != "proc" or proposal_entered) and \
                        (role != "sec" or sec_status != "Not Started"):
                    smap_roles.append(role)
            stakeholders = []
            for role in smap_roles:
                buying, dm = ROLE_BUYING[role]
                added = created if role in ("exec", "tech") else (proposal_entered or sd_entered or created)
                stakeholders.append({"contact": role_key[role], "buyingRole": buying, "isDecisionMaker": dm,
                                     "relationshipStatus": rng.choice(["Developing", "Established", "Strong"]),
                                     "addedDate": iso(added), "notes": None})
            smap_updated = max(parse(s["addedDate"]) for s in stakeholders)
            raw_acts = filler_activities(rng, opp, history, closed, contact_name, role_key, owner,
                                         seller_name[owner], area_words, est_total if not has_config else None,
                                         config_spec)
            add_opportunity(opp, config_spec, {"lastUpdatedDate": iso(smap_updated), "stakeholders": stakeholders},
                            raw_acts, estimated)

        opportunities.extend(account_opps)

        # ----------------------------------------------------------- account record
        won = sorted(o["closedDate"] for o in account_opps if o["stage"] == "Closed Won")
        if is_hero:
            profile = dict(hero.ACCOUNT)
            profile["customerSince"] = won[0]
        else:
            gp = GROUP_PROFILE[group]
            employees = rng.randint(8, 240) * 100
            revenue = employees * rng.randint(180, 420) * 1000
            profile = {
                "name": name, "industry": industry, "subIndustry": sub,
                "segment": "Enterprise" if employees >= 5000 else "Corporate" if employees >= 1000 else "Mid-Market",
                "headquarters": {"city": city, "region": state, "country": "United States"},
                "salesRegion": next(s[4] for s in SELLERS if s[0] == owner),
                "employeeCount": employees, "annualRevenueUsd": revenue,
                "relationshipType": "Customer" if won else "Prospect",
                "customerSince": won[0] if won else None,
                "website": f"https://{domain}",
                "description": f"{sub.capitalize()} organization headquartered in {city}, {state}.",
                "operatingFootprint": [gp["footprint"].format(n=rng.randint(2, 14))],
                "strategicInitiatives": rng.sample(gp["initiatives"], 2),
                "technologyEnvironment": gp["tech"][:],
            }
        accounts.append({
            "accountId": account_id, "name": profile["name"], "industry": profile["industry"],
            "subIndustry": profile["subIndustry"], "segment": profile["segment"],
            "headquarters": profile["headquarters"], "salesRegion": profile["salesRegion"],
            "employeeCount": profile["employeeCount"], "annualRevenueUsd": profile["annualRevenueUsd"],
            "accountOwnerSellerId": owner, "relationshipType": profile["relationshipType"],
            "customerSince": profile["customerSince"], "website": profile["website"],
            "description": profile["description"], "operatingFootprint": profile["operatingFootprint"],
            "strategicInitiatives": profile["strategicInitiatives"],
            "technologyEnvironment": profile["technologyEnvironment"],
        })

    # ----------------------------------------------------------- activities
    for account_id, opp_id, owner, key_map, act in pending_activities:
        contoso = act["contoso"] or [{"name": seller_name_global(owner), "role": seller_title(owner)}]
        activities.append({
            "activityId": None, "opportunityId": act.get("opportunity", opp_id), "accountId": account_id,
            "activityDate": act["date"], "activityType": act["type"], "subject": act["subject"],
            "status": act["status"], "loggedBySellerId": owner,
            "customerParticipantIds": [key_map[k] for k in act["customers"]],
            "contosoParticipants": contoso, "summary": act["summary"],
            "commitments": act["commitments"], "openQuestions": act["openQuestions"],
            "relatedDocumentIds": act["documents"],
        })
    activities.sort(key=lambda a: (a["activityDate"], a["accountId"], a["opportunityId"], a["subject"]))
    for n, a in enumerate(activities, start=1):
        a["activityId"] = f"ACT-{50000 + n}"

    last_activity = {}
    for a in activities:
        if a["status"] == "Completed":
            last_activity[a["opportunityId"]] = max(last_activity.get(a["opportunityId"], ""), a["activityDate"])
    for o in opportunities:
        o["lastActivityDate"] = last_activity.get(o["opportunityId"])

    accounts.sort(key=lambda r: r["accountId"])
    contacts.sort(key=lambda r: r["contactId"])
    opportunities.sort(key=lambda r: r["opportunityId"])
    configurations.sort(key=lambda r: r["configurationId"])
    maps.sort(key=lambda r: r["opportunityId"])

    return {
        "sellers.json": {"recordsAsOf": RECORDS_AS_OF, "sellers": sellers},
        "products.json": {"recordsAsOf": RECORDS_AS_OF, "products": products},
        "accounts.json": {"recordsAsOf": RECORDS_AS_OF, "accounts": accounts},
        "contacts.json": {"recordsAsOf": RECORDS_AS_OF, "contacts": contacts},
        "opportunities.json": {"recordsAsOf": RECORDS_AS_OF, "opportunities": opportunities},
        "configurations.json": {"recordsAsOf": RECORDS_AS_OF, "configurations": configurations},
        "stakeholders.json": {"recordsAsOf": RECORDS_AS_OF, "stakeholderMaps": maps},
        "activities.json": {"recordsAsOf": RECORDS_AS_OF, "activities": activities},
    }


def seller_name_global(sid):
    return next(s[1] for s in SELLERS if s[0] == sid)


def seller_title(sid):
    return next(s[2] for s in SELLERS if s[0] == sid)


def _clip(d, low, high):
    if d < low:
        return low
    if d > high:
        return high
    return d


def filler_activities(rng, opp, history, closed, cname, role_key, owner, owner_name, products_text,
                      estimate, config_spec):
    """Create factual activity records for a filler opportunity."""
    team = CONTOSO_TEAM[owner]
    seller = {"name": owner_name, "role": seller_title(owner)}
    exec_k, tech_k = role_key["exec"], role_key["tech"]
    proc_k = role_key.get("proc")
    exec_n, tech_n = cname[exec_k], cname[tech_k]
    end = closed or (REFERENCE_DATE - timedelta(days=1))
    acts = []

    def window(stage):
        start = entered_date(history, stage)
        if start is None:
            return None
        nxt = None
        for h in history:
            if h["stage"] == stage and h["exitedDate"]:
                nxt = parse(h["exitedDate"]) - timedelta(days=1)
        hi = min(nxt or end, end)
        return start, max(start, hi)

    def add(date_, atype, subject, customers, contoso, summary, commitments=(), questions=()):
        acts.append({"date": iso(date_), "type": atype, "status": "Completed", "subject": subject,
                     "customers": customers, "contoso": contoso, "summary": summary,
                     "commitments": list(commitments), "openQuestions": list(questions), "documents": []})

    def done(owner_, assignee, desc, due, completed):
        return {"owner": owner_, "assignee": assignee, "description": desc, "dueDate": iso(due),
                "status": "Completed", "completedDate": iso(completed)}

    w = window("Prospecting")
    add(w[0], "Call", "Introductory call", [exec_k], [seller],
        f"{owner_name} introduced Contoso's {opp['solutionAreas'][0]} offerings to {exec_n}. {exec_n} described "
        f"current priorities and agreed to a follow-up conversation.")
    d2 = _clip(w[0] + timedelta(days=rng.randint(2, 5)), w[0], w[1])
    add(d2, "Email", "Follow-up and overview material", [exec_k], [seller],
        f"{owner_name} sent a solution overview for {products_text} and proposed meeting times.")

    w = window("Qualification")
    if w:
        d = _clip(w[0] + timedelta(days=rng.randint(0, 4)), w[0], w[1])
        add(d, "Meeting", "Qualification meeting", [exec_k, tech_k], [seller],
            f"Confirmed the business area, rough timeline and participants for an evaluation. {exec_n} named "
            f"{tech_n} as the technical lead.")

    w = window("Discovery")
    if w:
        d = _clip(w[0] + timedelta(days=rng.randint(0, 6)), w[0], w[1])
        due = d + timedelta(days=7)
        add(d, "Workshop", "Discovery workshop", [exec_k, tech_k], [seller, team[0]],
            f"Reviewed current processes, systems and data sources with {tech_n}. Agreed the scope for a "
            f"solution design covering {products_text}.",
            commitments=[done("Contoso", team[0]["name"], "Send discovery summary.", due,
                              _clip(due - timedelta(days=rng.randint(0, 3)), d, end))])
        if rng.random() < 0.6:
            d = _clip(d + timedelta(days=rng.randint(8, 18)), w[0], w[1])
            add(d, "Demo", "Solution demonstration", [tech_k], [team[0], team[1]],
                f"Demonstrated {products_text} using sample data. {tech_n} asked for an evaluation plan.")

    w = window("Solution Design")
    if w:
        d = _clip(w[0] + timedelta(days=rng.randint(0, 6)), w[0], w[1])
        add(d, "Technical Evaluation", "Technical evaluation kickoff", [tech_k], [team[0], team[1]],
            f"Agreed evaluation criteria and test data with {tech_n}.")
        if opp["technicalEvaluationStatus"] == "Completed":
            d = _clip(d + timedelta(days=rng.randint(14, 28)), w[0], w[1])
            add(d, "Technical Evaluation", "Technical evaluation results", [tech_k], [team[0], team[1]],
                f"Evaluation results met the agreed criteria. {tech_n} confirmed the technical evaluation is "
                f"complete.")
        if opp["securityReviewStatus"] in ("In Review", "Approved"):
            sec_k = role_key.get("sec", tech_k)
            d = _clip(d + timedelta(days=rng.randint(3, 10)), w[0], w[1])
            outcome = ("The security review was approved." if opp["securityReviewStatus"] == "Approved"
                       else "The customer security team started its review.")
            add(d, "Security Review", "Security review", [sec_k], [team[0]],
                f"Reviewed security architecture, identity integration and data handling. {outcome}")

    w = window("Proposal")
    if w and opp["proposalDeliveredDate"]:
        d = parse(opp["proposalDeliveredDate"])
        recipients = [exec_k] + ([proc_k] if proc_k else [])
        add(d, "Email", "Proposal delivered", recipients, [seller],
            f"{owner_name} delivered the proposal for {opp['name']}.")
        d = _clip(d + timedelta(days=rng.randint(7, 18)), w[0], w[1])
        if d > parse(opp["proposalDeliveredDate"]):
            add(d, "Proposal Review", "Proposal review", recipients + [tech_k], [seller, team[0]],
                f"Walked through the proposal scope, implementation timeline and pricing with {exec_n}. "
                f"{exec_n} said the proposal will go through the internal approval process.")

    w = window("Negotiation")
    if w:
        d = _clip(w[0] + timedelta(days=rng.randint(0, 6)), w[0], w[1])
        add(d, "Call", "Contract terms discussion", [proc_k or exec_k], [seller],
            "Reviewed order form, payment schedule and legal terms. Customer legal review in progress.")

    if opp["stage"] == "Closed Won":
        add(closed, "Email", "Order form signed", [proc_k or exec_k], [seller],
            f"The customer returned the signed order form for {opp['name']}.")
    elif opp["stage"] == "Closed Lost":
        add(closed, "Email", "Customer decision", [exec_k], [seller],
            f"{exec_n} informed {owner_name} that the customer will not proceed. Recorded reason: "
            f"{opp['closeReason']}.")
    elif opp["nextStepDate"]:
        acts.append({"date": opp["nextStepDate"], "type": "Meeting", "status": "Scheduled",
                     "subject": "Scheduled follow-up", "customers": [exec_k],
                     "contoso": [seller], "summary": f"Scheduled: {opp['nextStep']}",
                     "commitments": [], "openQuestions": [], "documents": []})
    return acts


# --------------------------------------------------------------------------- output

def render(payload) -> str:
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="verify files match a fresh generation")
    args = parser.parse_args(argv)
    files = build()
    mismatched = []
    for fname, payload in files.items():
        text = render(payload)
        path = DATA_DIR / fname
        if args.check:
            if not path.exists() or path.read_bytes() != text.encode("utf-8"):
                mismatched.append(fname)
        else:
            path.write_bytes(text.encode("utf-8"))
    if args.check:
        if mismatched:
            print("DATA OUT OF DATE: " + ", ".join(mismatched))
            return 1
        print("DATA OK: generated output matches data/*.json")
        return 0
    counts = {k: len(next(v for kk, v in p.items() if kk != "recordsAsOf")) for k, p in files.items()}
    print("Wrote " + ", ".join(f"{k} ({n})" for k, n in counts.items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
