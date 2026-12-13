"""Clinician-ordered follow-ups."""
from alembic import op
import sqlalchemy as sa

revision = "d19e4fc011ad"
down_revision = "10c66ccd2628"


def upgrade():
    op.create_table("followups", sa.Column("id",sa.Integer,primary_key=True),
        sa.Column("case_id",sa.Integer,sa.ForeignKey("cases.id"),nullable=False,unique=True),
        sa.Column("kind",sa.String(10),nullable=False),sa.Column("due_at",sa.DateTime,nullable=False),
        sa.Column("state",sa.String(10),nullable=False),sa.Column("value",sa.Text,nullable=False))


def downgrade():
    op.drop_table("followups")
