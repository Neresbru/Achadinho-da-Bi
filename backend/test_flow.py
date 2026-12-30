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
        imagem="https://example.org/test.png",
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
    assert call("share", id=id, version=v).count(raw["afiliado"]) == 1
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
    call(
        "integration",
        name="Shopee",
        action="Salvar",
        appId="123",
        secret="segredo-exemplo",
    )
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
        call("integration", name="Amazon", action="Testar") == "Operação não suportada"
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
        imagem="https://example.org/test.png",
        preco="80",
        original="100",
        disponibilidade="Disponível",
    )
    pid = call("manual", data=raw)
    assert call("lookup", url=raw["url"] + "&utm_source=abc") == {"id": pid}
    texts = call("generate", id=pid, tone="Objetivo", channel="Instagram Feed")
    assert len(set(texts)) == 3
    data = dict(
        id=pid,
        reviewed=True,
        text=texts[0],
        channel="Instagram Feed",
        verified=True,
        revision=1,
    )
    call("prepare", 400, **data)
    link = "https://s.shopee.com.br/abc?aff=a%2Bb&b=1"
    call("link", id=pid, revision=1, afiliado=link, conta="Loja")
    call("prepare", 400, **data)
    data["revision"] = 2
    prepared = call("prepare", **data)
    assert prepared["message"].count(link) == 1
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


