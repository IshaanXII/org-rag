import argparse
import logging

from sqlalchemy import select

from . import models
from .config import settings
from .db import Base, SessionLocal, engine
from .security import hash_password

logger = logging.getLogger(__name__)

DEFAULT_DEPARTMENTS = [
    (
        "Human Resources",
        "hr",
        "chroma",
        "Leave, benefits, payroll coordination, onboarding, performance, and employee policies.",
    ),
    (
        "Finance & Accounts",
        "finance",
        "qdrant",
        "Budgets, expenses, payroll records, invoices, taxation, audits, and financial reports.",
    ),
    (
        "Legal & Compliance",
        "legal",
        "pgvector",
        "Contracts, court cases, regulatory compliance, privacy, and corporate risk.",
    ),
    (
        "Information Technology",
        "it",
        "qdrant",
        "Infrastructure, security, VPN and access requests, software, and IT support.",
    ),
    (
        "Operations",
        "operations",
        "pgvector",
        "Procurement, vendors, logistics, facilities, travel, and operational procedures.",
    ),
    (
        "Marketing",
        "marketing",
        "chroma",
        "Brand guidelines, campaigns, market research, content, and communications.",
    ),
    (
        "Sales",
        "sales",
        "chroma",
        "Pricing, proposals, pipeline, customer accounts, and sales enablement.",
    ),
]

DEMO_USERS = [
    (
        "employee@company.com",
        "Avery Employee",
        "Employee123!",
        "employee",
        [],
    ),
    (
        "hr.member@company.com",
        "Hannah HR",
        "Member123!",
        "employee",
        ["hr"],
    ),
    (
        "finance.member@company.com",
        "Farah Finance",
        "Member123!",
        "employee",
        ["finance"],
    ),
    (
        "legal.member@company.com",
        "Liam Legal",
        "Member123!",
        "employee",
        ["legal"],
    ),
]


def seed_core(db) -> bool:
    """Create default departments and the administrator if missing. Returns True if admin created."""
    for name, slug, backend, description in DEFAULT_DEPARTMENTS:
        existing = db.scalar(select(models.Department).where(models.Department.slug == slug))
        if existing is None:
            db.add(
                models.Department(
                    name=name,
                    slug=slug,
                    backend=backend,
                    description=description,
                )
            )

    admin_email = settings.admin_email.strip().lower()
    admin = db.scalar(select(models.User).where(models.User.email == admin_email))
    admin_created = False
    if admin is None:
        admin = models.User(
            email=admin_email,
            full_name=settings.admin_name,
            hashed_password=hash_password(settings.admin_password),
            role="admin",
            is_active=True,
        )
        db.add(admin)
        admin_created = True

    db.commit()
    return admin_created


def seed_demo_users(db) -> None:
    for email, full_name, password, role, department_slugs in DEMO_USERS:
        if db.scalar(select(models.User).where(models.User.email == email)):
            continue
        departments = list(
            db.scalars(
                select(models.Department).where(models.Department.slug.in_(department_slugs))
            ).all()
        ) if department_slugs else []
        db.add(
            models.User(
                email=email,
                full_name=full_name,
                hashed_password=hash_password(password),
                role=role,
                departments=departments,
            )
        )
    db.commit()


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed the OrgRAG database.")
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Also create demo users (employee + three department members).",
    )
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        admin_created = seed_core(db)
        if args.demo:
            seed_demo_users(db)

    print("Seed complete.")
    print(f"  Admin: {settings.admin_email}")
    if admin_created:
        print(f"  Admin password: {settings.admin_password} (change this in production)")
    else:
        print("  Admin already existed; password unchanged.")
    if args.demo:
        print("  Demo users created (passwords in app/seed.py).")


if __name__ == "__main__":
    main()
