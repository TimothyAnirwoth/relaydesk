"""Add customer access to tickets and messages.

Revision ID: 0003_customer_portal
Revises: 0002_ticket_workflows
"""
from alembic import op
import sqlalchemy as sa

revision = "0003_customer_portal"
down_revision = "0002_ticket_workflows"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("tickets", sa.Column("requester_name", sa.String(length=160), nullable=True))
    op.add_column("tickets", sa.Column("requester_email", sa.String(length=320), nullable=True))
    op.add_column("tickets", sa.Column("access_token_hash", sa.String(length=64), nullable=True))
    op.create_index("ix_tickets_requester_email", "tickets", ["requester_email"])
    op.create_unique_constraint("uq_tickets_access_token_hash", "tickets", ["access_token_hash"])
    op.alter_column("ticket_messages", "author_id", existing_type=sa.UUID(), nullable=True)
    op.add_column("ticket_messages", sa.Column("author_name", sa.String(length=160), nullable=True))
    op.add_column("ticket_messages", sa.Column("author_email", sa.String(length=320), nullable=True))


def downgrade() -> None:
    op.drop_column("ticket_messages", "author_email")
    op.drop_column("ticket_messages", "author_name")
    op.alter_column("ticket_messages", "author_id", existing_type=sa.UUID(), nullable=False)
    op.drop_constraint("uq_tickets_access_token_hash", "tickets", type_="unique")
    op.drop_index("ix_tickets_requester_email", table_name="tickets")
    op.drop_column("tickets", "access_token_hash")
    op.drop_column("tickets", "requester_email")
    op.drop_column("tickets", "requester_name")
