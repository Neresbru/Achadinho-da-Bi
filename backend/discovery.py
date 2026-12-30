"""One bounded search pipeline for the UI and scheduled jobs."""

import re, time, json
from collections import Counter
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from cryptography.fernet import InvalidToken
from .domain import Product, parse, score, require, affiliate, connectors, Decimal
from .db import cipher, now, serverless
from .operations import check_rule, ordered, number, validate_rule
from .db import search_items, uid, records
from sqlalchemy import insert, select, delete
from sqlalchemy.exc import SQLAlchemyError
import os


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


def retention():
    value = os.getenv("HUB_SEARCH_RETENTION_DAYS", "1")
    return min(90, max(1, int(value))) if re.fullmatch("[0-9]{1,3}", value) else 1


def cleanup(c):
    c.execute(
        delete(search_items).where(search_items.c.created < now() - 86400 * retention())
    )


def page_request(credentials, rule, page, size, context, attempts):
    for attempt in (1, 2):
        if context["calls"] >= 10 or time.monotonic() - context["start"] > 32:
            raise affiliate.AffiliateError(
                "Limite de processamento. Execute a regra individualmente."
            )
        if context["calls"]:
            time.sleep(0.5 if attempt == 2 else 0.25)
        context["calls"] += 1
        row = dict(
            page=page, attempt=attempt, time=now(), http=None, provider=None, count=0
        )
        attempts.append(row)
        token = affiliate.trace.set(row)
        started = time.monotonic()
        try:
            nodes = connectors["Shopee"].search_products(
                credentials,
                keyword=rule.get("q", "").strip(),
                category=rule.get("categoryId", ""),
                page=page,
                limit=size,
            )
            row["count"] = len(nodes)
            return nodes
        except affiliate.RateLimit:
            context["calls"] = 10
            row["error"] = "Limite da Shopee atingido. Aguarde antes de repetir."
            raise affiliate.AffiliateError(row["error"]) from None
        except affiliate.TemporaryFailure as e:
            row["error"] = str(e)
            if attempt == 2:
                raise
        except affiliate.AffiliateError as e:
            row["error"] = str(e)
            raise
        except Exception:
            row["error"] = "Resposta inesperada durante a consulta."
            raise affiliate.AffiliateError(row["error"]) from None
        finally:
            row["ms"] = round((time.monotonic() - started) * 1000)
            affiliate.trace.reset(token)


def classify(raw, rule, known, h, external):
    data, _ = parse(split(raw))
    stamp(data, raw, now())
    key = raw["externo"]
    if key in known:
        old = known[key]["data"]
        for k in (
            "acumuladas",
            "vendas",
            "avaliacoes",
            "cupom",
            "subcategoria",
            "disponibilidade",
        ):
            data[k] = old.get(k, data.get(k))
    data.update(id=key, pontos=score(data, [], h.cfg["pesos"]))
    failed, missing = check_rule(rule, data, external)
    return data, failed, missing


def severity(stats, errors):
    if not stats.get("pages") and errors:
        return (
            "warning"
            if all(
                any(
                    t in e
                    for t in ("Cadastre e ative", "Demonstração", "não suportada")
                )
                for e in errors
            )
            else "error"
        )
    if (
        stats.get("conflicts")
        or (
            errors
            and not stats.get("matched")
            and not stats.get("incomplete")
            and any("não suportada" not in e for e in errors)
        )
    ) and not stats.get("matched"):
        return "error"
    if (
        errors
        or not stats.get("matched")
        or stats.get("incomplete")
        or stats.get("conflicts")
        or stats.get("limited")
    ):
        return "warning"
    return "success"


