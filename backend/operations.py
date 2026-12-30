from .domain import *
from .db import *


def number(value):
    try:
        n = Decimal(str(value).replace(",", "."))
        require(n.is_finite() and 0 <= n <= 10**14)
        return n
    except ArithmeticError:
        raise ValueError("Informe um valor numérico válido.")


def validate_rule(d):
    require(
        d.get("modo") in (None, "", "Ampla", "Inteligente", "Exata"),
        "Modalidade inválida.",
    )
    if d.get("categoryId"):
        require(
            re.fullmatch("[1-9][0-9]{0,8}", str(d["categoryId"])),
            "Informe o ID oficial da categoria.",
        )
    if d.get("limite"):
        require(1 <= number(d["limite"]) <= 100, "Use entre 1 e 100 resultados.")
    require(d.get("metrica", "API") in ("API", "Acumuladas", "Cadastro"))

    require(
        isinstance(d.get("markets", []), list)
        and set(d.get("markets", [])) <= set(domains),
        "Marketplace inválido.",
    )
    require(
        isinstance(d.get("ativo", False), bool)
        and all(
            isinstance(d.get(k, ""), str)
            for k in (
                "nome",
                "categoria",
                "subcategoria",
                "q",
                "excluir",
                "ordem",
                "marketplace",
            )
        ),
        "Confira os campos da regra.",
    )
    for k in (
        "min",
        "max",
        "minSales",
        "maxSales",
        "desconto",
        "nota",
        "avaliacoes",
        "limite",
    ):
        if d.get(k) not in (None, ""):
            n = number(d[k])
            if k in ("minSales", "maxSales", "avaliacoes", "limite"):
                require(n == int(n), "Use números inteiros.")
            if k in ("nota", "desconto"):
                require(n <= (5 if k == "nota" else 100), "Confira nota e desconto.")
    for a, b in (("min", "max"), ("minSales", "maxSales")):
        if all(d.get(k) not in (None, "") for k in (a, b)):
            require(number(d[a]) <= number(d[b]), "O mínimo não pode superar o máximo.")


def stems(value):
    words = set()
    for word in re.findall("[a-z0-9]+", norm(value)):
        if len(word) > 3:
            for end, base in (
                ("oes", "ao"),
                ("aes", "ao"),
                ("ais", "al"),
                ("eis", "el"),
                ("res", "r"),
                ("zes", "z"),
                ("ns", "m"),
                ("s", ""),
            ):
                if word.endswith(end):
                    word = word[: -len(end)] + base
                    break
        words.add(word)
    return words


