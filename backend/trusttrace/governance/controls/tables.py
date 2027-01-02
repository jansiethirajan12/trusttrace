"""Tables of control assurance. The database itself refuses that somebody confirms their own test or accepts their own evidence,
and a test without a period, with more cases than there were, or with a conclusion instead of numbers."""

from __future__ import annotations

import sqlalchemy as sa

from ...db.tables import metadata
from ..risk.tables import _decision, _texts, _to
from .model import WAYS

COUNTS = ("population", "passed", "failed", "unknown", "needed")

tests = sa.Table(
    "gov_control_tests",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    *_texts("org", "control", "aspect", "way", "procedure", "finding"),
    sa.Column("answers", sa.JSON, nullable=False),
    sa.Column("described", sa.JSON, nullable=False),
    sa.Column("period_start", sa.Date),
    sa.Column("period_end", sa.Date),
    *(sa.Column(c, sa.Integer) for c in COUNTS),
    *_texts("person"),
    sa.Column("day", sa.Date, nullable=False),
    *_texts("issue", empty=True),
    *_decision("gov_control_tests", "confirmed", "person"),
    _to("gov_control_tests", "control", "gov_control"),
    _to("gov_control_tests", "person", "gov_identity"),
    _to("gov_control_tests", "issue", "gov_issue"),
    sa.CheckConstraint(f"way IN ({', '.join(repr(w) for w in WAYS)})", name="way"),
    sa.CheckConstraint(
        "(aspect = 'design' AND period_start IS NULL AND period_end IS NULL AND "
        + " AND ".join(f"{c} IS NULL" for c in COUNTS)
        + ") OR (aspect = 'operation' AND period_start <= period_end AND period_end <= day AND "
        + " AND ".join(f"{c} IS NOT NULL" for c in COUNTS)
        + " AND passed >= 0 AND failed >= 0 AND unknown >= 0 AND passed + failed + unknown BETWEEN 1 AND population"
        + " AND period_start IS NOT NULL AND period_end IS NOT NULL)",
        name="aspect",
    ),
    sa.UniqueConstraint("org", "id", name="uq_gov_control_tests_org"),
)
sa.Index(
    "one_waiting_test",
    tests.c.org,
    tests.c.control,
    tests.c.aspect,
    unique=True,
    sqlite_where=sa.text("decided_by IS NULL"),
    postgresql_where=sa.text("decided_by IS NULL"),
)
test_evidence = sa.Table(
    "gov_test_evidence",
    metadata,
    sa.Column("org", sa.Text, primary_key=True),
    sa.Column("test", sa.Integer, primary_key=True, autoincrement=False),
    sa.Column("evidence", sa.Text, primary_key=True),
    _to("gov_test_evidence", "test", "gov_control_tests"),
    _to("gov_test_evidence", "evidence", "gov_evidence"),
)
submissions = sa.Table(
    "gov_submissions",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    *_texts("org", "evidence", "content"),
    *_texts("reference", "file_name", "sha256", empty=True),
    sa.Column("file_size", sa.Integer),
    sa.Column("file", sa.LargeBinary),
    *_texts("person"),
    sa.Column("day", sa.Date, nullable=False),
    *_texts("decided_by", "outcome", "remark", empty=True),
    sa.Column("decided_on", sa.Date),
    _to("gov_submissions", "evidence", "gov_evidence"),
    _to("gov_submissions", "person", "gov_identity"),
    _to("gov_submissions", "decided_by", "gov_identity"),
    sa.CheckConstraint("outcome IN ('accepted', 'incomplete', 'rejected')", name="outcome"),
    sa.CheckConstraint(
        "(decided_by IS NULL AND outcome IS NULL AND remark IS NULL AND decided_on IS NULL) OR "
        "(decided_by IS NOT NULL AND outcome IS NOT NULL AND remark IS NOT NULL AND decided_on IS NOT NULL)",
        name="complete",
    ),
    sa.CheckConstraint("decided_by IS NULL OR decided_by <> person", name="own_work"),
    sa.CheckConstraint("reference IS NOT NULL OR file IS NOT NULL", name="something"),
    sa.CheckConstraint(
        "(file IS NULL) = (file_name IS NULL) AND (file IS NULL) = (sha256 IS NULL) AND (file IS NULL) = (file_size IS NULL)",
        name="file",
    ),
)
sa.Index(
    "one_waiting_submission",
    submissions.c.org,
    submissions.c.evidence,
    unique=True,
    sqlite_where=sa.text("decided_by IS NULL"),
    postgresql_where=sa.text("decided_by IS NULL"),
)
fixes = sa.Table(
    "gov_fixes",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    *_texts("org", "issue", "what", "person"),
    sa.Column("day", sa.Date, nullable=False),
    sa.Column("tests_then", sa.Integer, nullable=False),
    _to("gov_fixes", "issue", "gov_issue"),
    _to("gov_fixes", "person", "gov_identity"),
)
TABLES = [tests, test_evidence, submissions, fixes]
