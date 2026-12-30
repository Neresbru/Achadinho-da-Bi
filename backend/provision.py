"""Run from a trusted workstation against an empty PostgreSQL database."""

import argparse
import getpass
import os
import re
from pathlib import Path

from cryptography.fernet import Fernet
from sqlalchemy import create_engine, select, text, update, insert
from sqlalchemy.engine import URL

from .db import (
    account,
    engine,
    integrations,
    upload_parts,
    login_limits,
    markets,
    media_files,
    meta,
    migrate,
    password,
    roles,
    sessions,
    settings,
    user_roles,
    users,
)
from .runtime import configured_key


def copy_existing(c, folder, name, new_password, key):
    sqlite_path = folder / "hub.db"
    if not sqlite_path.is_file():
        raise ValueError("Banco de origem não encontrado.")
    source = create_engine(URL.create("sqlite", database=str(sqlite_path)))
    try:
        with source.connect() as old:
            old.exec_driver_sql("PRAGMA query_only=ON")
            old.exec_driver_sql("BEGIN")
            admin = old.scalar(
                select(users.c.id)
                .join(user_roles)
                .where(
                    users.c.name == name,
                    user_roles.c.role == "Administrador",
                    users.c.active == 1,
                )
            )
            if not admin:
                raise ValueError("Informe o nome de um administrador ativo da origem.")
            files = set()
            from sqlalchemy import inspect

            for t in meta.sorted_tables:
                if t.name == "search_items" and not inspect(old).has_table(t.name):
                    continue
                if t in (sessions, login_limits, media_files, upload_parts):
                    continue
                for row in old.execute(select(t)).mappings():
                    obj = dict(row)
                    files.update(re.findall(r"/media/([a-f0-9]{32}\.png)", str(obj)))
                    if t is users and obj["id"] == admin:
                        obj["hash"] = password.hash(new_password)
                    if t is integrations and obj["secret"]:
                        source_key = (
                            os.getenv("HUB_SOURCE_KEY")
                            or (folder / "master.key").read_bytes()
                        )
                        original = Fernet(source_key).decrypt(obj["secret"].encode())
                        obj["secret"] = key.encrypt(original).decode()
                    if t in (roles, markets, settings) and c.scalar(
                        select(t.c.id).where(t.c.id == obj["id"])
                    ):
                        c.execute(update(t).where(t.c.id == obj["id"]).values(**obj))
                    else:
                        c.execute(insert(t).values(**obj))
            for filename in files:
                path = folder / filename
                if path.is_symlink() or not path.is_file():
                    raise ValueError(
                        "Imagem ausente ou inválida. Confira o backup de origem."
                    )
                c.execute(
                    insert(media_files).values(id=filename, body=path.read_bytes())
                )
            return len(files)
    finally:
        source.dispose()


def initialize(name, new_password, folder=None):
    if engine is None or engine.dialect.name != "postgresql":
        raise ValueError("Exige DATABASE_URL PostgreSQL.")
    if engine.url.query.get("sslmode") not in ("require", "verify-ca", "verify-full"):
        raise ValueError("Use sslmode=require ou mais restritivo.")
    key = configured_key()
    name = name.strip().lower()
    if (
        not 2 <= len(name) <= 80
        or not 16 <= len(new_password) <= 256
        or name == new_password.lower()
    ):
        raise ValueError("Use nome de 2 a 80 caracteres e senha exclusiva de 16 a 256.")
    migrate()
    with engine.begin() as c:
        c.execute(text("SELECT pg_advisory_xact_lock(72359001)"))
        if c.scalar(select(users.c.id).limit(1)):
            raise ValueError("Já existem usuários. Inicialização recusada.")
        if folder is not None:
            return copy_existing(c, Path(folder).resolve(), name, new_password, key)
        account(c, name, new_password, "Administrador")
        return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--admin", required=True)
    parser.add_argument("--import-local", type=Path)
    args = parser.parse_args()
    pw = os.environ.pop("HUB_INITIAL_PASSWORD", None)
    if not pw:
        pw = getpass.getpass("Nova senha de produção (mínimo 16 caracteres): ")
        if pw != getpass.getpass("Repita a senha: "):
            raise SystemExit("As senhas não coincidem.")
    try:
        count = initialize(args.admin, pw, args.import_local)
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    except Exception:
        raise SystemExit(
            "Falha ao inicializar. Confira conexão, migrations, arquivos e chaves. Nenhuma credencial foi exibida."
        ) from None
    print(f"Inicialização concluída. Imagens transferidas: {count}.")
