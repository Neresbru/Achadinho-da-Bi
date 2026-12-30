"""One bounded search pipeline for the UI and scheduled jobs."""

import re, time, json
from collections import Counter
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from cryptography.fernet import InvalidToken
from .domain import Product, parse, score, require, affiliate, connectors, Decimal
from .db import cipher, now, serverless
from .operations import evaluate, matches


def identity(d):
    try:
        pair = affiliate.ids(d.get("url", ""))
        if pair:
            return ":".join(pair)
    except ValueError:
        pass
    if re.fullmatch("[1-9][0-9]{0,18}:[1-9][0-9]{0,18}", d.get("externo", "")):
        return d["externo"]


def stamp(d, raw, at):
    d["sync"] = at
    d["fonte"] = "Shopee Affiliate • productOfferV2"
    d["categoryIds"] = re.findall("[0-9]+", raw.get("categoria", ""))
    d["vendas_api"] = (
        int(raw["vendas_api"]) if raw.get("vendas_api") is not None else None
    )
    d["apiFields"] = [
        k
        for k in (
            "nome",
            "preco",
            "nota",
            "imagem",
            "categoria",
            "desconto_informado",
            "externo",
        )
        if raw.get(k) not in ("", None)
    ]
    d["apiSnapshot"] = {
        k: raw[k]
        for k in (
            "externo",
            "nome",
            "categoria",
            "preco",
            "nota",
            "vendas_api",
            "desconto_informado",
        )
        if k in raw
    }
    d["apiPrice"] = raw.get("preco")
    d["apiDiscount"] = raw.get("desconto_informado")


def official(h, d, raw):
    if raw.get("afiliado") and d.get("afiliado") == raw["afiliado"]:
        from .db import integrations, select

        cfg = (
            h.c.scalar(select(integrations.c.data).where(integrations.c.id == "Shopee"))
            or {}
        )
        d.update(
            linkOficial=True,
            confirmado=True,
            conta=cfg.get("account") or "Shopee Afiliados",
            validacao=now(),
        )


def manual_meta(h, d, old, receipt):
    if old:
        for k in (
            "sync",
            "fonte",
            "categoryIds",
            "vendas_api",
            "apiFields",
            "apiPrice",
            "apiSnapshot",
            "dates",
            "apiDiscount",
            "regra",
            "correcoes",
            "manualAt",
            "gerado",
            "statusAt",
            "responsavel",
            "precoPendente",
        ):
            if k in old:
                d[k] = old[k]
        corrections = set(old.get("correcoes", []))
        for k in old.get("apiFields", []):
            if d.get(k) != old.get(k):
                corrections.add(k)
        d["correcoes"] = sorted(corrections)
    elif receipt and not h.demo:
        try:
            r = json.loads(cipher().decrypt(receipt.encode(), ttl=3600))
        except InvalidToken:
            raise ValueError("Consulta expirada. Consulte novamente.") from None
        require(
            r["kind"] == "lookup"
            and r["actor"] == h.user["id"]
            and d["marketplace"] == "Shopee"
        )
        raw = r["data"]
        require(d["url"] == r["url"], "Link alterado. Consulte novamente.")
        stamp(d, raw, r["time"])
        credentials = h.shopee_credentials()
        if credentials and r.get("app") == credentials[0]:
            official(h, d, raw)
        for k in d["apiFields"]:
            require(
                str(d[k]) == str(raw[k]),
                "O campo consultado mudou. Consulte novamente.",
            )
    for key in (
        "original",
        "acumuladas",
        "vendas_publicas",
        "vendas",
        "avaliacoes",
        "disponibilidade",
    ):
        if d.get(key) != old.get(key) and d.get(key) not in (None, "", "Não informada"):
            d.setdefault("dates", {})[key] = now()
    if any(
        d.get(k) != old.get(k)
        for k in (
            "original",
            "acumuladas",
            "vendas_publicas",
            "avaliacoes",
            "disponibilidade",
        )
    ):
        d["manualAt"] = now()


def split(raw):
    raw = dict(raw)
    for k in ("notice", "vendas_api"):
        raw.pop(k, None)
    return dict(raw, marketplace="Shopee")


