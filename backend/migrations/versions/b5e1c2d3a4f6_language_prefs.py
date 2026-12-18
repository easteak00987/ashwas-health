"""Message language per phone number (bn, banglish, en)."""
from alembic import op
import sqlalchemy as sa

revision = "b5e1c2d3a4f6"
down_revision = "ae912bf82e10"


def upgrade():
    op.create_table("language_prefs", sa.Column("phone", sa.Text, primary_key=True),
                    sa.Column("lang", sa.String(8), nullable=False))


def downgrade():
    op.drop_table("language_prefs")
