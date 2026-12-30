from . import discovery
from .scheduler import task, save_task
from .operations import validate_rule, overview, operate
import csv, io, json
from sqlalchemy import or_, and_, func
from .domain import *
from .db import *


def rows(c, t, *conditions):
    return [
        dict(r)
        for r in c.execute(
            select(t).where(*conditions).order_by(t.c.created.desc(), t.c.id)
        ).mappings()
    ]


class Hub:
    def __init__(self, c, user, space):
        self.c, self.user, self.space = c, user, space
        self.demo = space == "demo"
        self.admin = user["role"] == "Administrador"
        self.cfg = c.scalar(select(settings.c.data).where(settings.c.id == "config"))

    def log(self, key, d, product=None, ident=None):
        t = records[key]
        ident = ident or uid()
        args = dict(space=self.space, actor=self.user["id"], id=ident, data=d)
        if product:
            args["product"] = product
        self.c.execute(insert(t).values(**args))
        return ident

    def get(self, key):
        t = records[key]
        return rows(self.c, t, t.c.space == self.space)

    def catalog(self):
        return rows(self.c, products, products.c.space == self.space)

    def product(self, id):
        p = (
            self.c.execute(
                select(products)
                .where(products.c.id == id, products.c.space == self.space)
                .with_for_update()
            )
            .mappings()
            .first()
        )
        require(p, "Produto não encontrado.")
        return p

    def change(self, p, d, **kw):
        self.c.execute(
            update(products).where(products.c.id == p["id"]).values(data=d, **kw)
        )

    def save(
        self, raw, id=None, source="Manual", preview=False, seen=None, receipt=None
    ):
        d, keys = parse(raw, self.demo, preview, self.c)
        if (
            d["marketplace"] == "Shopee"
            and keys["external"]
            and discovery.identity(d) == keys["external"]
        ):
            keys["name"] = "shopee:" + keys["external"]
        clauses = [
            products.c[k] == keys[k] for k in ["name", "url", "external"] if keys[k]
        ]
        require(
            not self.c.scalar(
                select(products.c.id).where(
                    products.c.space == self.space,
                    products.c.market == keys["market"],
                    products.c.id != (id or ""),
                    or_(*clauses),
                )
            ),
            "Produto duplicado.",
        )
        if seen != None:
            identifiers = {
                (keys["market"], k, keys[k])
                for k in ("name", "external", "url")
                if keys[k]
            }
            require(not identifiers.intersection(seen), "Repetido no arquivo.")
            seen.update(identifiers)
        if preview:
            return
        old = {}
        if id:
            p = self.product(id)
            old = p["data"]
            require(p["market"] == keys["market"], "Marketplace não pode ser alterado.")
            if (
                old["preco"] != d["preco"]
                or old["disponibilidade"] != d["disponibilidade"]
            ):
                d["verificacao"] = ""
        else:
            id = uid()
        if old.get("externo") and old.get("sync"):
            require(
                old["externo"] == d["externo"] and old["url"] == d["url"],
                "Preserve a identidade do produto sincronizado.",
            )
        discovery.manual_meta(self, d, old, receipt)
        if source == "Automática":
            discovery.official(self, d, raw)
        d["marketing"] = "Pendente"
        d["statusAt"] = now()
        if d.get("original"):
            d.pop("precoPendente", None)
        d.update(
            origem=old.get("origem", source),
            favorito=old.get("favorito", False),
            confirmado=bool(d.get("linkOficial")),
        )
        if old and all(
            old[k] == d[k] for k in ("conta", "afiliado", "externo", "url", "nome")
        ):
            d.update(
                confirmado=old["confirmado"],
                linkOficial=old.get("linkOficial", False),
                validacao=old.get("validacao"),
                link=old.get("link"),
            )
        else:
            d["link"] = uid()
        if old:
            if old.get("rascunho") or old.get("desatualizado"):
                d["desatualizado"] = True
            state = "Pendente"
            drop = (Decimal(old["preco"]) - keys["price"]) * 100 / Decimal(old["preco"])
            changed = (drop > 0 and drop >= self.cfg.get("queda", 10)) or (
                old["disponibilidade"] != "Disponível"
                and d["disponibilidade"] == "Disponível"
            )
            if p["status"] in ("Rejeitado", "Arquivado") and not changed:
                state = p["status"]
            if p["status"] == "Em análise":
                state = "Em análise"
            if changed:
                d["mudanca"] = "Preço reduzido" if drop > 0 else "Disponível novamente"
            self.change(p, d, revision=p["revision"] + 1, status=state, **keys)
        else:
            self.c.execute(
                insert(products).values(
                    id=id,
                    space=self.space,
                    actor=self.user["id"],
                    data=d,
                    status="Pendente",
                    **keys,
                )
            )
        if d["link"] != old.get("link"):
            self.log(
                "affiliate_links",
                dict(
                    url=d["afiliado"],
                    conta=d["conta"],
                    origem=source,
                    status="Gerado pela integração"
                    if d.get("linkOficial")
                    else "Formato validado"
                    if d["afiliado"]
                    else "Ausente",
                ),
                id,
                d["link"],
            )
        if d["imagem"]:
            self.log(
                "product_images",
                dict(imagem=d["imagem"], adicionais=d["adicionais"]),
                id,
            )
        if d["nota"]:
            self.log(
                "product_reviews", dict(nota=d["nota"], quantidade=d["avaliacoes"]), id
            )
        changes = []
        if old:
            if Decimal(d["preco"]) != Decimal(old["preco"]):
                changes.append(
                    "Redução"
                    if Decimal(d["preco"]) < Decimal(old["preco"])
                    else "Aumento"
                )
            if d["desconto"] != old["desconto"]:
                changes.append("Desconto alterado")
            if d["disponibilidade"] != old["disponibilidade"]:
                changes.append(d["disponibilidade"])
        self.log(
            "product_prices",
            {
                **{
                    k: d[k]
                    for k in ("preco", "original", "desconto", "disponibilidade")
                },
                "origem": source,
                "alterações": changes,
            },
            id,
        )
        return id

    def decide(self, id, state, note):
        p = self.product(id)
        require(
            state in ("Pendente", "Em análise", "Aprovado", "Rejeitado", "Arquivado")
        )
        d = p["data"]
        if state == "Pendente" and d.get("favorito"):
            d["favorito"] = False
            self.log("product_favorites", dict(ativo=False), id)
        if state != "Aprovado" and d.pop("pronto", None):
            d["marketing"] = "Pendente"
        self.change(p, d, status=state)
        self.log("product_approvals", dict(estado=state, observacao=note), id)

    def search(self, profile=None, automatic=False):

        rules = [
            x
            for x in self.get("search_profiles")
            if (x["id"] == profile if profile else x["data"].get("ativo"))
        ]
        if profile:
            require(rules, "Regra não encontrada.")
        return discovery.search(self, rules, automatic)

    def snapshot(self):
        out = dict(
            user=self.user,
            space=self.space,
            cfg=self.cfg,
            products=[],
            names=dict(self.c.execute(select(users.c.id, users.c.name)).all()),
        )
        for key in "product_prices product_approvals affiliate_links marketing_versions marketing_contents marketing_assets campaigns publications search_profiles import_batches".split():
            out[key] = self.get(key)
        for p in self.catalog():
            d = p.pop("data")
            d.setdefault("marketing", "Aprovado" if d.get("pronto") else "Pendente")
            d["expira"] = min(
                timestamp(d["verificacao"]) + self.cfg["horas"] * 3600
                if d["verificacao"]
                else 0,
                timestamp(d["validade"]) if d.get("validade") else 10**12,
            )
            d["modeloMensagem"] = message("{texto}", d["afiliado"], self.demo)
            d["divulgado"] = any(
                x["product"] == p["id"]
                and x["data"].get("versao") == d.get("pronto")
                and d.get("pronto")
                for x in out["publications"]
            )
            prices = [
                x["data"] for x in out["product_prices"] if x["product"] == p["id"]
            ]
            out["products"].append(
                dict(
                    **d,
                    id=p["id"],
                    actor=p["actor"],
                    created=p["created"],
                    updated=p["updated"],
                    status=p["status"],
                    revision=p["revision"],
                    bloqueio=validity(d, self.cfg["horas"]),
                    pontos=score(d, prices, self.cfg["pesos"]),
                )
            )
        if self.admin:
            for key in (
                "commissions",
                "audit_logs",
                "integration_logs",
                "click_events",
            ):
                out[key] = self.get(key)
            out["users"] = [
                dict(r)
                for r in self.c.execute(
                    select(
                        users.c.id, users.c.name, users.c.active, user_roles.c.role
                    ).join(user_roles)
                ).mappings()
            ]
            out["integrations"] = {
                r["id"]: r["data"] for r in rows(self.c, integrations)
            }
        out["externalScheduler"] = serverless
        out["triggerSecret"] = len(os.getenv("CRON_SECRET", "")) >= 32
        out["task"] = task(self.c, self.space)
        overview(self, out)
        return out

    def batch(self, b):
        content = b["csv"].lstrip("\ufeff")
        require(
            content.strip() and len(content) < 2000000, "Arquivo vazio ou muito grande."
        )
        reader = csv.DictReader(
            io.StringIO(content),
            delimiter=";" if ";" in content.splitlines()[0] else ",",
        )
        require(
            {"nome", "preco", "marketplace"}
            <= set(reader.fieldnames or [])
            <= set(Product.model_fields),
            "Confira o modelo de colunas.",
        )
        seen = set()
        results = []
        for n, row in enumerate(reader, 2):
            require(n <= 501, "Máximo de 500 linhas.")
            try:
                self.save(row, source="CSV", preview=not b.get("confirm"), seen=seen)
                status = "OK"
            except (ValueError, TypeError, AttributeError) as e:
                status = str(e) if type(e) == ValueError else "Registro inválido"
            results.append(dict(linha=n, nome=row.get("nome"), status=status))
        if b.get("confirm"):
            batch = self.log("import_batches", dict(total=len(results), linhas=results))
            for x in results:
                if x["status"] != "OK":
                    self.log("import_errors", dict(lote=batch, **x))
        return results

    def run(self, op, b):
        c = self.c
        id = b.get("id")
        if op == "state":
            return self.snapshot()
        if op == "report":
            require(self.admin)
            reader = csv.DictReader(
                io.StringIO(b["csv"].lstrip(chr(65279))), delimiter=";"
            )
            require(
                reader.fieldnames
                == [
                    "referencia",
                    "marketplace",
                    "cliques",
                    "vendas",
                    "valor",
                    "estado",
                ],
                "Use o modelo de relatório.",
            )
            for i, row in enumerate(reader):
                require(i < 500, "Máximo de 500 linhas.")
                self.run("finance", dict(data=row))
            return
        if op in (
            "config",
            "user",
            "toggle",
            "integration",
            "demo",
            "finance",
            "clear",
        ):
            require(self.admin, "Acesso administrativo necessário.")
        if op == "searchHistory":
            return discovery.history(self, b)
        if op == "testRule":
            validate_rule(b["data"])
            return discovery.search(
                self, [dict(id="preview", data=b["data"])], False, True
            )
        if op == "recoverItem":
            return discovery.recover(self, b)
        self.log("audit_logs", {"ação": op, "registro": str(id or "")[:50]})
        if op in (
            "manual",
            "watch",
            "lookup",
            "shortlink",
            "link",
            "refresh",
            "execute",
            "preferences",
            "editUser",
            "copied",
            "shared",
        ):
            return operate(self, op, b)
        if op == "task":
            return save_task(self, b)
        if op == "syncProduct":
            return discovery.refresh(self, id)
        if op in ("rejectAd", "reopenAd"):
            p = self.product(id)
            d = p["data"]
            require(
                p["revision"] == b["revision"] and b.get("version") == d.get("versao"),
                "Atualize a oferta.",
            )
            state = "Reprovado" if op == "rejectAd" else "Pendente"
            note = str(b.get("note", ""))[:500]
            self.log(
                "marketing_contents",
                dict(
                    estado=state,
                    motivo=note,
                    versao=d.get("versao"),
                    canal=b.get("channel"),
                    conteudo=message(b.get("text", ""), d["afiliado"], self.demo)
                    if b.get("text")
                    else "",
                    imagem=d.get("imagem"),
                ),
                id,
            )
            d.update(
                marketing=state,
                motivo=note,
                statusAt=now(),
                responsavel=self.user["id"],
            )
            d.pop("pronto", None)
            d["versao"] = uid()
            if op == "reopenAd":
                d.pop("rascunho", None)
            self.change(p, d)
            return
        if op == "prepare":
            require(b.get("reviewed") is True, "Revise e aprove a publicidade.")

            p = self.product(id)
            require(
                p["revision"] == b["revision"]
                and p["data"].get("arte") == b.get("asset"),
                "A oferta mudou. Atualize e revise.",
            )
            require(
                b.get("previous") == p["data"].get("versao"),
                "A versão mudou. Recarregue.",
            )
            require(
                not b.get("useArt") or p["data"].get("arte"), "Salve a arte escolhida."
            )
            if b.get("verified"):
                self.marketing("verify", b)
            draft = p["data"].get("rascunho") or {}
            if (
                draft.get("text") != b["text"].strip()
                or draft.get("channel") != b["channel"]
                or draft.get("revision") != p["revision"]
                or (
                    p["data"].get("pronto")
                    and p["data"].get("mensagem")
                    != message(b["text"], p["data"]["afiliado"], self.demo)
                )
                or bool(draft.get("useArt")) != bool(b.get("useArt"))
            ):
                self.marketing("draft", b)
            data = self.product(id)["data"]
            b["version"] = data["versao"]
            if not data.get("pronto"):
                self.marketing("approve", b)
            if self.demo:
                reason = validity(data, self.cfg["horas"])
                require(not reason, reason)
                return dict(version=b["version"])
            return dict(version=b["version"], message=self.marketing("share", b))
        if op == "save":
            return self.save(b["data"], id)
        if op == "csv":
            return self.batch(b)
        if op == "decide":
            for pid in b["ids"]:
                self.decide(pid, b["status"], b.get("note", ""))
            return
        if op in (
            "favorite",
            "verify",
            "confirm",
            "generate",
            "draft",
            "approve",
            "asset",
            "publish",
            "share",
            "copylink",
        ):
            return self.marketing(op, b)
        if op == "demo":
            require(self.demo)
            if self.catalog():
                raise ValueError("Limpe a demonstração antes de carregar novamente.")
            for i, raw in enumerate(connectors["Demo"].search_products(limit=32)):
                pid = self.save(raw, source="Demonstração")
                if i % 4 == 1:
                    self.decide(pid, "Aprovado", "Demonstração")
                    for a in (
                        ["confirm"]
                        + (["verify"] if i % 9 else [])
                        + ["draft"]
                        + (["approve"] if i % 8 == 1 and i % 9 else [])
                    ):
                        self.marketing(
                            a,
                            dict(
                                id=pid,
                                version=self.product(pid)["data"].get("versao"),
                                channel="WhatsApp",
                                text=template(
                                    self.product(pid)["data"],
                                    "WhatsApp",
                                    "Achadinhos",
                                    0,
                                ),
                                origin="Modelo local",
                            ),
                        )
                elif i % 4 == 2:
                    self.decide(pid, "Rejeitado", "Demonstração")
            self.log("synchronization_jobs", {"origem": "Demo", "produtos": 32})
            return
        if op == "clear":
            require(self.demo)
            c.execute(delete(settings).where(settings.c.id == "task:demo"))
            for t in [*records.values(), products]:
                c.execute(delete(t).where(t.c.space == "demo"))
            return
        if op == "config":
            d = b["data"]
            require(
                1 <= int(d["limite"]) <= 500
                and 1 <= int(d["horas"]) <= 720
                and len(d["pesos"]) == 6
                and min(d["pesos"]) >= 0
                and sum(d["pesos"]) == 100,
                "Verifique os limites e a soma dos pesos (100).",
            )
            c.execute(
                update(settings)
                .where(settings.c.id == "config")
                .values(
                    data=dict(
                        limite=int(d["limite"]),
                        horas=int(d["horas"]),
                        pesos=d["pesos"],
                        queda=max(0, min(100, int(d.get("queda", 10)))),
                        perfil=str(d.get("perfil", "Achadinho da Bi"))[:100],
                        channel=d.get("channel", "WhatsApp"),
                    )
                )
            )
            return
        if op == "user":
            require(
                len(rows(c, users)) < self.cfg["limite"], "Limite de usuários atingido."
            )
            account(c, b["name"], b["password"], b["role"])
            return
        if op == "toggle":
            require(id != self.user["id"])
            c.execute(
                update(users).where(users.c.id == id).values(active=1 - users.c.active)
            )
            c.execute(delete(sessions).where(sessions.c.user == id))
            return
        if op == "password":
            try:
                password.verify(
                    c.scalar(select(users.c.hash).where(users.c.id == self.user["id"])),
                    b["old"],
                )
            except Exception:
                raise ValueError("Senha atual incorreta.")
            account(c, self.user["name"], b["password"], reset=True)
            return
        if op == "integration":
            return self.integration(b)
        if op in ("profile", "campaign", "finance"):
            key = {
                "profile": "search_profiles",
                "campaign": "campaigns",
                "finance": "commissions",
            }[op]
            t = records[key]
            d = b["data"]
            if op == "profile" and not b.get("remove"):
                validate_rule(d)
            if op == "finance":
                require(
                    d["estado"] in ("Estimada", "Pendente", "Confirmada", "Cancelada")
                )
                d["valor"] = str(
                    Decimal(d["valor"].replace(",", ".")).quantize(Decimal(".01"))
                )
                require(0 <= Decimal(d["valor"]) < 10**12)
                for k in ["cliques", "vendas"]:
                    if d.get(k):
                        require(int(d[k]) >= 0)
            else:
                require(d["nome"].strip())
            if op == "campaign":
                for pid in d.get("produtos", []):
                    self.product(pid)
            if id:
                cond = and_(t.c.id == id, t.c.space == self.space)
                require(c.scalar(select(t.c.id).where(cond)))
                if b.get("remove") and op == "profile":
                    c.execute(delete(t).where(cond))
                else:
                    c.execute(update(t).where(cond).values(data=d))
            else:
                id = self.log(key, d)
            if op == "campaign":
                t = records["campaign_products"]
                for x in self.get("campaign_products"):
                    if x["data"]["campanha"] == id:
                        c.execute(delete(t).where(t.c.id == x["id"]))
                for pid in d.get("produtos", []):
                    self.log("campaign_products", {"campanha": id}, pid)
            return id
        raise ValueError("Ação desconhecida.")

    def shopee_credentials(self):
        row = (
            self.c.execute(select(integrations).where(integrations.c.id == "Shopee"))
            .mappings()
            .first()
        )
        if (
            self.demo
            or not row
            or not row["secret"]
            or row["data"].get("format") != "shopee1"
        ):
            return None
        return json.loads(cipher().decrypt(row["secret"].encode()))

    def integration(self, b):
        name, action = b["name"], b["action"]
        require(name in (*connectors, "OpenAI"))
        require(
            (name == "Demo") == self.demo,
            "Troque de ambiente para gerenciar esse conector.",
        )
        t = integrations
        pred = t.c.id == name
        row = self.c.execute(select(t).where(pred)).mappings().first()
        d = row["data"] if row else {}
        secret = row["secret"] if row else None
        if action == "Remover":
            self.c.execute(delete(t).where(pred))
            status = "Não configurada"
        elif name in domains:
            require(action in ("Salvar", "Testar"))
            if name == "Shopee":
                if action == "Salvar":
                    app = str(b.get("appId", "")).strip()
                    key = b.get("secret", "").strip()
                    if app or key or not self.shopee_credentials():
                        require(
                            re.fullmatch("[0-9]{1,32}", app) and 0 < len(key) <= 512,
                            "Informe App ID numérico e Secret da API.",
                        )
                        secret = (
                            cipher().encrypt(json.dumps([app, key]).encode()).decode()
                        )
                        d = dict(format="shopee1", status="Não testada")
                    d["account"] = str(b.get("account", "")).strip()[:100]
                else:
                    d["status"] = connectors[name].test_connection(
                        self.shopee_credentials()
                    )["status"]
            else:
                d["status"] = affiliate.UNSUPPORTED
                if action == "Salvar":
                    d["account"] = str(b.get("account", "")).strip()[:100]
            status = d["status"]
            if row:
                self.c.execute(update(t).where(pred).values(secret=secret, data=d))
            else:
                self.c.execute(insert(t).values(id=name, secret=secret, data=d))
        else:
            if action == "Salvar":
                require(
                    not self.demo or name == "Demo",
                    "Configure integrações no ambiente real.",
                )
                if name == "OpenAI":
                    require(
                        re.fullmatch(r"[a-zA-Z0-9_.:-]{1,100}", b.get("model", "")),
                        "Informe o identificador do modelo.",
                    )
                if b.get("secret"):
                    secret = cipher().encrypt(b["secret"].encode()).decode()
                d = dict(
                    model=b.get("model", ""),
                    expiry=b.get("expiry", ""),
                    account=str(b.get("account", ""))[:100],
                    interval=b.get("interval", ""),
                    status="Configurada",
                )
            elif action == "Desativar":
                d["status"] = "Inativa"
            elif action in ("Testar", "Ativar", "Sincronizar"):
                if name == "OpenAI":
                    require(secret, "Configure a chave.")
                    require(action != "Sincronizar", "OpenAI não sincroniza produtos.")
                    try:
                        ok = openai(
                            cipher().decrypt(secret.encode()).decode(), d["model"]
                        )
                    except ValueError:
                        ok = False
                    d["status"] = (
                        (
                            "Ativa"
                            if action == "Ativar" or d.get("status") == "Ativa"
                            else "Teste concluído"
                        )
                        if ok
                        else "Erro de conexão"
                    )
                elif name == "Demo" and action == "Sincronizar":
                    self.run("demo", {})
                    d["status"] = "Modo demonstração"
                else:
                    d["status"] = connectors[name].test_connection()["status"]
            else:
                raise ValueError()
            if d.get("expiry") and timestamp(d["expiry"]) < now():
                d["status"] = "Token expirado"
            status = d["status"]
            if row:
                self.c.execute(update(t).where(pred).values(secret=secret, data=d))
            else:
                self.c.execute(insert(t).values(id=name, secret=secret, data=d))
        self.log("integration_logs", dict(nome=name, acao=action, resultado=status))
        return status

    def marketing(self, op, b):
        id = b["id"]
        p = self.product(id)
        d = p["data"]
        rev = p["revision"]
        channel = b.get("channel", "WhatsApp")
        require(channel in channels)
        if op == "favorite":
            d["favorito"] = not d["favorito"]
            self.log("product_favorites", {"ativo": d["favorito"]}, id)
        elif op == "confirm":
            require(
                d["afiliado"] and d["conta"].strip(),
                "Informe link e conta de afiliado.",
            )
            d["confirmado"] = True
            d["validacao"] = now()
            self.log(
                "affiliate_links",
                dict(
                    versao=d["link"], status="Confirmado manualmente", url=d["afiliado"]
                ),
                id,
            )
        elif op == "verify":
            require(
                d["disponibilidade"] != "Indisponível",
                "Produto indisponível.",
            )
            require(
                not d["validade"] or timestamp(d["validade"]) > now(),
                "Edite a validade da oferta expirada.",
            )
            if d["disponibilidade"] == "Não informada":
                require(
                    b.get("acknowledge") is True,
                    "Confirme ciência do estoque não informado.",
                )
                d["cienciaEstoque"] = dict(actor=self.user["id"], time=now())
            d["verificacao"] = datetime.now(zone).isoformat(timespec="seconds")[:19]
        elif op == "copylink":
            require(not self.demo and d["confirmado"], "Link não confirmado.")
            return d["afiliado"]
        else:
            require(p["status"] == "Aprovado", "Aprovação do produto necessária.")
            if op == "generate":
                require(b.get("revision", rev) == rev, "A oferta mudou. Atualize.")
                tone = b["tone"]
                options = [template(d, channel, tone, i) for i in range(3)]
                origin = "Modelo local"
                if b.get("ai") and not self.demo:
                    local = options
                    try:
                        require(not self.demo, "IA externa desativada na demonstração.")
                        r = (
                            self.c.execute(
                                select(integrations).where(
                                    integrations.c.id == "OpenAI"
                                )
                            )
                            .mappings()
                            .first()
                        )
                        require(
                            r and r["data"]["status"] == "Ativa",
                            "OpenAI inativa. Use o modelo local.",
                        )
                        deadline = time.monotonic() + 42 if serverless else None
                        options = [
                            openai(
                                cipher().decrypt(r["secret"].encode()).decode(),
                                r["data"]["model"],
                                json.dumps(
                                    [
                                        channel,
                                        tone,
                                        "Reescreva apenas a chamada inicial sem números, links, ofertas ou novas alegações. Retorne só uma linha.",
                                        options[i].splitlines()[0],
                                    ],
                                    ensure_ascii=False,
                                ),
                                deadline=deadline,
                            )
                            for i in range(3)
                        ]
                        require(
                            len(set(options)) == 3,
                            "A IA repetiu opções. Use os modelos locais.",
                        )
                        for text in options:
                            require(
                                isinstance(text, str)
                                and 2 <= len(text.strip()) <= 100
                                and not re.search(
                                    r"(?i)\d|[%$\n]|https?:|www\.|\.com|grátis|garantid|últim|estoque|desconto|cupom|frete|urgente",
                                    text,
                                )
                            )
                        options = [
                            head.strip() + "\n" + base.split("\n", 1)[1]
                            for head, base in zip(options, local)
                        ]
                        require(len(set(options)) == 3)
                        origin = "OpenAI"
                    except (ValueError, KeyError, TypeError):
                        options = local
                if b.get("withSource"):
                    d["gerado"] = now()
                    d["responsavel"] = self.user["id"]
                    self.change(p, d)
                    return dict(options=options, origin=origin)
                return options
            require(b.get("revision", rev) == rev, "Produto alterado. Recarregue.")
            if op == "asset":
                require(b["image"].startswith("data:image/"))
                d["arte"] = picture(b["image"], self.c)
                self.log("marketing_assets", dict(imagem=d["arte"], revision=rev), id)
                d.pop("pronto", None)
                d["marketing"] = "Pendente"
            elif op == "draft":
                text = b["text"].strip()
                require(
                    0 < len(text) <= 5000
                    and not re.search(
                        r"(?i)https?:|www\.|(?:\w+\.)+(?:com|br|to|net)\b", text
                    ),
                    "Informe texto sem links. O link correto será anexado automaticamente.",
                )
                d.update(
                    marketing="Pendente", statusAt=now(), responsavel=self.user["id"]
                )
                d.pop("desatualizado", None)
                d["rascunho"] = dict(
                    text=text,
                    channel=channel,
                    revision=rev,
                    origin=b.get("origin", "Manual"),
                    useArt=bool(b.get("useArt")),
                )
                d["versao"] = self.log("marketing_versions", d["rascunho"], id)
                d.pop("pronto", None)
            else:
                reason = validity(d, self.cfg["horas"])
                require(not reason, reason)
                draft = d.get("rascunho", {})
                require(draft.get("revision") == rev, "Salve um novo rascunho.")
                require(b.get("version") == d["versao"], "Versão alterada. Recarregue.")
                msg = message(draft["text"], d["afiliado"], self.demo)
                if op == "approve":
                    require(
                        money(d["preco"]) in draft["text"]
                        and (
                            not d.get("original")
                            or Decimal(d["original"]) <= Decimal(d["preco"])
                            or money(d["original"]) in draft["text"]
                        ),
                        "Confira os preços no texto e gere novamente.",
                    )
                    require(
                        self.demo or d.get("imagem"),
                        "Inclua a imagem do produto antes de aprovar.",
                    )
                    require(
                        d.get("marketing") != "Reprovado", "Reavalie a publicidade."
                    )
                    d["pronto"] = d["versao"]
                    d.update(
                        marketing="Aprovado",
                        statusAt=now(),
                        responsavel=self.user["id"],
                        mensagem=msg,
                    )
                    d["imagemAprovada"] = (
                        d.get("arte") if draft.get("useArt") else d.get("imagem")
                    )
                    require(self.demo or d["imagemAprovada"], "Imagem ausente.")
                    self.log(
                        "marketing_contents",
                        dict(
                            estado="Aprovado",
                            cienciaEstoque=d.get("cienciaEstoque"),
                            versao=d["versao"],
                            conteudo=msg,
                            imagem=d.get("imagemAprovada"),
                            canal=draft["channel"],
                            preco=d["preco"],
                            original=d.get("original"),
                            desconto=d["desconto"],
                        ),
                        id,
                    )
                else:
                    require(d.get("pronto") == d["versao"], "Revise o conteúdo.")
                    if not d.get("imagemAprovada") and d.get("imagem"):
                        d["imagemAprovada"] = d["imagem"]
                    require(
                        b.get("asset", d.get("arte")) == d.get("arte"),
                        "Arte alterada. Recarregue.",
                    )
                    require(
                        d.get("mensagem") == msg, "Revalide a publicidade anterior."
                    )
                    if op == "share":
                        require(not self.demo, "Compartilhamento externo bloqueado.")
                        return msg
                    campaign = b.get("campaign")
                    camp = next(
                        (
                            x["data"]["nome"]
                            for x in self.get("campaigns")
                            if x["id"] == campaign
                            and id in x["data"].get("produtos", [])
                        ),
                        None,
                    )
                    require(not campaign or camp, "Campanha inválida.")
                    self.log(
                        "publications",
                        dict(
                            nome=d["nome"],
                            marketplace=d["marketplace"],
                            categoria=d["categoria"],
                            canal=draft["channel"],
                            campanha=camp,
                            campanha_id=campaign,
                            conteudo=msg,
                            link=d["afiliado"],
                            link_id=d["link"],
                            imagem=d.get("imagemAprovada"),
                            versao=d["versao"],
                            status="Publicado",
                        ),
                        id,
                    )
        self.change(p, d)
