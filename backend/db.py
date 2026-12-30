import os, time, secrets, hashlib
from pathlib import Path
from sqlalchemy import (
    create_engine,
    MetaData,
    Table,
    Column as C,
    String,
    Integer,
    BigInteger,
    Numeric,
    JSON,
    ForeignKey,
    UniqueConstraint,
    event,
    select,
    insert,
    delete,
    update,
)
from argon2 import PasswordHasher
from cryptography.fernet import Fernet

from sqlalchemy import LargeBinary
from .runtime import serverless, database, configured_key

root = Path(os.getenv("HUB_DATA", "data")).resolve()
if not serverless:
    root.mkdir(exist_ok=True, parents=True)
    engine = database(
        os.getenv("DATABASE_URL") or "sqlite:///" + (root / "hub.db").as_posix()
    )
else:
    try:
        engine = database(os.getenv("DATABASE_URL"), cloud=True)
        configured_key()
    except Exception:
        # Configuration failures must never cause SQLite or local key fallback.
        engine = None

if engine is not None and engine.dialect.name == "sqlite":

    @event.listens_for(engine, "connect")
    def configure(conn, _):
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA busy_timeout=10000")


meta = MetaData()
now = lambda: int(time.time())
uid = lambda: secrets.token_hex(16)
digest = lambda s: hashlib.sha256(s.encode()).hexdigest()
password = PasswordHasher()


def table(name, *cols):
    return Table(
        name,
        meta,
        C("id", String, primary_key=True, default=uid),
        C("created", BigInteger, nullable=False, default=now),
        C("updated", BigInteger, default=now, onupdate=now),
        *cols,
    )


def ref(name, target, **kw):
    return C(
        name, String, ForeignKey(target + ".id", ondelete="CASCADE"), index=True, **kw
    )


def field(name):
    return C(name, String, nullable=False)


def payload():
    return C("data", JSON, nullable=False, default=dict)


roles = table("roles", field("name"))
users = table(
    "users",
    C("name", String, unique=True, nullable=False),
    field("hash"),
    C("active", Integer, default=1),
)
user_roles = table(
    "user_roles", ref("user", "users", unique=True), ref("role", "roles")
)
sessions = table("user_sessions", ref("user", "users"), C("expires", BigInteger))
markets = table("marketplaces", field("name"))
integrations = table("marketplace_integrations", C("secret", String), payload())
settings = table("system_settings", payload())
upload_parts = table(
    "upload_parts",
    ref("owner", "users", unique=True),
    C("body", LargeBinary, nullable=False),
)
media_files = table("media_files", C("body", LargeBinary, nullable=False))
login_limits = table(
    "login_limits",
    C("hits", Integer, nullable=False),
    C("expires", BigInteger, index=True, nullable=False),
)


def scoped(name, *cols):
    return table(
        name,
        C("space", String, index=True, nullable=False),
        ref("actor", "users"),
        payload(),
        *cols,
    )


products = scoped(
    "products",
    ref("market", "marketplaces"),
    field("name"),
    C("external", String),
    C("url", String),
    C("price", Numeric(14, 2)),
    C("status", String, index=True),
    C("revision", Integer, default=1),
    *(UniqueConstraint("space", "market", key) for key in ("external", "url", "name")),
)
search_items = scoped(
    "search_items",
    C("execution", String, index=True, nullable=False),
    C("discarded", Integer, index=True, nullable=False),
)
records = {"search_items": search_items}
for name in (
    "affiliate_accounts search_profiles search_executions categories marketing_templates campaigns click_events commissions import_batches import_errors synchronization_jobs integration_logs audit_logs"
).split():
    records[name] = scoped(name)
for name in (
    "product_images product_prices product_reviews product_approvals product_favorites affiliate_links marketing_contents marketing_versions marketing_assets campaign_products publications"
).split():
    records[name] = scoped(name, ref("product", "products", nullable=False))


def cipher():
    if serverless:
        return configured_key()
    key = os.getenv("HUB_KEY")
    if not key:
        path = root / "master.key"
        if not path.exists():
            with path.open("xb") as f:
                f.write(Fernet.generate_key())
            path.chmod(0o600)
        key = path.read_bytes()
    return Fernet(key)


def migrate():
    from alembic.config import Config
    from alembic.command import upgrade

    cfg = Config()
    cfg.set_main_option("script_location", str(Path(__file__).parent / "migrations"))
    upgrade(cfg, "head")


def account(c, name, pw, role="Operador", reset=False):
    name = name.strip().lower()
    if (
        not 2 <= len(name) <= 80
        or not 10 <= len(pw) <= 256
        or role not in ("Administrador", "Operador")
    ):
        raise ValueError("Use usuário de 2 a 80 caracteres e senha de 10 a 256.")
    ident = c.scalar(select(users.c.id).where(users.c.name == name))
    if reset:
        if not ident:
            raise ValueError("Usuário desconhecido.")
        c.execute(
            update(users).where(users.c.id == ident).values(hash=password.hash(pw))
        )
        c.execute(delete(sessions).where(sessions.c.user == ident))
    else:
        if ident:
            raise ValueError("Usuário já existe.")
        ident = uid()
        c.execute(insert(users).values(id=ident, name=name, hash=password.hash(pw)))
        c.execute(insert(user_roles).values(user=ident, role=role))
    return ident


if __name__ == "__main__":
    import sys, getpass

    migrate()
    if len(sys.argv) > 1:
        action, name = sys.argv[1:]
        with engine.begin() as c:
            if action == "admin" and c.scalar(select(users.c.id)):
                raise SystemExit("Já existe um administrador.")
            if action not in ("admin", "recuperar"):
                raise SystemExit("Use admin ou recuperar.")
            ident = account(
                c,
                name,
                getpass.getpass("Senha nova (mínimo 10): "),
                "Administrador",
                action == "recuperar",
            )
            c.execute(
                insert(records["audit_logs"]).values(
                    space="real", actor=ident, data={"ação": action + " local"}
                )
            )
            print("Conta atualizada.")
