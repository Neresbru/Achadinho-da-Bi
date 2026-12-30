"""Individual observations. Existing catalogs and search summaries are unchanged."""

from alembic import op
from backend.db import search_items

revision = "003"
down_revision = "002"


def upgrade():
    search_items.create(op.get_bind(), checkfirst=True)


def downgrade():
    raise RuntimeError("Preserve o histórico. A reversão exige planejamento manual.")
