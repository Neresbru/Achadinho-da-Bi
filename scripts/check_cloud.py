"""Integration test for an empty disposable loopback PostgreSQL instance with TLS."""

import os, secrets, sys, tempfile, subprocess, base64
from pathlib import Path
from sqlalchemy.engine import make_url
from fastapi.testclient import TestClient

url = os.environ["HUB_TEST_DATABASE_URL"]
assert make_url(url).host == "127.0.0.1"
os.environ.update(
    DATABASE_URL=url,
    VERCEL="1",
    HUB_SERVERLESS="1",
    HUB_HOSTS="achadinho-da-bi.vercel.app",
)
from api.handler import app
from backend.db import (
    engine,
    select,
    users,
    settings,
    meta,
    media_files,
    integrations,
    cipher,
    migrate,
)
from backend.provision import initialize
from sqlalchemy import inspect, text

assert not inspect(engine).get_table_names(), "Use um banco de teste vazio."
secret = secrets.token_urlsafe(30)
headers = {"X-Hub": "1", "Origin": "https://achadinho-da-bi.vercel.app"}
client = TestClient(app, base_url=headers["Origin"], headers=headers)


def post(route, code=200, **data):
    r = client.post("/api/" + route, json=data)
    assert r.status_code == code, (route, r.status_code, r.text[:150])
    return r.json()


with client:
    assert client.get("/api/health").status_code == 503
    initialize("bi", secret)
    migrate()
    assert client.get("/api/health").status_code == 200
    assert (
        client.get("/api/handler?__hub_path=/api/health").json()["database"]
        == "connected"
    )
    assert (
        client.get("/api/health", headers={"host": "invalid.test"}).status_code == 403
    )
    assert client.get("/").status_code == 404
    assert client.get("/api/cron").status_code == 401
    assert client.get(
        "/api/cron", headers={"Authorization": "Bearer " + os.environ["CRON_SECRET"]}
    ).json() == {"executed": 0}
    post("state", 401)
    post("login", 401, name="admin", password="admin")
    assert (
        client.post(
            "/api/login", json={}, headers={"Origin": "https://outside.invalid"}
        ).status_code
        == 403
    )
    r = client.post(
        "/api/handler?__hub_path=/api/login", json=dict(name="bi", password=secret)
    )
    assert r.status_code == 200 and "secure" in r.headers["set-cookie"].lower()
    assert post("state")["user"]["role"] == "Administrador"
    img = (
        "data:image/png;base64,"
        + base64.b64encode(Path("frontend/public/small.png").read_bytes()).decode()
    )
    raw = dict(
        nome="Produto de teste",
        preco="35",
        marketplace="Amazon",
        imagem=img,
        disponibilidade="Disponível",
    )
    import json

    wire = json.dumps({"data": raw}).encode() + b" " * 4100000
    hdr = {"content-type": "application/octet-stream"}
    first = client.post("/api/parts/manual", content=wire[:4000000], headers=hdr)
    assert first.status_code == 200
    hdr["X-Hub-Part"] = first.json()["part"]
    last = client.post("/api/parts/manual", content=wire[4000000:], headers=hdr)
    assert last.status_code == 200
    pid = last.json()
    assert (
        client.post(
            "/api/parts/manual", content=wire[4000000:], headers=hdr
        ).status_code
        == 409
    )
    post("asset", id=pid, image=img, revision=1)
    engine.dispose()
    p = post("state")["products"][0]
    for path in (p["imagem"], p["arte"]):
        assert client.get(path).content.startswith(b"\x89PNG")
        assert (
            client.get("/api/handler", params={"__hub_path": path}).status_code == 200
        )
    post("profile", data={"nome": "Regra", "ativo": True})
    post("task", value=1, unit="Hora", start="2025-01-01T00:00", active=True)
    for expected in (1, 0):
        assert (
            client.get(
                "/api/cron",
                headers={"Authorization": "Bearer " + os.environ["CRON_SECRET"]},
            ).json()["executed"]
            == expected
        )
    from unittest.mock import patch
    from backend import affiliate

    post("integration", name="Shopee", action="Salvar", appId="123", secret="test-only")
    with patch.object(
        affiliate,
        "graphql",
        return_value={
            "productOfferV2": {
                "nodes": [
                    dict(
                        itemId=456,
                        shopId=123,
                        productName="Produto PostgreSQL",
                        priceMin="10.00",
                        priceDiscountRate=15,
                        offerLink="https://s.shopee.com.br/test",
                    )
                ]
            }
        },
    ):
        assert post("integration", name="Shopee", action="Testar") == "Conectada"
        preview = post("lookup", url="https://shopee.com.br/product/123/456")
        preview.pop("notice")
        offer = post("manual", receipt=preview.pop("receipt"), data=preview)
        post("profile", data=dict(nome="Busca PG", markets=["Shopee"], ativo=True))
        assert post("refresh", summary=True)["existing"] == 1
        with patch.object(
            affiliate,
            "graphql",
            return_value={
                "productOfferV2": {
                    "nodes": [
                        dict(
                            shopId=999,
                            itemId=888,
                            priceMin="13.90",
                            productName="Busca agendada",
                        )
                    ]
                }
            },
        ):
            post("task", value=2, unit="Hora", start="2025-01-01T00:01", active=True)
            assert (
                client.get(
                    "/api/cron",
                    headers={"Authorization": "Bearer " + os.environ["CRON_SECRET"]},
                ).json()["executed"]
                == 1
            )
            assert post("refresh", summary=True)["existing"] == 1
    engine.dispose()
    assert len([x for x in post("state")["products"] if x["externo"] == "999:888"]) == 1
    saved = next(x for x in post("state")["products"] if x["id"] == offer)
    assert (
        saved["externo"] == "123:456"
        and saved["desconto"] == 15
        and saved["afiliado"] == preview["afiliado"]
        and saved["confirmado"]
        and saved["linkOficial"]
    )
    history = post("searchHistory")["rows"]
    assert history and post("state")["task"]["trigger"]
    assert any(post("searchHistory", execution=r["execution"])["rows"] for r in history)
    print("Histórico de buscas e acionamento externo no PostgreSQL OK")
    print("Persistência da oferta Shopee OK")
    post("user", name="operador", password=secret, role="Operador")
    post("logout")
    assert client.get(p["imagem"]).status_code == 401
    post("login", name="operador", password=secret)
    post("config", 400)
    assert "integrations" not in post("state")
    try:
        initialize("bi", secret)
    except ValueError:
        pass
    else:
        raise AssertionError("Bootstrap repetido")
    assert not Path(os.environ["HUB_DATA"]).exists()
    print(
        "PostgreSQL TLS, migrations, health, roteamento, login, mídia, cron e permissões OK"
    )

