"""User accounts."""

import sqlalchemy as sa
from alembic import op

from trusttrace.db.tables import UtcTime

revision = "0003"
down_revision = "0002"


def upgrade():
    op.create_table(
        "users",
        *(sa.Column(c, sa.Text, nullable=False) for c in ("username", "password_hash", "role")),
        sa.Column("active", sa.Boolean, nullable=False), sa.Column("token_version", sa.Integer, nullable=False),
        sa.Column("created_at", UtcTime, nullable=False), sa.PrimaryKeyConstraint("username", name="pk_users"),
        sa.CheckConstraint("role IN ('viewer', 'analyst', 'admin')", name="ck_users_role"))


def downgrade():
    op.drop_table("users")
