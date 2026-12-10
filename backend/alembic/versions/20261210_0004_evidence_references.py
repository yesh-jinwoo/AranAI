"""Add stable EVID-xxx reference codes on evidence and monotonic sequence on incidents."""

from alembic import op
import sqlalchemy as sa

revision = "20261210_0004"
down_revision = "20261208_0003"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "incidents",
        sa.Column("next_evidence_seq", sa.Integer(), server_default="1", nullable=False),
    )
    op.add_column(
        "evidence",
        sa.Column("reference_code", sa.String(16), nullable=True),
    )
    op.create_unique_constraint(
        "uq_evidence_incident_reference",
        "evidence",
        ["incident_id", "reference_code"],
    )

    conn = op.get_bind()
    rows = conn.execute(
        sa.text("SELECT id, incident_id FROM evidence ORDER BY incident_id, created_at ASC, id ASC")
    ).fetchall()
    counters: dict[str, int] = {}
    for row in rows:
        inc_key = str(row.incident_id)
        seq = counters.get(inc_key, 1)
        counters[inc_key] = seq + 1
        conn.execute(
            sa.text("UPDATE evidence SET reference_code = :code WHERE id = :id"),
            {"code": f"EVID-{seq:03d}", "id": row.id},
        )
    for inc_key, next_seq in counters.items():
        conn.execute(
            sa.text("UPDATE incidents SET next_evidence_seq = :seq WHERE id = :id"),
            {"seq": next_seq, "id": inc_key},
        )


def downgrade():
    op.drop_constraint("uq_evidence_incident_reference", "evidence", type_="unique")
    op.drop_column("evidence", "reference_code")
    op.drop_column("incidents", "next_evidence_seq")
