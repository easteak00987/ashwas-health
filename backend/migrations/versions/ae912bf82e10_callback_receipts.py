"""Durable AppLink callback deduplication."""
from alembic import op
import sqlalchemy as sa

revision = "ae912bf82e10"
down_revision = "7c280abb21da"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("inbound_receipts",
                    sa.Column("digest", sa.String(64), primary_key=True),
                    sa.Column("created_at", sa.DateTime(), nullable=False))


def downgrade():
    op.drop_table("inbound_receipts")
