import os
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.pool import NullPool
from cryptography.fernet import Fernet

serverless = os.getenv("HUB_SERVERLESS") == "1" or os.getenv("VERCEL") == "1"


def database(url, cloud=False):
    if not url:
        raise RuntimeError("DATABASE_URL ausente.")
    parsed = make_url(url)
    if parsed.get_backend_name() in ("postgres", "postgresql"):
        parsed = parsed.set(drivername="postgresql+psycopg")
        if cloud and parsed.query.get("sslmode", "require") not in (
            "require",
            "verify-ca",
            "verify-full",
        ):
            raise RuntimeError("Use TLS para o PostgreSQL.")
        if cloud or (parsed.host or "").endswith(".neon.tech"):
            parsed = parsed.update_query_dict(
                {"sslmode": parsed.query.get("sslmode", "require")}
            )
        return create_engine(
            parsed,
            poolclass=NullPool,
            hide_parameters=True,
            connect_args={"connect_timeout": 8, "prepare_threshold": None},
        )
    if cloud:
        raise RuntimeError("DATABASE_URL precisa apontar para PostgreSQL.")
    return create_engine(parsed, hide_parameters=True)


def configured_key():
    try:
        return Fernet(os.environ["HUB_KEY"].encode("ascii"))
    except (KeyError, ValueError, UnicodeError) as exc:
        raise RuntimeError("Configure HUB_KEY no formato Fernet.") from exc


def hosts():
    fallback = "" if serverless else "localhost:8080,127.0.0.1:8080"
    return {
        v.strip().lower()
        for v in os.getenv("HUB_HOSTS", fallback).split(",")
        if v.strip()
    }
