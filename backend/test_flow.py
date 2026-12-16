import tempfile, os

tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ.update(HUB_DATA=tmp.name, DATABASE_URL="", HUB_HOSTS="testserver")
from fastapi.testclient import TestClient
from .main import *

migrate()
with engine.begin() as c:
    account(c, "admin", "senha-teste-123", "Administrador")
    account(c, "operador", "senha-teste-123")
client = TestClient(app, headers={"x-hub": "1"})


def call(op, code=200, **kwargs):
    r = client.post("/api/" + op, json=kwargs)
    assert r.status_code == code, (op, r.text)
    return r.json()


def test_flow():
    call("state", 401)
    call("login", name="admin", password="senha-teste-123")
    raw = dict(
        nome="Teste",
        marketplace="Shopee",
        preco="19,99",
        original="30",
        disponibilidade="Disponível",
        afiliado="https://s.shopee.com.br/example?a=1&b=2",
        conta="Teste",
    )
    id = call("save", data=raw)
    call("save", 400, data=raw)
    call("save", 400, data={**raw, "afiliado": "https://shopee.com.br.fake.invalid/"})
    call("decide", ids=[id], status="Aprovado")
    text = call("generate", id=id, tone="Objetivo")[0]
    call("draft", id=id, text=text)
    v = call("state")["products"][0]["versao"]
    call("approve", 400, id=id, version=v)
    call("confirm", id=id)
    call("verify", id=id)
    call("approve", id=id, version=v)
    assert call("share", id=id, version=v).endswith(raw["afiliado"])
    assert not call("state")["publications"]
    call("publish", id=id, version=v)
    engine.dispose()
    assert len(call("state")["publications"]) == 1
    call("save", id=id, data={**raw, "preco": "18"})
    call("share", 400, id=id, version=v)
    call("save", id=id, data={**raw, "validade": "2020-01-01"})
    call("verify", 400, id=id)
    call("demo", space="demo")
    assert len(call("state", space="demo")["products"]) == 32
    item = next(p for p in call("state", space="demo")["products"] if p.get("pronto"))
    call("share", 400, space="demo", id=item["id"], version=item["versao"])
    call("publish", space="demo", id=item["id"], version=item["versao"])
    assert len(call("state")["publications"]) == 1
    call("clear", space="demo")
    assert len(call("state")["products"]) == 1
    result = call(
        "csv",
        csv="nome;marketplace;preco\nLivro;Amazon;40\nLivro;Amazon;40",
        confirm=True,
    )
    assert result[1]["status"] != "OK"
    call("integration", name="Shopee", action="Salvar", secret="segredo-exemplo")
    assert "segredo-exemplo" not in str(call("state"))
    call("login", name="operador", password="senha-teste-123")
    call("integration", 400, name="Shopee", action="Testar")
    assert "integrations" not in call("state")


def test_csrf_and_revocation():
    assert TestClient(app).post("/api/state", json={}).status_code == 403
    assert (
        client.post(
            "/api/state", json={}, headers={"Origin": "https://outside.invalid"}
        ).status_code
        == 403
    )
    call("login", name="admin", password="senha-teste-123")
    call("logout")
    call("state", 401)


def test_manual_management():
    call("login", name="admin", password="senha-teste-123")
    call(
        "save",
        400,
        data=dict(
            nome="Inválido",
            preco="1",
            marketplace="Amazon",
            imagem="data:image/png;base64,YQ==",
        ),
    )
    pid = call("save", data=dict(nome="Caderno", preco="17", marketplace="Amazon"))
    cid = call("campaign", data=dict(nome="Volta às aulas", produtos=[pid]))
    assert any(x["id"] == cid for x in call("state")["campaigns"])
    call(
        "report",
        csv="referencia;marketplace;cliques;vendas;valor;estado\nABC;Amazon;4;1;2,50;Confirmada",
    )
    assert call("state")["commissions"][0]["data"]["valor"] == "2.50"
    call("config", 400, data=dict(limite=3, horas=24, pesos=[1] * 6))
    assert (
        call("integration", name="Amazon", action="Testar")
        == "Aguardando implementação do conector"
    )


