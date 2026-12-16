from alembic import op
from backend.db import meta, roles, markets, settings

revision = "001"
down_revision = None


def upgrade():
    c = op.get_bind()
    meta.create_all(c)
    for t, values in [
        (roles, ["Administrador", "Operador"]),
        (markets, ["Shopee", "Amazon", "Magalu"]),
    ]:
        for v in values:
            c.execute(t.insert().values(id=v, name=v))
    c.execute(
        settings.insert().values(
            id="config",
            data={"limite": 3, "horas": 24, "pesos": [25, 25, 15, 15, 10, 10]},
        )
    )


def downgrade():
    meta.drop_all(op.get_bind())
