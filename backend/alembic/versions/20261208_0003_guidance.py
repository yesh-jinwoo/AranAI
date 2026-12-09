"""Curated reporting guidance and confirmed evidence metadata."""

from alembic import op
import sqlalchemy as sa

revision = "20261208_0003"
down_revision = "20261207_0002"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("evidence", sa.Column("analysis", sa.JSON(), nullable=True))
    op.create_table(
        "knowledge_sources",
        sa.Column("id", sa.String(80), primary_key=True),
        sa.Column("url", sa.Text(), nullable=False, unique=True),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("publisher", sa.Text(), nullable=False),
        sa.Column("verified", sa.Date(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("checksum", sa.String(64), nullable=False),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
    )
    op.create_table(
        "knowledge_chunks",
        sa.Column("id", sa.String(100), primary_key=True),
        sa.Column(
            "source_id",
            sa.String(80),
            sa.ForeignKey("knowledge_sources.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("topic", sa.String(32), nullable=False),
        sa.Column("heading", sa.Text(), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("terms", sa.Text(), nullable=False),
        sa.Column("categories", sa.JSON(), nullable=False),
    )
    op.create_index("ix_knowledge_chunks_topic", "knowledge_chunks", ["topic"])
    op.create_index("ix_knowledge_chunks_source_id", "knowledge_chunks", ["source_id"])
    if op.get_bind().dialect.name == "postgresql":
        op.execute(
            "CREATE INDEX ix_knowledge_search ON knowledge_chunks USING gin(to_tsvector('simple', terms))"
        )


def downgrade():
    op.drop_table("knowledge_chunks")
    op.drop_table("knowledge_sources")
    op.drop_column("evidence", "analysis")