def test_rules_and_followup():
    call("login", name="admin", password="senha-teste-123")
    raw = dict(
        nome="Caneca de teste", marketplace="Magalu", preco="45", avaliacoes=1234
    )
    pid = call("save", data=raw)

    def item():
        return next(x for x in call("state")["products"] if x["id"] == pid)

    rule = {
        "nome": "Vendas",
        "ativo": True,
        "markets": ["Magalu", "Amazon"],
        "minSales": "100",
    }
    call("profile", 400, data={**rule, "maxSales": "99"})
    call("profile", 400, data={**rule, "min": "100", "max": "30"})
    rid = call("profile", data=rule)
    assert call("execute", id=rid) == 0
    assert not item()["rules"]
    raw["vendas"] = 101
    call("save", id=pid, data=raw)
    call(
        "profile",
        data={"nome": "Econômicos", "max": "50", "ativo": True, "markets": ["Magalu"]},
    )
    call("refresh")
    assert set(item()["rules"]) == {"Vendas", "Econômicos"}
    call("watch", id=pid)
    assert item()["favorito"] and item()["status"] == "Em análise"
    call("decide", ids=[pid], status="Rejeitado")
    call("save", id=pid, data=raw)
    assert item()["status"] == "Rejeitado"
    call("save", id=pid, data={**raw, "preco": "25"})
    assert item()["status"] == "Pendente" and item()["mudanca"]


def test_single_editor():
    call("login", name="admin", password="senha-teste-123")
    for url in (
        "http://shopee.com.br/x",
        "https://shopee.com.br.bad.invalid/x",
        "https://127.0.0.1/x",
        "file:///abc",
    ):
        call("lookup", 400, url=url)
    raw = call("lookup", url="https://shopee.com.br/p/test?ref=34")
    raw.update(
        nome="Relógio operacional",
        preco="80",
        original="100",
        disponibilidade="Disponível",
    )
    pid = call("manual", data=raw)
    assert call("lookup", url=raw["url"] + "&utm_source=abc") == {"id": pid}
    texts = call("generate", id=pid, tone="Objetivo", channel="Instagram Feed")
    assert len(set(texts)) == 3
    data = dict(
        id=pid, text=texts[0], channel="Instagram Feed", verified=True, revision=1
    )
    call("prepare", 400, **data)
    link = "https://s.shopee.com.br/abc?aff=a%2Bb&b=1"
    call("link", id=pid, revision=1, afiliado=link, conta="Loja")
    call("prepare", 400, **data)
    data["revision"] = 2
    prepared = call("prepare", **data)
    assert prepared["message"].endswith(link)
    call("copied", id=pid, version=prepared["version"])
    s = call("state")
    assert not any(x["product"] == pid for x in s["publications"])
    assert any(x["data"].get("ação") == "copied" for x in s["audit_logs"])
    call("publish", id=pid, version=prepared["version"])
    call(
        "manual",
        id=pid,
        revision=2,
        data={**raw, "preco": "81", "afiliado": link, "conta": "Loja"},
    )
    call("publish", 400, id=pid, version=prepared["version"])
    call("preferences", data={"nome": "Bi", "email": "bi@example.invalid"})
    assert call("state")["preferences"]["nome"] == "Bi"
    call("login", name="operador", password="senha-teste-123")
    assert not call("state")["preferences"]
    call("editUser", 400, id=pid, name="teste", role="Administrador")


def test_schedule():
    from .scheduler import tick
    from .domain import timestamp

    call("login", name="admin", password="senha-teste-123")
    start = "2031-01-15T08:30"
    t = int(timestamp(start))
    params = dict(value=1, unit="Hora", active=True, start=start)
    for invalid in [
        {"value": 0},
        {"value": -1},
        {"value": 1.5},
        {"unit": "Semana"},
        {"start": "ontem"},
    ]:
        call("task", 400, **{**params, **invalid})
    for unit, period in [("Minuto", 60), ("Hora", 3600), ("Dia", 86400)]:
        params["unit"] = unit
        result = call("task", **params)
        assert result["next"] == t
        assert tick("real", t - 1) == None
        assert tick("real", t)["total"] == call("refresh")
        assert tick("real", t) == None
        engine.dispose()
        assert call("state")["task"]["next"] == t + period
        assert tick("real", t + period * 4 + 5)
        assert call("state")["task"]["next"] == t + period * 5
        assert not call("state", space="demo")["task"]
    call("task", **{**params, "active": False})
    assert tick("real", t + 86400 * 10) == None
    result = call("task", **{**params, "value": 2})
    assert tick("real", t)
    assert call("state")["task"]["next"] == t + 172800