def test_affiliate_flow(monkeypatch):
    from . import affiliate as a
    import httpx, hashlib, json, pytest

    call("login", name="admin", password="senha-teste-123")
    assert (
        call("lookup", url="https://www.amazon.com.br/dp/B012345678")["externo"]
        == "B012345678"
    )
    assert (
        call("lookup", url="https://www.magazineluiza.com.br/prod/p/abc123/x/y/")[
            "externo"
        ]
        == "abc123"
    )
    call("integration", name="Shopee", action="Remover")

    def check():
        return call("integration", name="Shopee", action="Testar")

    assert check() == a.MISSING
    assert (
        call(
            "integration",
            name="Shopee",
            action="Salvar",
            appId="12345",
            secret="secret-test",
            account="Bi",
        )
        == "Não testada"
    )
    assert "secret-test" not in str(call("state"))
    node = dict(
        itemId=9876543210,
        shopId=456,
        productName="Copo de teste",
        priceMin="19.90",
        priceMax="49.90",
        ratingStar="4.8",
        sales=75,
        productCatIds=[10],
        priceDiscountRate=20,
        imageUrl="https://example.org/image",
        offerLink="https://s.shopee.com.br/test",
    )
    response = {"errors": [{"extensions": {"code": 10020}}]}

    def send(url, content, headers, **kwargs):
        assert (
            url == "https://open-api.affiliate.shopee.com.br/graphql"
            and not kwargs["follow_redirects"]
        )
        ts = headers["Authorization"].split("Timestamp=")[1].split(",")[0]
        assert (
            headers["Authorization"]
            == "SHA256 Credential=12345, Timestamp="
            + ts
            + ", Signature="
            + hashlib.sha256(
                b"12345" + ts.encode() + content + b"secret-test"
            ).hexdigest()
        )
        query = json.loads(content)["query"]
        if "generateShortLink" in query:
            assert "https://shopee.com.br/product/456/9876543210" in query
            return httpx.Response(
                200,
                json={"data": {"generateShortLink": {"shortLink": node["offerLink"]}}},
                request=httpx.Request("POST", url),
            )
        if "itemId:" in query:
            assert "itemId: 9876543210" in query
        return httpx.Response(200, json=response, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", send)
    assert check() == a.INVALID
    response = {"errors": [{"message": "permission denied"}]}
    assert check() == a.PENDING
    response = {}
    assert check() == a.OFFLINE
    response = {"data": {"productOfferV2": {"nodes": []}}}
    assert check() == a.CONNECTED
    raw = "https://shopee.com.br/teste-i.456.9876543210"
    assert "elegível" in call("lookup", url=raw)["notice"]
    response["data"]["productOfferV2"]["nodes"] = [node]
    monkeypatch.setattr(a, "location", lambda u: raw)
    short = "https://s.shopee.com.br/abc?x=1"
    assert call("lookup", url=short)["afiliado"] == node["offerLink"]
    data = call("lookup", url=raw)
    assert data.pop("notice") and data.pop("afiliado") == node["offerLink"]
    assert (
        "original" not in data
        and data["preco"] == "19.90"
        and data.pop("vendas_api") == "75"
    )
    pid = call(
        "manual",
        receipt=data.pop("receipt"),
        data=dict(data, disponibilidade="Disponível"),
    )
    assert call("lookup", url=short) == dict(id=pid)
    p = next(x for x in call("state")["products"] if x["id"] == pid)
    assert p["desconto"] == 20
    assert call("shortlink", id=pid, revision=p["revision"]) == node["offerLink"]
    result = call("generate", id=pid, tone="Objetivo", ai=True, withSource=True)
    assert len(result["options"]) == 3 and result["origin"] == "Modelo local"
    monkeypatch.setattr(a, "location", lambda u: "https://127.0.0.1/admin")
    with pytest.raises(a.AffiliateError):
        a.resolve(short)


def test_short_link_security(monkeypatch):
    from . import affiliate as a
    import pytest

    assert a.resolve("https://shopee.com.br/item?shopid=123&itemid=456") == (
        "123",
        "456",
    )
    assert a.resolve(
        "https://shopee.com.br/an_redir?origin_link=https%3A%2F%2Fshopee.com.br%2Fproduct%2F123%2F456"
    ) == ("123", "456")
    for bad in (
        "https://user@s.shopee.com.br/x",
        "https://shope.ee:8080/x",
        "http://shope.ee/x",
        "https://shope.ee.evil.test/x",
    ):
        with pytest.raises(a.AffiliateError):
            a.resolve(bad)
    for ip in ("127.0.0.1", "169.254.169.254", "10.0.0.1", "::1", "::ffff:127.0.0.1"):
        monkeypatch.setattr(
            a.socket, "getaddrinfo", lambda *args, **kw: [(0, 0, 0, 0, (ip, 443))]
        )
        with pytest.raises(a.AffiliateError):
            a.resolve("https://shope.ee/a")


def test_short_pinned_transport(monkeypatch):
    from . import affiliate as a
    import httpx, pytest

    monkeypatch.setattr(
        a.socket, "getaddrinfo", lambda *args, **kw: [(0, 0, 0, 0, ("8.8.8.8", 443))]
    )
    destination = "https://shopee.com.br/product/999/100"

    def fake_transport(self, request):
        assert request.url.host == "8.8.8.8"
        assert (
            request.headers["host"]
            == request.extensions["sni_hostname"]
            == "s.shopee.com.br"
        )
        assert (
            "authorization" not in request.headers and "cookie" not in request.headers
        )
        return httpx.Response(302, headers={"Location": destination})

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", fake_transport)
    raw = "https://s.shopee.com.br/code?tracking=xyz"
    assert a.resolve(raw) == ("999", "100")
    for destination in (
        raw,
        "//169.254.169.254/latest",
        "https://other.example/",
        "http://shopee.com.br/product/999/100",
    ):
        with pytest.raises(a.AffiliateError):
            a.resolve(raw)


def test_discovery_and_history(monkeypatch):
    from . import affiliate
    from .scheduler import tick
    from .domain import timestamp

    call("login", name="admin", password="senha-teste-123")
    call("integration", name="Shopee", action="Salvar", appId="555", secret="fixture")
    requests = []
    offer = dict(
        shopId=222,
        itemId=333,
        productName="Caneca artesanal",
        priceMin="20.00",
        priceMax="88",
        sales=18,
        priceDiscountRate=20,
        ratingStar="4.8",
        productCatIds=[12],
        imageUrl="https://example.org/fixture.png",
        offerLink="https://s.shopee.com.br/fixture",
    )

    def graph(credentials, query):
        requests.append(query)
        return {"productOfferV2": {"nodes": [offer, dict(offer, itemId=334, sales=2)]}}

    monkeypatch.setattr(affiliate, "graphql", graph)
    rule = dict(
        nome="Canecas",
        q="Caneca",
        categoryId="12",
        categoria="Cozinha",
        markets=["Shopee"],
        ativo=True,
        minSales=10,
        maxSales=20,
        nota=4,
        min=10,
        max=40,
        desconto=10,
    )
    rid = call("profile", data=rule)
    call("profile", data=dict(rule, nome="Louças"))
    r = call("refresh", summary=True)
    assert (
        r["new"] == 1
        and r["repeated"] == 1
        and r["discarded"] == 2
        and r["returned"] == 4
    ), r
    assert 'keyword: "Caneca"' in requests[0] and "productCatId: 12" in requests[0]

    def current():
        return next(p for p in call("state")["products"] if p["externo"] == "222:333")

    p = current()
    assert (
        p["original"] is None
        and p["vendas_api"] == 18
        and p["status"] == "Pendente"
        and p["marketing"] == "Pendente"
    )
    pid = p["id"]
    call("decide", ids=[pid], status="Rejeitado")
    assert call("execute", id=rid, summary=True)["existing"] == 1
    assert current()["status"] == "Rejeitado"
    call("profile", id=rid, data=dict(rule, metrica="Acumuladas"))
    assert call("execute", id=rid, summary=True)["total"] == 0
    from .domain import Product

    manual = {k: p[k] for k in Product.model_fields if k in p}
    call("save", id=pid, data=dict(manual, disponibilidade="Disponível"))
    p = current()
    call("decide", ids=[pid], status="Aprovado")
    call(
        "link",
        id=pid,
        revision=p["revision"],
        conta="Teste",
        afiliado="https://s.shopee.com.br/meulink",
    )
    p = current()
    opts = call(
        "generate", id=pid, tone="Objetivo", channel="WhatsApp", withSource=True
    )["options"]
    assert len(set(opts)) == 3 and all("88" not in t for t in opts)
    approved = call(
        "prepare",
        id=pid,
        text=opts[0],
        verified=True,
        reviewed=True,
        revision=p["revision"],
    )
    assert current()["marketing"] == "Aprovado" and not current()["divulgado"]
    assert approved["message"].count("https://s.shopee.com.br/meulink") == 1
    call("publish", id=pid, version=approved["version"])
    assert current()["divulgado"]
    call("reopenAd", id=pid, version=approved["version"], revision=p["revision"])
    call(
        "rejectAd",
        id=pid,
        version=current()["versao"],
        revision=p["revision"],
        note="revisar",
    )
    assert current()["marketing"] == "Reprovado" and current()["status"] == "Aprovado"
    assert any(
        x["data"].get("conteudo") == approved["message"]
        for x in call("state")["marketing_contents"]
    )
    offer.update(priceMin="16.00", sales=17)
    call("syncProduct", id=pid)
    assert current()["preco"] == "16.00" and current()["afiliado"].endswith("meulink")
    start = "2035-01-01T12:00"
    call("task", start=start, value=1, unit="Hora", active=True)
    result = tick("real", int(timestamp(start)))
    assert (
        result["existing"] == 2 and result["total"] + result.get("incomplete", 0) == 2
    )
    assert tick("real", int(timestamp(start))) is None


def test_sales_and_missing_original(monkeypatch):
    from . import affiliate

    rates.clear()
    rates.clear()
    call("login", name="admin", password="senha-teste-123")
    call("integration", name="Shopee", action="Salvar", appId="555", secret="fixture")
    n = dict(
        shopId=22,
        itemId=334,
        productName="Carrinho",
        priceMin="80.00",
        priceMax="150",
        sales=6,
        priceDiscountRate=20,
    )
    monkeypatch.setattr(
        affiliate, "graphql", lambda *args: {"productOfferV2": {"nodes": [n]}}
    )
    data = call("lookup", url="https://shopee.com.br/product/22/334")
    assert "original" not in data
    token = data.pop("receipt")
    data.pop("notice")
    data.pop("vendas_api")
    pid = call(
        "manual",
        receipt=token,
        data=dict(
            data, original="100", vendas_publicas="2 mil+", disponibilidade="Disponível"
        ),
    )

    def product():
        return next(p for p in call("state")["products"] if p["id"] == pid)

    call("syncProduct", id=pid)
    assert (
        product()["original"] == "100"
        and product()["vendas_publicas"] == "2 mil+"
        and product()["acumuladas"] is None
    )
    n.update(priceMin="78.00", sales=7)
    call("syncProduct", id=pid)
    assert (
        product()["original"] is None
        and product()["precoPendente"] == "100"
        and product()["vendas_api"] == 7
    )


def test_pagination_and_rate_limit(monkeypatch):
    from . import affiliate

    rates.clear()
    call("login", name="admin", password="senha-teste-123")
    call("integration", name="Shopee", action="Salvar", appId="555", secret="fixture")
    rid = call(
        "profile",
        data=dict(
            nome="Páginas", q="Caneca", markets=["Shopee"], ativo=False, limite=18
        ),
    )
    queries = []

    def graph(credentials, query):
        queries.append(query)
        start = 100 if len(queries) == 1 else 115
        return {
            "productOfferV2": {
                "nodes": [
                    dict(shopId=555, itemId=i, productName="Caneca", priceMin="50.50")
                    for i in range(start, start + 15)
                ]
            }
        }

    monkeypatch.setattr(affiliate, "graphql", graph)
    result = call("execute", id=rid, summary=True)
    assert result["new"] == 18 and result["discarded"] == 12 and "page: 2" in queries[1]

    def limit(*args):
        raise affiliate.RateLimit(affiliate.OFFLINE)

    monkeypatch.setattr(affiliate, "graphql", limit)
    result = call("execute", id=rid, summary=True)
    assert not result["externa"] and "Limite da Shopee" in result["errors"][0]
    call("lookup", 400, url="https://shopee.com.br/verify/traffic")


def test_direct_delivery(monkeypatch):
    from . import affiliate

    rates.clear()
    call("login", name="admin", password="senha-teste-123")
    call("integration", name="Shopee", action="Salvar", appId="998", secret="test")
    node = dict(
        shopId=444,
        itemId=789,
        productName="Patinete de teste",
        priceMin="14.90",
        priceMax="80.00",
        priceDiscountRate=25,
        imageUrl="https://example.org/test.png",
    )

    def response(cred, q):
        assert "third" not in q
        if "generateShortLink" in q:
            assert "https://shopee.com.br/product/444/789" in q
            return {"generateShortLink": {"shortLink": "https://s.shopee.com.br/owned"}}
        return {"productOfferV2": {"nodes": [node]}}

    monkeypatch.setattr(affiliate, "graphql", response)
    d = call("lookup", url="https://shopee.com.br/opaanlp/444/789?affiliate_id=third")
    assert (
        d["url"] == "https://shopee.com.br/product/444/789"
        and d["afiliado"].endswith("owned")
        and "original" not in d
    )
    d.pop("notice")
    receipt = d.pop("receipt")
    pid = call("manual", receipt=receipt, data=d)

    def state():
        return next(x for x in call("state")["products"] if x["id"] == pid)

    assert state()["confirmado"] and state()["linkOficial"]
    for channel in ("WhatsApp", "Telegram", "Instagram Feed"):
        opts = call("generate", id=pid, channel=channel, tone="Objetivo")
        assert len(set(opts)) == 3 and all(
            "14,90" in x and "80,00" not in x for x in opts
        )
    b = dict(
        id=pid, channel=channel, text=opts[0], revision=1, verified=True, reviewed=True
    )
    call("prepare", 400, **b)
    r = call("prepare", acknowledge=True, **b)
    assert (
        r["message"].count(d["afiliado"]) == 1
        and "sujeitos a alteração" in r["message"]
    )
    for action in ("copied", "shared"):
        call(action, id=pid, version=r["version"])
    assert (
        state()["disponibilidade"] == "Não informada"
        and state()["cienciaEstoque"]
        and not state()["divulgado"]
    )
    assert {"Cópia", "Compartilhamento", "Aprovado"} <= {
        x["data"]["estado"]
        for x in call("state")["marketing_contents"]
        if x["product"] == pid
    }
    for changes in (
        dict(disponibilidade="Indisponível"),
        dict(validade="2020-01-01T10:00"),
    ):
        call("manual", id=pid, revision=state()["revision"], data=dict(d, **changes))
        b["revision"] = state()["revision"]
        call("prepare", 400, acknowledge=True, **b)


def test_search_audit(monkeypatch):
    from . import affiliate
    from .operations import matches
    from .scheduler import tick
    from .domain import timestamp
    import httpx

    rates.clear()
    call("login", name="admin", password="senha-teste-123")
    for r in call("state")["search_profiles"]:
        call("profile", id=r["id"], data=dict(r["data"], ativo=False))
    call("integration", name="Shopee", action="Salvar", appId="909", secret="test-only")
    rule = dict(
        nome="Brinquedos", q="Brinquedos", ativo=True, markets=["Shopee"], limite=30
    )
    nodes = [
        dict(
            shopId=9999,
            itemId=5000 + i,
            productName="Carrinho Infantil " + str(i),
            priceMin="150.00",
            ratingStar="",
            sales=None,
        )
        for i in range(30)
    ]
    attempts = []

    def post(url, content, **kw):
        q = content.decode()
        attempts.append(q)
        if "Eletro" in q:
            return httpx.Response(503, request=httpx.Request("POST", url))
        if "Erro" in q:
            return httpx.Response(
                200,
                json={
                    "errors": [
                        {
                            "message": "secret-value signature token",
                            "extensions": {"code": 10020},
                        }
                    ]
                },
                request=httpx.Request("POST", url),
            )
        page = nodes[:15] if "page: 1" in q else nodes[15:]
        return httpx.Response(
            200,
            json={"data": {"productOfferV2": {"nodes": page}}},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx, "post", post)
    monkeypatch.setattr(affiliate.time, "sleep", lambda n: None)
    before = len(call("state")["products"])
    test = call("testRule", data=rule)
    assert test["matched"] == test["returned"] == 30 and not test["discarded"]
    assert len(call("state")["products"]) == before
    assert not matches(
        rule, dict(nome="Carrinho Infantil", marketplace="Shopee"), set()
    )
    nodes[0]["productName"] = "Brinquedo Educativo"
    assert call("testRule", data=dict(rule, modo="Inteligente"))["matched"] == 1
    assert call("testRule", data=dict(rule, modo="Exata"))["total"] == 0
    assert call("testRule", data=dict(rule, nota=4))["incomplete"] == 30
    rid = call("profile", data=rule)
    call("profile", data=dict(rule, nome="Eletrodomésticos", q="Eletrodomésticos"))
    result = call("refresh", summary=True)
    assert (
        result["new"] == 30 and result["matched"] == 30 and result["level"] == "warning"
    )
    failure = next(x for x in result["rules"] if x["nome"] == "Eletrodomésticos")
    assert [x["http"] for x in failure["attempts"]] == [503, 503]
    bad = call("testRule", data=dict(rule, q="Erro"))
    assert (
        bad["level"] == "error"
        and "secret-value" not in str(bad)
        and bad["rules"][0]["attempts"][0]["provider"] == "10020"
    )
    assert call("execute", id=rid, summary=True)["existing"] == 30
    assert len(call("state")["products"]) == before + 30
    nodes[1] = dict(nodes[0], priceMin="80")
    nodes[2] = dict(nodes[1])
    nodes[3] = {}
    nodes[4] = dict(nodes[4], priceMin="60", ratingStar="4.9")
    nodes[5] = dict(nodes[5], priceMin="60", ratingStar="2.1")
    rule.update(max=100, nota=4)
    call("profile", id=rid, data=rule)
    report = call("execute", id=rid, summary=True)
    assert report["matched"] + report["discarded"] + report["incomplete"] == 30
    execution = report["rules"][0]["execution"]
    rows = [
        x
        for page in (1, 2)
        for x in call("searchHistory", execution=execution, page=page)["rows"]
    ]
    assert len(rows) == 30 and len(set(x["id"] for x in rows)) == 30
    item = next(
        x
        for x in rows
        if x["status"] == "Fora dos critérios"
        and x["reasons"][0]["campo"] == "Preço máximo"
    )
    assert item["reasons"][0] == dict(
        campo="Preço máximo", recebido="150.00", esperado=100
    )
    assert not call("recoverItem", id=item["id"], profile=rid)["accepted"]
    assert call("recoverItem", id=item["id"])["accepted"]
    assert call("searchHistory", discarded=True)["rows"]
    assert not call("searchHistory", space="demo", execution=execution)["rows"]
    call("profile", id=rid, data=dict(rule, max="", nota=""))
    for r in call("state")["search_profiles"]:
        if r["data"]["nome"] == "Eletrodomésticos":
            call("profile", id=r["id"], data=dict(r["data"], ativo=False))
    start = "2038-01-01T07:00"
    call("task", active=True, value=1, unit="Dia", start=start)
    clock = int(timestamp(start)) + 3 * 86400 + 900
    assert tick("real", clock, external=True)
    assert tick("real", clock, external=True) is None
    job = call("state")["task"]
    assert (
        job["trigger"] == job["last"]["time"] == clock
        and job["lastSuccess"]
        and job["next"] == int(timestamp(start)) + 4 * 86400
    )


def test_timeout_recovery_and_retention(monkeypatch):
    import httpx
    from .discovery import cleanup

    rates.clear()
    call("login", name="admin", password="senha-teste-123")
    call("integration", name="Shopee", action="Salvar", appId="202", secret="fixture")
    tries = []

    def post(url, **args):
        tries.append(url)
        if len(tries) == 1:
            raise httpx.ReadTimeout("authorization should never appear")
        return httpx.Response(
            200,
            json={
                "data": {
                    "productOfferV2": {
                        "nodes": [
                            dict(
                                shopId=987,
                                itemId=2222,
                                priceMin="70",
                                productName="Carrinho",
                            )
                        ]
                    }
                }
            },
        )

    monkeypatch.setattr(httpx, "post", post)
    rid = call(
        "profile", data=dict(nome="Prazo", q="Brinquedos", markets=["Shopee"], max=20)
    )
    result = call("execute", id=rid, summary=True)
    rule = result["rules"][0]
    assert rule["level"] == "warning" and rule["discarded"] == 1 and rule["externa"]
    assert len(rule["attempts"]) == 2 and "authorization" not in str(rule)
    execution = rule["execution"]
    monkeypatch.setenv("HUB_SEARCH_RETENTION_DAYS", "2")
    with engine.begin() as c:
        c.execute(
            update(search_items)
            .where(search_items.c.execution == execution)
            .values(created=now() - 90000)
        )
        cleanup(c)
        assert c.scalar(
            select(search_items.c.id).where(search_items.c.execution == execution)
        )
        monkeypatch.setenv("HUB_SEARCH_RETENTION_DAYS", "1")
        cleanup(c)
        assert not c.scalar(
            select(search_items.c.id).where(search_items.c.execution == execution)
        )
        assert c.scalar(
            select(records["search_executions"].c.id).where(
                records["search_executions"].c.id == execution
            )
        )
