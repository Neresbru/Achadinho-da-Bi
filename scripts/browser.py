import tempfile, os, threading, time, sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
import uvicorn
from playwright.sync_api import sync_playwright

tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ.update(HUB_DATA=tmp.name, DATABASE_URL="", HUB_HOSTS="127.0.0.1:18082")
from backend.main import app, engine, migrate, account

from fastapi.responses import Response

release = 1


@app.middleware("http")
async def simulate_release(request, call_next):
    if request.url.path == "/sw.js":
        return Response(
            Path("frontend/dist/sw.js").read_text(encoding="utf8")
            + "\n//"
            + str(release),
            media_type="application/javascript",
            headers={"Cache-Control": "no-store"},
        )
    return await call_next(request)


migrate()
with engine.begin() as c:
    account(c, "tester", "Teste-local-042", "Administrador")
server = uvicorn.Server(
    uvicorn.Config(app, host="127.0.0.1", port=18082, log_level="error")
)
threading.Thread(target=server.run, daemon=True).start()
for _ in range(100):
    if server.started:
        break
    time.sleep(0.05)
assert server.started
with sync_playwright() as a:
    browser = a.chromium.launch(channel="msedge", headless=True)
    page = browser.new_page(permissions=["clipboard-read", "clipboard-write"])
    page.set_default_timeout(4500)
    page.on("pageerror", lambda e: print("JS", e))
    page.on("dialog", lambda d: d.accept())
    page.on(
        "response",
        lambda r: print("HTTP", r.status, r.url) if r.status >= 400 else None,
    )
    page.add_init_script(
        "Object.defineProperty(navigator,'clipboard',{value:{writeText:async t=>window.copied=t}})"
    )
    page.add_init_script(
        "Object.defineProperty(navigator,'canShare',{value:d=>!!d.files[0]&&!!d.text});Object.defineProperty(navigator,'share',{value:async d=>{if(d.files[0].size)window.shared=d.text}})"
    )
    page.goto("http://127.0.0.1:18082")

    def click(name):
        page.get_by_role("button", name=name, exact=True).first.click()

    def fill(name, v):
        page.get_by_label(name, exact=True).first.fill(v)

    def sizes(name):
        for w in (320, 375, 390, 768, 1024, 1440):
            page.set_viewport_size({"width": w, "height": 880})
            page.wait_for_timeout(70)
            width = page.evaluate("document.documentElement.scrollWidth")
            assert width <= w, (name, w, width)
        print(name, "OK")

    page.evaluate("navigator.serviceWorker.ready.then(()=>true)")
    page.reload()
    release = 2
    page.evaluate("navigator.serviceWorker.ready.then(r=>r.update()).then(()=>true)")
    page.locator(".updateApp").wait_for(timeout=12000)
    page.locator(".updateApp").click()
    page.wait_for_load_state()
    assert page.evaluate("caches.keys()") == []
    print("Atualização de PWA local OK")
    sizes("Login")
    fill("Usuário", "tester")
    page.locator("[name=password]").fill("Teste-local-042")
    click("Entrar")
    page.get_by_text("Novas ofertas hoje").wait_for()
    sizes("Home")
    click("Novo Marketing")
    sizes("Novo Marketing")
    page.route(
        "**/api/lookup",
        lambda route: route.fulfill(
            json=dict(
                marketplace="Shopee",
                url="https://shopee.com.br/product/123/456",
                nome="Oferta de teste",
                preco="29.99",
                desconto_informado="30",
                vendas="14",
                afiliado="https://s.shopee.com.br/prova",
                externo="123:456",
            )
        ),
    )
    fill("Link do produto", "https://shopee.com.br/product/123/456")
    click("Buscar produto")
    assert (
        page.get_by_label("Nome do produto", exact=True).first.input_value()
        == "Oferta de teste"
    )
    assert (
        page.get_by_label("Preço promocional (R$)", exact=True).first.input_value()
        == "29.99"
    )
    assert (
        page.get_by_label("Quantidade de vendas", exact=True).first.input_value()
        == "14"
    )
    print("Preenchimento Shopee OK")
    page.get_by_text("Outro link", exact=False).first.click()
    page.unroute("**/api/lookup")
    fill("Link do produto", "https://shopee.com.br/exemplo?id=3")
    click("Buscar produto")
    fill("Nome do produto", "Produto interno")
    fill("Preço promocional (R$)", "29,99")
    fill("Preço original (R$)", "49")
    page.get_by_text("Editar informações", exact=True).click()
    page.locator("input[type=file]").first.set_input_files("frontend/public/icon.png")
    page.wait_for_timeout(300)
    sizes("Cadastro")
    click("Gerar marketing")
    fill("Link de afiliado", "https://s.shopee.com.br/teste-interno?x=123&y=4")
    fill("Apelido da conta", "Conta de teste")
    click("Confirmar link")
    page.get_by_text("Link de afiliado · Confirmado").wait_for()
    click("Gerar marketing")
    click("Opção 2")
    page.get_by_text("Editar texto", exact=False).first.click()
    page.locator("textarea:visible").first.press("End")
    page.locator("textarea:visible").first.press_sequentially("!")
    page.get_by_text("Personalizar imagem", exact=True).click()
    click("Salvar arte")
    page.get_by_text("Usar arte salva", exact=False).wait_for()
    sizes("Editor")
    page.get_by_text("Estou ciente", exact=False).click()
    click("Aprovar e copiar publicidade")
    for _ in range(50):
        if page.evaluate("Boolean(window.copied?.includes('x=123&y=4'))"):
            break
        page.wait_for_timeout(80)
    else:
        raise AssertionError("Falha de cópia")

    def state():
        return page.evaluate(
            "async ()=>await (await fetch('/api/state',{method:'POST',headers:{'X-Hub':'1','Content-Type':'application/json'},body:'{}'})).json()"
        )

    assert not state()["publications"]
    page.get_by_text("Publicidade aprovada e copiada.", exact=True).wait_for()
    assert page.locator("h1").inner_text() == "Novo Marketing"
    assert state()["products"][0]["disponibilidade"] == "Não informada"
    click("Aprovar e compartilhar")
    page.get_by_text("Compartilhamento registrado.", exact=False).first.wait_for()
    assert page.evaluate("window.shared===window.copied")
    assert not state()["publications"]

    page.evaluate(
        "window.originalCopy=navigator.clipboard.writeText;navigator.clipboard.writeText=async()=>{throw Error('blocked')};void 0"
    )
    click("Aprovar e copiar publicidade")
    page.get_by_text("Toque em Copiar texto", exact=False).wait_for()
    page.evaluate("navigator.clipboard.writeText=window.originalCopy;void 0")
    click("Copiar texto")
    page.get_by_text("Publicidade copiada.", exact=True).wait_for()
    assert not state()["publications"]
    click("Histórico de Marketing")
    click("Visualizar publicidade")
    sizes("Histórico aprovado")
    assert (
        page.locator(".adPreview a").first.get_attribute("href").endswith("x=123&y=4")
    )
    click("Registrar divulgação")
    page.get_by_role("alert").filter(has_text="Publicação registrada. ×").wait_for()
    page.wait_for_timeout(400)
    assert len(state()["publications"]) == 1
    click("Novo Marketing")
    page.route(
        "**/api/lookup",
        lambda route: route.fulfill(
            json=dict(
                marketplace="Shopee",
                url="https://shopee.com.br/product/123/456",
                nome="Oferta de teste",
                preco="29.99",
                desconto_informado="30",
                vendas="14",
                afiliado="https://s.shopee.com.br/prova",
                externo="123:456",
            )
        ),
    )
    fill("Link do produto", "https://shopee.com.br/product/123/456")
    click("Buscar produto")
    assert (
        page.get_by_label("Nome do produto", exact=True).first.input_value()
        == "Oferta de teste"
    )
    assert (
        page.get_by_label("Preço promocional (R$)", exact=True).first.input_value()
        == "29.99"
    )
    assert (
        page.get_by_label("Quantidade de vendas", exact=True).first.input_value()
        == "14"
    )
    print("Preenchimento Shopee OK")
    page.get_by_text("Outro link", exact=False).first.click()
    page.unroute("**/api/lookup")
    fill("Link do produto", "https://shopee.com.br/exemplo?id=3")
    click("Buscar produto")
    page.get_by_text("Link de afiliado · Confirmado").wait_for()
    click("Instagram")
    click("Gerar marketing")
    click("Opção 3")
    assert "#achadinhos" in page.locator(".adPreview").first.inner_text()
    click("Regras")
    click("Nova regra")
    fill("Nome da regra", "Até 200")
    fill("Preço máximo", "200")
    page.get_by_label("Shopee", exact=True).check()
    page.get_by_label("Amazon", exact=True).check()
    sizes("Regras")
    click("Salvar regra")
    page.get_by_text("Gerenciar regra").click()
    click("Executar agora")
    page.get_by_text("Sem sincronização externa", exact=False).first.wait_for()
    click("Tarefa")
    sizes("Tarefa")
    fill("Valor", "1")
    page.get_by_role("combobox", name="Tipo").select_option("Minuto")
    fill("Data de início", "2025-01-01T08:30")
    click("Salvar tarefa")
    page.get_by_text("Última tentativa", exact=False).wait_for(timeout=16000)
    assert state()["task"]["last"]["total"] == 0
    page.get_by_label("Tarefa ativa").uncheck()
    click("Salvar tarefa")
    page.get_by_text("Pausada", exact=True).wait_for()
    click("Ofertas")
    page.get_by_text("Filtros e opções").click()
    page.get_by_text("Cadastrar sem link").click()
    fill("Nome do produto", "Fone teste")
    fill("Preço promocional (R$)", "39")
    click("Salvar oferta")
    page.get_by_text("Fone teste").first.wait_for()
    click("Pendentes")
    click("Buscar agora")
    page.get_by_text("Sem sincronização externa", exact=False).first.wait_for()
    click("Acompanhar")
    click("Acompanhando")
    page.get_by_text("Fone teste").first.wait_for()
    click("Reprovar")
    click("Reprovadas")
    sizes("Ofertas")
    click("Aprovar")
    page.get_by_text("Oferta enviada", exact=False).wait_for()
    click("Criar Marketing")
    page.get_by_text("Fone teste").first.click()
    click("Telegram")
    click("Gerar marketing")
    click("Opção 1")
    assert "Por R$" in page.locator(".adPreview").first.inner_text()
    sizes("Criar Marketing")
    click("Integrações")
    sizes("Integrações")
    click("Administração")
    for item in [
        "Minha conta",
        "Usuários",
        "Configurações gerais",
        "Logs",
        "Campanhas",
        "Comissões",
        "Relatórios",
    ]:
        page.locator("main select").first.select_option(item)
        sizes(item)
    page.set_viewport_size({"width": 320, "height": 800})
    click("Mais")
    click("Administração")
    click("Abrir demonstração")
    click("Mais")
    click("Administração")
    click("Carregar 32 produtos")
    page.get_by_text("Limpar demonstração").wait_for()
    click("Home")
    page.screenshot(path="data/home-mobile.png")
    sizes("Demonstração")
    page.screenshot(path="data/home-desktop.png")
    click("Ofertas")
    sizes("Ofertas demo")
    server.should_exit = True
    for _ in range(100):
        if not server.started or not server.servers[0].is_serving():
            break
        time.sleep(0.05)
    time.sleep(0.5)
    engine.dispose()
    server = uvicorn.Server(
        uvicorn.Config(app, host="127.0.0.1", port=18082, log_level="error")
    )
    threading.Thread(target=server.run, daemon=True).start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.05)
    assert server.started
    page.reload()
    click("Administração")
    click("Voltar ao real")
    click("Administração")
    click("Histórico de Marketing")
    page.get_by_text("2 registros").wait_for()
    print("reinício OK")
    from unittest.mock import patch
    from backend import affiliate

    def post(op, body):
        return page.evaluate(
            """async ([op,b])=>{const r=await fetch('/api/'+op,{method:'POST',headers:{'X-Hub':'1','Content-Type':'application/json'},body:JSON.stringify(b)});if(!r.ok)throw Error(await r.text());return r.json()}""",
            [op, body],
        )

    post(
        "integration",
        dict(name="Shopee", action="Salvar", appId="123", secret="test-fixture"),
    )
    target = os.environ.get(
        "TEST_SHOPEE_URL", "https://shopee.com.br/product/4444/5555"
    )
    shop, item = affiliate.ids(target)
    sample = dict(
        itemId=item,
        shopId=shop,
        productName="Produto de teste da integração",
        priceMin="15.00",
        priceDiscountRate=25,
        imageUrl="https://example.org/test.png",
        offerLink="https://s.shopee.com.br/officialTest",
    )
    page.route(
        "https://example.org/test.png",
        lambda route: route.fulfill(
            path="frontend/public/icon.png",
            content_type="image/png",
            headers={"Access-Control-Allow-Origin": "*"},
        ),
    )
    with patch.object(
        affiliate, "graphql", return_value={"productOfferV2": {"nodes": [sample]}}
    ):
        click("Novo Marketing")
        fill("Link do produto", target + "?affiliate_id=third")
        click("Buscar produto")
        fill("Preço original (R$)", "20")
        click("Gerar marketing")
        page.locator(".adPreview").wait_for()
        assert page.locator(".adPreview del").inner_text() == "De R$ 20,00"
        assert page.locator(".adPreview a").get_attribute("href") == sample["offerLink"]
        page.get_by_text("Estou ciente", exact=False).click()
        page.set_viewport_size({"width": 375, "height": 780})
        page.evaluate("window.scrollTo(0,document.body.scrollHeight)")
        page.wait_for_timeout(400)
        assert page.evaluate(
            "document.querySelector('.delivery').getBoundingClientRect().bottom<=document.querySelector('nav').getBoundingClientRect().top+1"
        )
        click("Aprovar e copiar publicidade")
        page.get_by_text("Publicidade aprovada e copiada.", exact=True).wait_for()
        assert page.evaluate(
            "window.copied.includes('officialTest')&&!window.copied.includes('third')"
        )
        assert (
            next(p for p in state()["products"] if p["externo"] == shop + ":" + item)[
                "marketing"
            ]
            == "Aprovado"
        )
        print("URL normalizada, integração simulada, aprovação e cópia no celular OK")
    page.set_viewport_size({"width": 1280, "height": 800})
    with patch.object(
        affiliate,
        "graphql",
        return_value={
            "productOfferV2": {
                "nodes": [
                    dict(
                        itemId=991,
                        shopId=992,
                        productName="Carrinho Infantil",
                        priceMin="150.00",
                    )
                ]
            }
        },
    ):
        click("Regras")
        click("Nova regra")
        fill("Nome da regra", "Brinquedos")
        fill("Palavra-chave", "Brinquedos")
        fill("Preço máximo", "100")
        page.get_by_label("Shopee", exact=True).check()
        before = len(state()["products"])
        click("Testar regra")
        click("Ver detalhes")
        page.get_by_text("Preço máximo · recebido", exact=False).wait_for()
        assert len(state()["products"]) == before
        sizes("Teste sem importação")
        click("Salvar regra")
        page.get_by_text("Brinquedos", exact=True).first.wait_for()
        click("Ofertas")
        click("Buscar agora")
        page.locator(".searchResult").first.wait_for()
        click("Descartadas")
        page.get_by_text("Carrinho Infantil", exact=True).first.wait_for()
        sizes("Descartadas")
        click("Histórico de buscas")
        click("Ver detalhes")
        page.locator(".searchItem").first.wait_for()
        sizes("Histórico de buscas")
    browser.close()
server.should_exit = True
