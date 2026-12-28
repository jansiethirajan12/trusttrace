"""Planned projects."""

import sqlalchemy as sa
from alembic import op

from trusttrace.db.tables import UtcTime

revision = "0004"
down_revision = "0003"


def upgrade():
    op.create_table(
        "projects",
        sa.Column("snapshot_id", sa.Integer, nullable=False), sa.Column("id", sa.Text, nullable=False),
        sa.Column("position", sa.Integer, nullable=False),
        *(sa.Column(c, sa.Text, nullable=False) for c in ("name", "kind", "owner", "summary")),
        sa.Column("go_live", UtcTime, nullable=False), sa.Column("change", sa.JSON, nullable=False),
        sa.Column("evidence", sa.JSON, nullable=False),
        sa.PrimaryKeyConstraint("snapshot_id", "id", name="pk_projects"),
        sa.ForeignKeyConstraint(["snapshot_id"], ["snapshots.id"], name="fk_projects_snapshot_id"),
        sa.ForeignKeyConstraint(["snapshot_id", "owner"], ["nodes.snapshot_id", "nodes.id"], name="fk_projects_owner"))


def downgrade():
    op.drop_table("projects")