def check_rule(d, p, external=False):
    """Only the page requested for this exact rule can rely on provider relevance."""
    failed = []
    absent = []

    def check(label, actual, expected, ok):
        if actual in (None, "", [], "Não informada"):
            absent.append(dict(campo=label, recebido=None, esperado=expected))
        elif not ok:
            failed.append(dict(campo=label, recebido=actual, esperado=expected))

    markets = d.get("markets") or ([d["marketplace"]] if d.get("marketplace") else [])
    if markets:
        check("Marketplace", p["marketplace"], markets, p["marketplace"] in markets)
    for k in ("categoria", "subcategoria"):
        if k == "categoria" and p["marketplace"] == "Shopee" and d.get("categoryId"):
            ids = p.get("categoryIds", [])
            check("ID de categoria", ids, d["categoryId"], str(d["categoryId"]) in ids)
        elif norm(d.get(k, "")):
            v = p.get(k) or ""
            if v.startswith("Shopee ID "):
                v = ""
            check(k, v, d[k], norm(d[k]) in norm(v))
    text = norm(
        " ".join(p.get(k) or "" for k in ("nome", "marca", "descricao", "categoria"))
    )
    q = norm(d.get("q", ""))
    mode = d.get("modo") or "Ampla"
    if q and not (external and mode == "Ampla"):
        ok = stems(q) <= stems(text) if mode == "Inteligente" else q in text
        check("Palavra-chave", text, q, ok)
    for x in norm(d.get("excluir", "").replace(",", " ")).split():
        if x in text:
            check("Termo excluído", x, "ausente", False)
    if d.get("cupom"):
        check("Cupom", p.get("cupom"), "informado", bool(p.get("cupom")))
    if d.get("disponivel"):
        check(
            "Disponibilidade",
            p.get("disponibilidade"),
            "Disponível",
            p.get("disponibilidade") == "Disponível",
        )
    for k, key, label in (
        ("min", "preco", "Preço mínimo"),
        ("max", "preco", "Preço máximo"),
        ("minSales", "vendas", "Vendas mínimas"),
        ("maxSales", "vendas", "Vendas máximas"),
        ("nota", "nota", "Avaliação mínima"),
        ("avaliacoes", "avaliacoes", "Quantidade de avaliações"),
        ("desconto", "desconto", "Desconto mínimo"),
    ):
        if d.get(k) in (None, ""):
            continue
        if key == "vendas" and p["marketplace"] == "Shopee":
            key = {
                "API": "vendas_api",
                "Acumuladas": "acumuladas",
                "Cadastro": "vendas",
            }.get(d.get("metrica", "API"), "vendas_api")
            label += " • " + key
        v = p.get(key)
        ok = v not in (None, "") and (
            number(v) <= number(d[k])
            if k.startswith("max")
            else number(v) >= number(d[k])
        )
        check(label, v, d[k], ok)
    return failed, absent


def matches(d, p, missing, external=False):
    failed, absent = check_rule(d, p, external)
    missing.update(p["marketplace"] + " • " + x["campo"] for x in absent)
    return not failed and not absent


def evaluate(d, ps, external=False):
    missing = set()
    found = [p for p in ps if matches(d, p, missing, external)]
    return ordered(d, found), sorted(missing)


def ordered(d, found):
    order = {
        "Menor preço": "preco",
        "Maior nota": "nota",
        "Maior desconto": "desconto",
        "Maior score": "score",
    }.get(d.get("ordem"))
    if order:
        found.sort(
            key=lambda p: (
                sum(v or 0 for v in p["pontos"])
                if order == "score"
                else float(p.get(order) or 0)
            ),
            reverse=order != "preco",
        )
    return [p["id"] for p in found[: int(number(d.get("limite") or len(found)))]]


def overview(h, out):
    t = records["search_executions"]
    logs = [
        dict(row)
        for row in h.c.execute(
            select(t)
            .where(t.c.space == h.space)
            .order_by(t.c.created.desc(), t.c.id)
            .limit(100)
        ).mappings()
    ]
    jobs = h.get("synchronization_jobs")
    out["lastSync"] = next(
        (x["created"] for x in jobs if x["data"].get("externa")), None
    )
    out["providers"] = {
        r["id"]: {k: r["data"].get(k) for k in ("status", "account", "lastSync")}
        for r in h.c.execute(select(integrations.c.id, integrations.c.data)).mappings()
        if r["id"] != "Demo"
    }
    if h.demo:
        out["providers"] = {}
    for p in out["products"]:
        p["rules"] = []
    for rule in out["search_profiles"]:
        rule["last"] = next(
            (x for x in logs if x["data"].get("perfil") == rule["id"]), None
        )
        if rule["data"].get("ativo"):
            ids, rule["missing"] = evaluate(rule["data"], out["products"])
            last = (rule["last"] or {}).get("data", {})
            params = last.get("params", {})
            if (
                norm(params.get("q", "")) == norm(rule["data"].get("q", ""))
                and (rule["data"].get("modo") or "Ampla") == "Ampla"
            ):
                ids.extend(
                    p["id"]
                    for p in out["products"]
                    if p["id"] in last.get("ids", [])
                    and matches(rule["data"], p, set(), external=True)
                )
            for p in out["products"]:
                if p["id"] in ids:
                    p["rules"].append(rule["data"]["nome"])
    if h.admin:
        out.update(search_executions=logs, synchronization_jobs=jobs)
    profile = h.c.scalar(
        select(settings.c.data).where(settings.c.id == "profile:" + h.user["id"])
    )
    out["preferences"] = profile or {}
    names = {p["id"]: p["nome"] for p in out["products"]}
    events = []
    for key, title in [
        ("product_approvals", "Decisão"),
        ("publications", "Divulgação"),
        ("marketing_versions", "Texto salvo"),
        ("product_prices", "Preço registrado"),
    ]:
        for x in out[key][:6]:
            events.append(
                dict(
                    id=x["id"],
                    created=x["created"],
                    title=x["data"].get("estado", title)
                    + " · "
                    + names.get(x["product"], ""),
                )
            )
    out["recent"] = sorted(events, key=lambda x: -x["created"])[:5]