def synchronize(h, p, raw, rule=None):
    require(raw.get("preco") and Decimal(raw["preco"]) > 0, "Preço indisponível")
    if not p:
        pid = h.save(split(raw), source="Automática")
        p = h.product(pid)
        d = p["data"]
        d["regra"] = rule
        stamp(d, raw, now())
        h.change(p, d)
        return pid
    p = h.product(p["id"])
    old = p["data"]
    d = dict(old)
    locked = set(old.get("correcoes", []))
    if not old.get("sync"):
        locked.update(k for k in ("nome", "imagem", "categoria", "nota") if old.get(k))
    d["correcoes"] = sorted(locked)
    for k in ("preco", "nota", "imagem", "nome", "categoria", "desconto_informado"):
        if k not in locked and (k in raw or k in old.get("apiFields", [])):
            d[k] = raw.get(k, "" if k in ("imagem", "categoria") else None)
    if not d.get("externo"):
        d["externo"] = raw["externo"]
    if not d.get("afiliado") and raw.get("afiliado") and raw["afiliado"] != d["url"]:
        d["afiliado"] = raw["afiliado"]
        official(h, d, raw)
        d.pop("cienciaEstoque", None)
    if d.get("original") and (
        Decimal(d["preco"]) != Decimal(old["preco"])
        or (
            raw.get("desconto_informado") is not None
            and int(raw["desconto_informado"]) != old.get("desconto")
        )
    ):
        d["precoPendente"] = d.pop("original")
    validated, keys = parse({k: d[k] for k in Product.model_fields if k in d})
    d.update(validated)
    stamp(d, raw, now())
    changed = [
        k
        for k in ("nome", "preco", "original", "desconto", "nota", "imagem", "afiliado")
        if d.get(k) != old.get(k)
    ]
    if "preco" in locked and Decimal(d["preco"]) != Decimal(raw["preco"]):
        d["verificacao"] = ""
        if d.get("pronto"):
            changed.append("Conferir preço corrigido")
    if changed:
        h.log(
            "product_prices",
            dict(
                preco=d["preco"],
                original=d["original"],
                desconto=d["desconto"],
                disponibilidade=d["disponibilidade"],
                origem=d["fonte"],
                alterações=changed,
            ),
            p["id"],
        )
        d.update(
            desatualizado=True,
            verificacao="",
            marketing="Reprovado"
            if old.get("marketing") == "Reprovado"
            else "Pendente",
            statusAt=now(),
        )
        for k in (
            "pronto",
            "rascunho",
            "versao",
            "arte",
            "cienciaEstoque",
            "imagemAprovada",
        ):
            d.pop(k, None)
    if old.get("nome") == d["nome"] or p["name"].startswith("shopee:"):
        keys["name"] = p["name"]
    h.change(p, d, revision=p["revision"] + bool(changed), **keys)
    return p["id"]


def refresh(h, pid):
    p = h.product(pid)
    require(not h.demo and p["market"] == "Shopee", "Operação não suportada.")
    key = identity(p["data"])
    credentials = h.shopee_credentials()
    require(key and credentials, "Confira a URL e configure a Shopee.")
    try:
        raw = connectors["Shopee"].get_product_details(
            credentials, tuple(key.split(":"))
        )
    except affiliate.AffiliateError as e:
        raise ValueError(str(e) + " Dados anteriores mantidos.") from None
    synchronize(h, p, raw)
    return "Consulta concluída. Confira preço original e estoque manualmente."


