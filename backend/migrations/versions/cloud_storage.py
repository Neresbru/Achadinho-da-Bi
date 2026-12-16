"""Durable authenticated images and shared login throttling."""

from alembic import op
from backend.db import media_files, login_limits, upload_parts

revision = "002"
down_revision = "001"


def upgrade():
    for t in (media_files, login_limits, upload_parts):
        t.create(op.get_bind(), checkfirst=True)


def downgrade():
    for t in (upload_parts, login_limits, media_files):
        t.drop(op.get_bind(), checkfirst=True)