def search(h, rules, automatic, preview=False):
    if serverless:
        require(
            h.c.scalar(text("SELECT pg_try_advisory_xact_lock(72359002)")),
            "Busca em andamento.",
        )
    ctx = dict(calls=0, start=time.monotonic())
    credentials = None if h.demo else h.shopee_credentials()
    known = {identity(p["data"]): p for p in h.catalog() if p["market"] == "Shopee"}
    errors = [] if rules else ["Cadastre e ative uma regra para buscar ofertas."]
    aggregate = Counter(
        dict.fromkeys(
            (
                "matched",
                "new",
                "existing",
                "incomplete",
                "discarded",
                "returned",
                "repeated",
            ),
            0,
        )
    )
    seen = set()
    origin = "Teste" if preview else "Tarefa" if automatic else "Busca manual"
    run = uid()
    summaries = []
    if not preview:
        cleanup(h.c)
    if rules and automatic:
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
        rid = r["id"]
        name = rule.get("nome") or "Teste sem nome"
        execution = uid()
        markets = rule.get("markets") or (
            [rule["marketplace"]]
            if rule.get("marketplace")
            else ["Shopee", "Amazon", "Magalu"]
        )
        stats = Counter(
            dict.fromkeys(
                (
                    "matched",
                    "new",
                    "existing",
                    "incomplete",
                    "discarded",
                    "returned",
                    "repeated",
                ),
                0,
            )
        )
        issues = []
        attempts = []
        items = []
        candidates = {}
        page_keys = set()
        try:
            limit = min(100, max(1, int(number(rule.get("limite") or 30))))
        except (ValueError, TypeError):
            limit = 30
            issues.append("Limite inválido.")
        page_size = min(limit, 15)
        try:
            validate_rule(dict(rule, limite=limit))
        except (ValueError, TypeError):
            issues.append("Parâmetros de regra inválidos.")
        if h.demo:
            issues.append("Demonstração sem consulta externa.")
        elif not issues and "Shopee" in markets:
            if not credentials:
                issues.append("Shopee não configurada.")
            else:
                for page in range(1, 1 + (limit + page_size - 1) // page_size):
                    try:
                        nodes = page_request(
                            credentials, rule, page, page_size, ctx, attempts
                        )
                    except affiliate.AffiliateError as e:
                        if ctx["calls"] >= 10 or time.monotonic() - ctx["start"] > 32:
                            resume = resume or rid
                        issues.append(str(e))
                        break
                    except Exception:
                        issues.append("Falha no processamento da página " + str(page))
                        break
                    stats["pages"] += 1
                    stats["returned"] += len(nodes)
                    for n in nodes:
                        item = dict(
                            id=uid(),
                            page=page,
                            time=now(),
                            marketplace="Shopee",
                            reasons=[],
                            status="Produto inválido",
                            nome=str(n.get("productName") or "")[:200]
                            if isinstance(n, dict)
                            else "",
                        )
                        items.append(item)
                        try:
                            raw = affiliate.normalize(n)
                            key = raw["externo"]
                            item["raw"] = {
                                k: v
                                for k, v in raw.items()
                                if k not in ("notice", "afiliado", "imagem")
                            }
                            if key in page_keys:
                                item["status"] = "Produto duplicado"
                                continue
                            data, failed, missing = classify(raw, rule, known, h, True)
                            page_keys.add(key)
                            item["reasons"] = failed + missing
                            if failed:
                                item["status"] = "Fora dos critérios"
                                continue
                            item["incomplete"] = bool(missing)
                            candidates[key] = (data, raw, item)
                        except (
                            ValueError,
                            TypeError,
                            ArithmeticError,
                            AttributeError,
                            KeyError,
                        ):
                            item["reasons"] = [
                                dict(
                                    campo="Identificação, nome ou preço",
                                    recebido=item.get("raw", {}).get("preco"),
                                    esperado="ID válido, nome e preço positivo",
                                )
                            ]
                    if len(nodes) < page_size:
                        break
                # Sorting only. Reapplying a catalog match here loses provider relevance.
                selected = set(
                    ordered(
                        dict(rule, limite=limit), [v[0] for v in candidates.values()]
                    )
                )
                for key, (_, raw, item) in candidates.items():
                    if key not in selected or time.monotonic() - ctx["start"] > 44:
                        item["status"] = "Limite de processamento"
                        stats["limited"] += 1
                        if key in selected:
                            resume = resume or rid
                        continue
                    if key in seen:
                        stats["repeated"] += 1
                        item["status"] = "Repetido entre regras"
                        continue
                    if not preview:
                        try:
                            with h.c.begin_nested():
                                item["product"] = synchronize(
                                    h, known.get(key), raw, name
                                )
                            stats["existing" if key in known else "new"] += 1
                        except (IntegrityError, ValueError):
                            item["status"] = "Conflito de cadastro"
                            stats["conflicts"] += 1
                            continue
                        except SQLAlchemyError:
                            item["status"] = "Falha de gravação"
                            stats["conflicts"] += 1
                            continue
                    seen.add(key)
                    if item["incomplete"]:
                        item["status"] = "Análise manual"
                        stats["incomplete"] += 1
                    else:
                        item["status"] = "Aceito"
                        stats["matched"] += 1
        unsupported = [m for m in markets if m != "Shopee"]
        if unsupported and not h.demo:
            issues.append("Busca externa não suportada • " + ", ".join(unsupported))
        discarded = Counter()
        for x in items:
            x["discarded"] = x["status"] not in (
                "Aceito",
                "Análise manual",
                "Repetido entre regras",
            )
            if x["discarded"]:
                discarded[x["status"]] += 1
                if not x["reasons"]:
                    reason = x["status"]
                    expected = {
                        "Produto duplicado": "identificador único",
                        "Limite de processamento": limit,
                        "Conflito de cadastro": "cadastro sem conflito",
                        "Falha de gravação": "gravação concluída",
                    }
                    x["reasons"].append(
                        dict(
                            campo=reason,
                            recebido=x.get("raw", {}).get("externo"),
                            esperado=expected.get(reason, "produto válido"),
                        )
                    )
        stats["discarded"] = sum(discarded.values())
        aggregate.update(stats)
        errors.extend(name + " • " + x for x in issues)
        params = {
            k: v
            for k, v in rule.items()
            if k
            in "markets marketplace categoria categoryId subcategoria q modo excluir min max minSales maxSales metrica nota desconto avaliacoes disponivel cupom limite ordem".split()
        }
        params.update(modo=rule.get("modo") or "Ampla", limite=limit)
        summary = dict(
            stats,
            run=run,
            execution=execution,
            perfil=rid,
            nome=name,
            origem=origin,
            total=stats["matched"],
            ids=[
                x["product"]
                for x in items
                if x.get("product") and x["status"] == "Aceito"
            ],
            motivos=dict(discarded),
            erros=issues,
            externa=bool(stats["pages"]),
            attempts=attempts,
            params=params,
            level=severity(stats, issues),
            time=now(),
        )
        if preview:
            summary["items"] = items
        else:
            h.log("search_executions", summary, ident=execution)
            if items:
                h.c.execute(
                    insert(search_items),
                    [
                        dict(
                            id=x["id"],
                            execution=execution,
                            space=h.space,
                            actor=h.user["id"],
                            discarded=int(x["discarded"]),
                            data=x,
                        )
                        for x in items
                    ],
                )
        summaries.append(summary)
    result = dict(
        aggregate,
        total=aggregate["matched"],
        resume=resume,
        produtos=len(seen),
        origem=origin,
        externa=bool(aggregate["pages"]),
        regras=len(rules),
        errors=errors,
        seconds=round(time.monotonic() - ctx["start"], 2),
        run=run,
        level=severity(aggregate, errors),
    )
    if not preview:
        h.log("synchronization_jobs", result, ident=run)
    return dict(result, rules=summaries)


def history(h, b):
    table = search_items
    runs = records["search_executions"]
    page = max(1, int(b.get("page", 1)))
    size = 15
    if b.get("discarded") or b.get("execution"):
        query = (
            select(table.c.data, runs.c.data.label("summary"))
            .join(runs, runs.c.id == table.c.execution)
            .where(
                table.c.space == h.space,
                runs.c.space == h.space,
                table.c.created >= now() - 86400 * retention(),
            )
        )
        if b.get("execution"):
            query = query.where(table.c.execution == b["execution"])
        if b.get("discarded"):
            query = query.where(table.c.discarded == 1)
        rows = h.c.execute(
            query.order_by(table.c.created.desc(), table.c.id)
            .limit(size + 1)
            .offset((page - 1) * size)
        )
        result = [dict(**x.data, summary=x.summary) for x in rows]
    else:
        query = (
            select(runs)
            .where(runs.c.space == h.space)
            .order_by(runs.c.created.desc(), runs.c.id)
            .limit(size + 1)
            .offset((page - 1) * size)
        )
        result = [
            dict(x.data, execution=x.id, time=x.created) for x in h.c.execute(query)
        ]
    return dict(rows=result[:size], more=len(result) > size, days=retention())


def recover(h, b):
    item = h.c.scalar(
        select(search_items.c.data)
        .where(
            search_items.c.space == h.space,
            search_items.c.id == b["id"],
            search_items.c.discarded == 1,
            search_items.c.created >= now() - 86400 * retention(),
        )
        .with_for_update()
    )
    require(
        item and item.get("raw"),
        "Sem dados válidos para análise. Consulte o produto novamente.",
    )
    raw = item["raw"]
    key = raw["externo"]
    known = {identity(p["data"]): p for p in h.catalog() if p["market"] == "Shopee"}
    rule = {}
    if b.get("profile"):
        rule = next(
            (x["data"] for x in h.get("search_profiles") if x["id"] == b["profile"]),
            None,
        )
        require(rule, "Regra não encontrada.")
    _, failed, absent = classify(raw, rule, known, h, False)
    if failed:
        h.log(
            "audit_logs",
            dict(
                ação="Reprocessamento fora dos critérios",
                registro=item["id"],
                regra=b.get("profile"),
            ),
        )
        return dict(accepted=False, reasons=failed + absent)
    if key in known:
        pid = known[key]["id"]
        h.decide(pid, "Pendente", "Encaminhado para análise pelo operador")
        p = h.product(pid)
        h.change(p, dict(p["data"], recoveredAt=now()))
    else:
        pid = h.save(split(raw), source="Recuperada")
        p = h.product(pid)
        d = p["data"]
        stamp(d, raw, item["time"])
        d["regra"] = rule.get("nome")
        h.change(p, d)
    h.log(
        "audit_logs",
        dict(
            ação="Recuperar descarte",
            registro=item["id"],
            produto=pid,
            regra=b.get("profile"),
        ),
    )
    return dict(accepted=True, id=pid, reasons=absent)
