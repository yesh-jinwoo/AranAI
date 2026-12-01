"""Initial ARAN AI database schema."""
from alembic import op
import sqlalchemy as sa

revision = "20261130_0001"
down_revision = None
branch_labels = None
depends_on = None

def upgrade() -> None:
    op.create_table("anonymous_sessions", sa.Column("id", sa.Uuid(), primary_key=True), sa.Column("secret_hash", sa.String(128), nullable=False, unique=True), sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")), sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")))
    op.create_table("incidents", sa.Column("id", sa.Uuid(), primary_key=True), sa.Column("owner_session_id", sa.Uuid(), sa.ForeignKey("anonymous_sessions.id", ondelete="CASCADE"), nullable=False), sa.Column("reference", sa.String(32), nullable=False, unique=True), sa.Column("status", sa.String(32), nullable=False), sa.Column("version", sa.Integer(), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")), sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")))
    op.create_index("ix_incidents_owner_session_id", "incidents", ["owner_session_id"])
    op.create_table("incident_fields", sa.Column("id", sa.Uuid(), primary_key=True), sa.Column("incident_id", sa.Uuid(), sa.ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False), sa.Column("field_key", sa.String(64), nullable=False), sa.Column("value", sa.JSON()), sa.Column("provenance", sa.String(32), nullable=False), sa.Column("confidence", sa.Float()), sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")), sa.UniqueConstraint("incident_id", "field_key", name="uq_incident_field_key"))
    op.create_table("messages", sa.Column("id", sa.Uuid(), primary_key=True), sa.Column("incident_id", sa.Uuid(), sa.ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False), sa.Column("client_message_id", sa.String(128)), sa.Column("role", sa.String(16), nullable=False), sa.Column("kind", sa.String(16), nullable=False), sa.Column("content", sa.Text(), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")), sa.UniqueConstraint("incident_id", "client_message_id", name="uq_incident_client_message"))
    op.create_index("ix_messages_incident_id", "messages", ["incident_id"])
    op.create_table("classification_assessments", sa.Column("id", sa.Uuid(), primary_key=True), sa.Column("incident_id", sa.Uuid(), sa.ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False), sa.Column("category_code", sa.String(64), nullable=False), sa.Column("confidence", sa.Float()), sa.Column("alternatives", sa.JSON()), sa.Column("model_version", sa.String(64)), sa.Column("confirmed_by_user", sa.Boolean(), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")))
    op.create_index("ix_classification_assessments_incident_id", "classification_assessments", ["incident_id"])
    op.create_table("evidence", sa.Column("id", sa.Uuid(), primary_key=True), sa.Column("incident_id", sa.Uuid(), sa.ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False), sa.Column("file_name", sa.String(255), nullable=False), sa.Column("storage_key", sa.String(512), nullable=False, unique=True), sa.Column("mime_type", sa.String(127), nullable=False), sa.Column("size_bytes", sa.Integer(), nullable=False), sa.Column("scan_status", sa.String(16), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")))
    op.create_index("ix_evidence_incident_id", "evidence", ["incident_id"])
    op.create_table("report_generations", sa.Column("id", sa.Uuid(), primary_key=True), sa.Column("incident_id", sa.Uuid(), sa.ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False), sa.Column("report_snapshot", sa.JSON(), nullable=False), sa.Column("generator_version", sa.String(64), nullable=False), sa.Column("generated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")))
    op.create_index("ix_report_generations_incident_id", "report_generations", ["incident_id"])

def downgrade() -> None:
    for index, table in (("ix_report_generations_incident_id", "report_generations"), ("ix_evidence_incident_id", "evidence"), ("ix_classification_assessments_incident_id", "classification_assessments"), ("ix_messages_incident_id", "messages"), ("ix_incidents_owner_session_id", "incidents")): op.drop_index(index, table_name=table)
    for table in ("report_generations", "evidence", "classification_assessments", "messages", "incident_fields", "incidents", "anonymous_sessions"): op.drop_table(table)
