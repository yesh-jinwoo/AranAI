"""Add durable report reference, revision, lifecycle status, and approval timestamp on report_generations."""

from datetime import datetime
from alembic import op
import sqlalchemy as sa

revision = "20261212_0005"
down_revision = "20261210_0004"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("report_generations", sa.Column("report_reference", sa.String(32), nullable=True))
    op.add_column("report_generations", sa.Column("report_revision", sa.Integer(), server_default="1", nullable=False))
    op.add_column("report_generations", sa.Column("lifecycle_status", sa.String(32), server_default="draft", nullable=False))
    op.add_column("report_generations", sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True))
    op.create_unique_constraint("uq_report_generations_reference", "report_generations", ["report_reference"])
    op.create_index("ix_report_generations_incident_version", "report_generations", ["incident_id", "generator_version"])

    conn = op.get_bind()
    rows = conn.execute(
        sa.text(
            "SELECT id, generator_version, report_snapshot, generated_at "
            "FROM report_generations ORDER BY generated_at ASC, id ASC"
        )
    ).fetchall()
    for row in rows:
        snap = row.report_snapshot if isinstance(row.report_snapshot, dict) else {}
        if row.generator_version == "phase6-review-v1":
            year = (row.generated_at.year if row.generated_at else 2026)
            ref = snap.get("reportReference") or f"ARAN-RPT-{year}-{str(row.id).replace('-', '')[:6].upper()}"
            rev = int(snap.get("reportRevision") or 1)
            status = str(snap.get("lifecycleState") or "draft")
            raw_app = snap.get("approvedAt")
            app_dt = datetime.fromisoformat(raw_app) if isinstance(raw_app, str) and raw_app else None
            conn.execute(
                sa.text(
                    "UPDATE report_generations "
                    "SET report_reference = :ref, report_revision = :rev, lifecycle_status = :status, approved_at = :app "
                    "WHERE id = :id"
                ),
                {"ref": ref, "rev": rev, "status": status, "app": app_dt, "id": row.id},
            )


def downgrade():
    op.drop_index("ix_report_generations_incident_version", table_name="report_generations")
    op.drop_constraint("uq_report_generations_reference", "report_generations", type_="unique")
    op.drop_column("report_generations", "approved_at")
    op.drop_column("report_generations", "lifecycle_status")
    op.drop_column("report_generations", "report_revision")
    op.drop_column("report_generations", "report_reference")
