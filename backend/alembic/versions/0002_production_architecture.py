"""Production architecture: audit, idempotency, files, devices, LGPD and messaging.

Revision ID: 0002_production_architecture
Revises: 0001_initial
"""
from alembic import op

from app.db.base import Base
from app.models import entities  # noqa: F401

revision = "0002_production_architecture"
down_revision = "0001_initial"
branch_labels = None
depends_on = None

TABLES = [
    "audit_logs",
    "webhook_events",
    "idempotency_records",
    "file_assets",
    "device_tokens",
    "consent_records",
    "data_subject_requests",
    "email_verification_tokens",
    "login_attempts",
    "broadcast_campaigns",
    "broadcast_recipients",
    "outbox_events",
]


def upgrade() -> None:
    bind = op.get_bind()
    for name in TABLES:
        Base.metadata.tables[name].create(bind=bind, checkfirst=True)


def downgrade() -> None:
    bind = op.get_bind()
    for name in reversed(TABLES):
        Base.metadata.tables[name].drop(bind=bind, checkfirst=True)