def search(h, rules, automatic):
    from .operations import number

    if serverless:
        require(
            h.c.scalar(text("SELECT pg_try_advisory_xact_lock(72359002)")),
            "Busca em andamento.",
        )
    start = time.monotonic()
    credentials = None if h.demo else h.shopee_credentials()
    known = {identity(p["data"]): p for p in h.catalog() if p["market"] == "Shopee"}
    errors = [] if rules else ["Cadastre e ative uma regra para buscar ofertas."]
    aggregate = Counter()
    seen = set()
    origin = "Tarefa" if automatic else "Busca manual"
    calls = 0
    if rules and automatic:
        # Resume at the first unfinished rule on the next scheduled invocation.
        last = next(
            (
                j["data"]
                for j in h.get("synchronization_jobs")
                if j["data"].get("origem") == origin
            ),
            {},
        )
        offset = next(
            (i for i, r in enumerate(rules) if r["id"] == last.get("resume")), 0
        )
        rules = rules[offset:] + rules[:offset]
    resume = None
    for r in rules:
        rule = r["data"]
        markets = rule.get("markets") or (
            [rule["marketplace"]]
            if rule.get("marketplace")
            else ["Shopee", "Amazon", "Magalu"]
        )
        reasons = Counter()
        stats = Counter()
        issues = []
        if h.demo:
            issues.append("Demonstração • apenas catálogo local")
        elif "Shopee" in markets:
            if not credentials:
                issues.append("Shopee não configurada.")
            else:
                limit = min(100, int(number(rule.get("limite") or 30)))
                candidates = {}
                page_size = min(limit, 15)
                for page in range(1, 1 + (limit + page_size - 1) // page_size):
                    if calls >= 10 or time.monotonic() - start > 32:
                        resume = resume or r["id"]
                        issues.append(
                            "Limite do lote atingido. Execute a regra individualmente."
                        )
                        break
                    if calls:
                        time.sleep(0.25)
                    calls += 1
                    try:
                        nodes = connectors["Shopee"].search_products(
                            credentials,
                            keyword=rule.get("q", "").strip(),
                            category=rule.get("categoryId", ""),
                            limit=page_size,
                            page=page,
                        )
                    except affiliate.RateLimit:
                        calls = 10
                        resume = resume or r["id"]
                        issues.append(
                            "Limite da Shopee atingido. Aguarde antes de repetir."
                        )
                        break
                    except affiliate.AffiliateError as e:
                        issues.append(str(e))
                        break
                    stats["pages"] += 1
                    stats["returned"] += len(nodes)
                    for n in nodes:
                        try:
                            raw = affiliate.normalize(n)
                            key = raw["externo"]
                            if key in candidates:
                                reasons["Repetido na regra"] += 1
                                continue
                            data, _ = parse(split(raw))
                            stamp(data, raw, now())
                            if key in known:
                                previous = known[key]["data"]
                                for k in (
                                    "acumuladas",
                                    "vendas",
                                    "avaliacoes",
                                    "cupom",
                                    "subcategoria",
                                    "disponibilidade",
                                ):
                                    data[k] = previous.get(k, data.get(k))
                            data.update(id=key, pontos=score(data, [], h.cfg["pesos"]))
                            missing = set()
                            if not matches(rule, data, missing):
                                reasons[
                                    ", ".join(sorted(missing)) or "Fora dos critérios"
                                ] += 1
                                continue
                            candidates[key] = (data, raw)
                        except (ValueError, TypeError, ArithmeticError):
                            reasons["Campos obrigatórios ausentes ou inválidos"] += 1
                    if len(nodes) < page_size:
                        break
                selected, _ = evaluate(
                    dict(rule, limite=limit), [v[0] for v in candidates.values()]
                )
                if len(candidates) > len(selected):
                    reasons["Limite da regra"] += len(candidates) - len(selected)
                for key in selected:
                    if time.monotonic() - start > 44:
                        issues.append("Lote interrompido pelo tempo disponível.")
                        break
                    stats["matched"] += 1
                    if key in seen:
                        stats["repeated"] += 1
                        continue
                    try:
                        with h.c.begin_nested():
                            pid = synchronize(
                                h, known.get(key), candidates[key][1], rule["nome"]
                            )
                        seen.add(key)
                        stats["existing" if key in known else "new"] += 1
                    except (IntegrityError, ValueError):
                        reasons["Conflito de cadastro ou dados inválidos"] += 1
        unsupported = [m for m in markets if m != "Shopee"]
        if unsupported and not h.demo:
            issues.append("Busca externa não suportada • " + ", ".join(unsupported))
        stats["discarded"] = sum(reasons.values())
        aggregate.update(stats)
        errors.extend(rule["nome"] + " • " + x for x in issues)
        h.log(
            "search_executions",
            dict(
                stats,
                perfil=r["id"],
                nome=rule["nome"],
                origem=origin,
                total=stats["matched"],
                motivos=dict(reasons),
                erros=issues,
            ),
        )
    result = dict(
        aggregate,
        total=len(seen),
        resume=resume,
        produtos=len(seen),
        origem=origin,
        externa=bool(aggregate["pages"]),
        regras=len(rules),
        errors=errors,
        seconds=round(time.monotonic() - start, 2),
    )
    h.log("synchronization_jobs", result)
    return result