def operate(h, op, b):
    c = h.c
    pid = b.get("id")
    if op == "lookup":
        raw = b["url"].strip()
        require(raw and len(raw) <= 3000, "Cole o link do produto.")
        key = url(raw)
        market = next(
            (
                k
                for k, hosts in domains.items()
                if any(
                    urlsplit(raw).hostname == host
                    or urlsplit(raw).hostname.endswith("." + host)
                    for host in hosts
                )
            ),
            None,
        )
        require(market, "Use um link HTTPS da Shopee, Amazon ou Magalu.")
        match = next(
            (
                p
                for p in h.catalog()
                if p["market"] == market
                and (p["url"] == key or p["data"]["afiliado"] == raw)
            ),
            None,
        )
        if match:
            return dict(id=match["id"])
        require(
            not re.search(
                r"/(?:verify|captcha|traffic|buyer/login)(?:/|$)",
                urlsplit(raw).path,
                re.I,
            ),
            "Link de verificação. Abra o produto no aplicativo e copie o link em Compartilhar.",
        )
        result = dict(marketplace=market, url=raw)
        if h.demo:
            return result
        if market != "Shopee":
            return dict(
                result,
                externo=connectors[market].identify(urlsplit(raw).path),
                notice=affiliate.UNSUPPORTED,
            )
        try:
            pair = affiliate.resolve(raw)
            if not pair:
                return result
            external = ":".join(pair)
            for p in h.catalog():
                if p["market"] == "Shopee" and (
                    p["external"] == external
                    or (
                        p["data"]["url"]
                        and urlsplit(p["data"]["url"]).hostname in affiliate.FULL
                        and affiliate.ids(p["data"]["url"]) == pair
                    )
                ):
                    return dict(id=p["id"])
            result["externo"] = external
            result["url"] = "https://shopee.com.br/product/" + "/".join(pair)
            credentials = h.shopee_credentials()
            if not credentials:
                raise affiliate.AffiliateError(
                    "Shopee não configurada. Salve o App ID e o Secret em Integrações."
                )
            data = connectors[market].get_product_details(credentials, pair)
            data.pop("url", None)
            result.update(data)
            import json

            result["receipt"] = (
                cipher()
                .encrypt(
                    json.dumps(
                        dict(
                            kind="lookup",
                            app=credentials[0],
                            url=result["url"],
                            actor=h.user["id"],
                            time=now(),
                            data=data,
                        )
                    ).encode()
                )
                .decode()
            )
        except affiliate.AffiliateError as error:
            result["notice"] = str(error)
        return result
    if op == "shortlink":
        p = h.product(pid)
        require(
            not h.demo
            and p["market"] == "Shopee"
            and p["status"] == "Aprovado"
            and p["revision"] == b["revision"]
            and not p["data"]["afiliado"],
            "Confira a oferta e o vínculo existente.",
        )
        credentials = h.shopee_credentials()
        require(credentials, "Configure a Shopee.")
        try:
            from .discovery import identity

            key = identity(p["data"])
            require(key, "Confira o link do produto.")
            link = connectors["Shopee"].generate_affiliate_link(
                credentials, "https://shopee.com.br/product/" + key.replace(":", "/")
            )
            if not b.get("attach"):
                return link
            cfg = c.scalar(
                select(integrations.c.data).where(integrations.c.id == "Shopee")
            )
            b = dict(b, afiliado=link, conta=cfg.get("account") or "Shopee Afiliados")
        except affiliate.AffiliateError as error:
            raise ValueError(str(error)) from None
    if op == "manual":
        if pid:
            p = h.product(pid)
            require(
                p["revision"] == b["revision"],
                "O produto foi alterado. Atualize a página.",
            )
        if b.get("data"):
            pid = h.save(b["data"], pid, receipt=b.get("receipt"))
        require(pid)
        h.decide(pid, "Aprovado", "Confirmado no editor")
        return pid
    if op in ("link", "shortlink"):
        p = h.product(pid)
        require(
            p["revision"] == b["revision"] and p["status"] == "Aprovado",
            "Atualize a oferta.",
        )
        d = p["data"]
        raw = b["afiliado"]
        require(
            raw and len(raw) <= 3000 and raw != d["url"] and b["conta"].strip(),
            "Informe o link de afiliado e o apelido da conta.",
        )
        url(raw, p["market"], h.demo)
        d.update(
            afiliado=raw,
            marketing="Pendente",
            linkOficial=op == "shortlink",
            conta=b["conta"].strip(),
            link=uid(),
            confirmado=True,
            validacao=now(),
        )
        d.pop("pronto", None)
        h.log(
            "affiliate_links",
            dict(
                url=raw,
                conta=d["conta"],
                status="Gerado pela integração"
                if op == "shortlink"
                else "Confirmado manualmente",
                origem="Shopee" if op == "shortlink" else "Manual",
            ),
            pid,
            d["link"],
        )
        h.change(p, d, revision=p["revision"] + 1)
        return
    if op == "watch":
        p = h.product(pid)
        d = p["data"]
        d["favorito"] = True
        h.change(p, d)
        h.log("product_favorites", dict(ativo=True), pid)
        h.decide(pid, "Em análise", "Acompanhamento")
        return
    if op in ("refresh", "execute"):
        result = h.search(pid if op == "execute" else None)
        return result if b.get("summary") else result["total"]
    if op == "preferences":
        d = b["data"]
        key = "profile:" + h.user["id"]
        require(
            not d.get("email") or re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", d["email"]),
            "E-mail inválido.",
        )
        values = {k: str(d.get(k, ""))[:150] for k in ("nome", "email", "channel")}
        cond = settings.c.id == key
        if c.scalar(select(settings.c.id).where(cond)):
            c.execute(update(settings).where(cond).values(data=values))
        else:
            c.execute(insert(settings).values(id=key, data=values))
        return
    if op == "editUser":
        require(
            h.admin
            and pid != h.user["id"]
            and b["role"] in ("Administrador", "Operador")
        )
        name = b["name"].strip().lower()
        require(2 <= len(name) <= 80)
        c.execute(update(users).where(users.c.id == pid).values(name=name))
        c.execute(
            update(user_roles).where(user_roles.c.user == pid).values(role=b["role"])
        )
        c.execute(delete(sessions).where(sessions.c.user == pid))
        return
    if op in ("copied", "shared"):
        require(
            not h.demo
            and h.product(pid)["data"].get("pronto") == b.get("version")
            and b.get("version")
        )
        h.log(
            "marketing_contents",
            dict(
                versao=b["version"],
                estado="Cópia" if op == "copied" else "Compartilhamento",
                canal=h.product(pid)["data"].get("rascunho", {}).get("channel"),
            ),
            pid,
        )
        return
    raise ValueError("Ação desconhecida.")
