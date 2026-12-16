"""Carga opcional para uma demonstração vazia. Execute com python -m backend.presentation."""

from .db import engine, users, select, products, records, update, now, user_roles
from .service import Hub
from .domain import connectors, template

names = [
    "Fone Bluetooth Aura",
    "Cafeteira compacta 600 ml",
    "Batom cremoso Rosé",
    "Bolsa transversal Luna",
    "Ursinho de pelúcia",
    "Kit de ferramentas 32 peças",
    "Tênis de corrida Flow",
    "Mouse sem fio Slim",
    "Relógio inteligente Pulse",
    "Frigideira antiaderente 24 cm",
    "Hidratante corporal 400 ml",
    "Tênis casual branco",
    "Maleta de pintura infantil",
    "Chave ajustável 10 polegadas",
    "Kit de halteres 2 kg",
    "Teclado compacto sem fio",
    "Caixa de som portátil",
    "Panela de pressão 4,5 L",
    "Espelho de maquiagem com LED",
    "Mochila urbana 18 L",
    "Quebra-cabeça 100 peças",
    "Kit de chaves de precisão",
    "Bola de futebol campo",
    "Suporte para notebook",
    "Câmera instantânea Mini",
    "Chaleira elétrica inox",
    "Kit de esmaltes 6 cores",
    "Óculos de sol Riviera",
    "Trenzinho de madeira",
    "Maleta organizadora",
    "Capacete de ciclismo",
    "Monitor Full HD 24 polegadas",
]
prices = [
    69,
    89,
    19,
    49,
    39,
    109,
    139,
    29,
    159,
    65,
    29,
    109,
    49,
    34,
    79,
    119,
    85,
    135,
    59,
    89,
    35,
    42,
    69,
    49,
    349,
    79,
    24,
    55,
    65,
    49,
    119,
    599,
]


def load():
    with engine.begin() as c:
        admin = (
            c.execute(
                select(users.c.id, user_roles.c.role)
                .join(user_roles)
                .where(users.c.name == "admin", user_roles.c.role == "Administrador")
            )
            .mappings()
            .one()
        )
        hub = Hub(c, admin, "demo")
        if hub.catalog():
            raise SystemExit("Demonstração já preenchida. Nenhum registro alterado.")
        campaigns = []
        for j, (title, channel) in enumerate(
            [
                ("Achadinhos da semana", "WhatsApp"),
                ("Casa em oferta", "Telegram"),
                ("Favoritos da Bi", "Instagram Feed"),
            ]
        ):
            campaigns.append((title, channel, []))
        approved = {}
        for i, d in enumerate(connectors["Demo"].search_products(limit=32)):
            d.update(
                nome=names[i],
                preco=f"{prices[i]}.90",
                original=f"{prices[i] * (120 + 10 * (i % 7)) // 100}.90",
                cupom="BI10" if i % 4 == 0 else "",
                descricao="Produto fictício para apresentação do Achadinho da Bi.",
                disponibilidade="Indisponível" if i in (12, 21, 30) else "Disponível",
            )
            pid = hub.save(d, source="Demonstração")
            stamp = now() - (i % 7) * 86400 - i * 60
            c.execute(
                update(products).where(products.c.id == pid).values(created=stamp)
            )
            c.execute(
                update(records["product_prices"])
                .where(records["product_prices"].c.product == pid)
                .values(created=stamp)
            )
            if i in (0, 1, 3, 6, 8, 10, 16, 23):
                hub.marketing("favorite", dict(id=pid))
            if i in (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 14):
                hub.decide(pid, "Aprovado", "Seleção da Bi • demonstração")
                c.execute(
                    update(records["product_approvals"])
                    .where(records["product_approvals"].c.product == pid)
                    .values(created=stamp + min(i * 60, 120))
                )
                group = i % 3
                campaigns[group][2].append(pid)
                if i >= 11:
                    continue
                ch = campaigns[group][1]
                for op in ("confirm", "verify"):
                    hub.marketing(op, dict(id=pid))
                hub.marketing(
                    "draft",
                    dict(
                        id=pid,
                        channel=ch,
                        text=template(
                            hub.product(pid)["data"], ch, "Achadinhos", i % 3
                        ),
                        origin="Modelo local",
                    ),
                )
                if i < 8:
                    args = dict(id=pid, version=hub.product(pid)["data"]["versao"])
                    hub.marketing("approve", args)
                    approved[i] = args
            elif i in (12, 21, 30, 28):
                hub.decide(pid, "Rejeitado", "Fora da seleção desta semana")
        for j, (title, ch, ids) in enumerate(campaigns):
            cid = hub.run(
                "campaign",
                dict(data=dict(nome=title, channel=ch, produtos=ids, status="Ativa")),
            )
            for i in range(j, 6, 3):
                hub.marketing("publish", dict(**approved[i], campaign=cid))
                t = records["publications"]
                c.execute(
                    update(t)
                    .where(t.c.product == approved[i]["id"])
                    .values(created=now() - i * 86400)
                )
            hub.run(
                "finance",
                dict(
                    data=dict(
                        referencia=title,
                        marketplace=["Shopee", "Amazon", "Magalu"][j],
                        cliques=str([428, 235, 169][j]),
                        vendas=str([23, 12, 9][j]),
                        valor=["128.40", "76.50", "54.90"][j],
                        estado="Pendente" if j == 2 else "Confirmada",
                    )
                ),
            )
        for title, criteria in [
            ("Até R$ 50", {"max": "50"}),
            ("Casa e cozinha", {"categoria": "Casa e cozinha"}),
            ("Com cupom", {"cupom": True}),
        ]:
            hub.run("profile", dict(data=dict(nome=title, ativo=True, **criteria)))
        print("Demonstração carregada.")


if __name__ == "__main__":
    load()