# Second test in its own schema. No real customer records are used.
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
    env = dict(
        os.environ,
        DATABASE_URL="",
        HUB_DATA=folder,
        HUB_KEY="",
        VERCEL="",
        HUB_SERVERLESS="",
    )
    subprocess.run(
        [
            sys.executable,
            "-c",
            """
from backend.db import *
from backend.service import Hub
import base64
migrate()
with engine.begin() as c:
    who=account(c,"bi","dev-test-local","Administrador")
    hub=Hub(c,dict(id=who,role="Administrador"),"real")
    hub.save(dict(nome="Produto migrado",marketplace="Shopee",preco="30",imagem="data:image/png;base64,"+base64.b64encode(Path("frontend/public/small.png").read_bytes()).decode()))
    hub.integration(dict(action="Salvar",name="Shopee",appId="123",secret="test-placeholder"))
""",
        ],
        env=env,
        check=True,
    )
    from sqlalchemy import event

    with engine.begin() as c:
        c.execute(text("CREATE SCHEMA import_test"))

    @event.listens_for(engine, "connect")
    def scope(conn, record):
        conn.execute("SET search_path TO import_test")
        conn.commit()

    assert initialize("bi", secret, folder) == 1
    with engine.connect() as c:
        assert c.scalar(select(media_files.c.id))
        assert (
            cipher().decrypt(c.scalar(select(integrations.c.secret)).encode())
            == b'["123", "test-placeholder"]'
        )
    post("login", 401, name="bi", password="dev-test-local")
    post("login", name="bi", password=secret)
    assert post("state")["products"][0]["nome"] == "Produto migrado"
    print("Importação SQLite, troca de senha, imagem e recriptografia OK")
