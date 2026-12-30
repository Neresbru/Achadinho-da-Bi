import base64, io, re, unicodedata, warnings
from urllib.parse import urlsplit
from PIL import Image, ImageOps
from pydantic import BaseModel, Field, ConfigDict
from .connectors import *
from .db import now, uid, root, media_files, serverless


def require(ok, msg="Dados inválidos."):
    if not ok:
        raise ValueError(msg)


def norm(s):
    return " ".join(
        unicodedata.normalize("NFKD", s.lower())
        .encode("ascii", "ignore")
        .decode()
        .split()
    )


def url(s, market=None, demo=False):
    if not s:
        return None
    u = urlsplit(s)
    require(
        u.scheme == "https"
        and u.hostname
        and u.username is None
        and u.netloc.lower() == u.hostname
        and not re.search(r"[\s\\\x00-\x1f]", s),
        "Use uma URL HTTPS válida.",
    )
    if market:
        require(
            any(
                u.hostname == h or u.hostname.endswith("." + h)
                for h in (["demo.invalid"] if demo else domains[market])
            ),
            "Domínio não autorizado para este marketplace.",
        )
    normalized = u.hostname + u.path.rstrip("/")
    # Links encurtados e páginas de produto podem depender da consulta.
    if u.query:
        from urllib.parse import parse_qsl, urlencode

        params = sorted(
            (k, v)
            for k, v in parse_qsl(u.query, keep_blank_values=True)
            if not k.lower().startswith("utm_")
        )
        if params:
            normalized += "?" + urlencode(params)
    return normalized


def picture(s, connection=None):
    if not s:
        return ""
    if s.startswith("/media/") and re.fullmatch("/media/[a-f0-9]{32}.png", s):
        return s
    if not s.startswith("data:"):
        url(s)
        return s
    try:
        raw = base64.b64decode(s.split(",", 1)[1], validate=True)
        require(len(raw) <= 5000000)
        with Image.open(io.BytesIO(raw), formats=["PNG", "JPEG", "WEBP"]) as im:
            require(im.width * im.height <= 16000000)
            im = ImageOps.exif_transpose(im).convert("RGBA")
            im.thumbnail((2000, 2000))
            name = uid() + ".png"
            if serverless or (
                connection is not None and connection.dialect.name == "postgresql"
            ):
                buf = io.BytesIO()
                im.save(buf, format="PNG")
                connection.execute(
                    media_files.insert().values(id=name, body=buf.getvalue())
                )
            else:
                im.save(root / name)
            return "/media/" + name
    except Exception:
        raise ValueError(
            "Imagem inválida. Use PNG, JPEG ou WebP de até 5 MB e 16 MP."
        ) from None


class Product(BaseModel):
    model_config = ConfigDict(extra="forbid", str_max_length=3000)
    marketplace: str
    nome: str = Field(min_length=2, max_length=200)
    preco: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    original: Decimal | None = Field(None, gt=0, max_digits=14, decimal_places=2)
    desconto_informado: int | None = Field(None, ge=0, le=100)
    nota: Decimal | None = Field(None, ge=0, le=5)
    acumuladas: int | None = Field(None, ge=0)
    vendas_publicas: str = Field("", max_length=60)
    vendas: int | None = Field(None, ge=0)
    avaliacoes: int | None = Field(None, ge=0)
    categoria: str = ""
    subcategoria: str = ""
    marca: str = ""
    descricao: str = ""
    imagem: str = ""
    adicionais: str = ""
    url: str = ""
    externo: str = ""
    afiliado: str = ""
    conta: str = ""
    disponibilidade: str = "Não informada"
    cupom: str = ""
    frete: str = ""
    observacoes: str = ""
    validade: str = ""
    verificacao: str = ""


def parse(raw, demo=False, preview=False, connection=None):
    raw = {k: v for k, v in raw.items() if v not in ("", None)}
    for k in ["preco", "original", "nota"]:
        if k in raw:
            raw[k] = str(raw[k]).replace(",", ".")
    if raw.get("imagem", "").startswith("data:"):
        require(not preview, "Use URL de imagem no CSV.")
        raw["imagem"] = picture(raw["imagem"], connection)
    p = Product(**raw)
    require(p.marketplace in domains and len(norm(p.nome)) >= 2)
    require(p.disponibilidade in ("Disponível", "Indisponível", "Não informada"))
    for k in (p.validade, p.verificacao):
        if k:
            datetime.fromisoformat(k)
    if p.verificacao:
        require(timestamp(p.verificacao) <= now(), "Verificação futura.")
    if p.imagem:
        picture(p.imagem)
    for x in p.adicionais.splitlines():
        url(x)
    url(p.afiliado, p.marketplace, demo)
    require(
        not p.afiliado or p.afiliado != p.url, "Informe um link de afiliado distinto."
    )
    require(
        not p.original or p.original >= p.preco,
        "O preço original precisa ser igual ou superior ao atual.",
    )
    d = p.model_dump(mode="json")
    d["desconto"] = (
        max(0, round(100 * (1 - p.preco / p.original)))
        if p.original
        else p.desconto_informado
    )
    return d, dict(
        market=p.marketplace,
        name=norm(p.nome),
        external=p.externo.strip() or None,
        url=url(p.url, p.marketplace, False),
        price=p.preco,
    )


def timestamp(s):
    return datetime.fromisoformat(s).replace(tzinfo=zone).timestamp()


def validity(d, hours):
    if d["validade"] and timestamp(d["validade"]) <= now():
        return "Oferta expirada"
    if not d.get("confirmado"):
        return "Confirme o link de afiliado"
    if d["disponibilidade"] == "Indisponível":
        return "Produto indisponível"
    if d["disponibilidade"] == "Não informada" and not d.get("cienciaEstoque"):
        return "Estoque não informado. Confirme que está ciente."
    if (
        not d["verificacao"]
        or not 0 <= now() - timestamp(d["verificacao"]) < hours * 3600
    ):
        return "Verifique o preço novamente"
    return ""


def score(d, prices, weights):
    price = Decimal(d["preco"])
    factors = [
        d["desconto"] / 60 if d["desconto"] != None else None,
        float(d["nota"]) / 5 if d["nota"] != None else None,
        d["avaliacoes"] / 1000 if d["avaliacoes"] != None else None,
        50 / float(price),
        int(d["disponibilidade"] == "Disponível")
        if d["disponibilidade"] != "Não informada"
        else None,
        int(price <= min(Decimal(p["preco"]) for p in prices))
        if len(prices) > 1
        else None,
    ]
    return [
        None if f == None else round(w * min(f, 1), 1) for f, w in zip(factors, weights)
    ]


def money(v):
    return "R$ " + format(Decimal(v), ".2f").replace(".", ",")


def template(d, channel, tone, i):
    head = {
        "Comercial": "Oferta em destaque",
        "Descontraído": "Olha o que encontrei!",
        "Objetivo": "Oferta",
        "Persuasivo": "Vale conferir",
        "Elegante": "Seleção especial",
        "Urgente": "Confira antes do fim da oferta",
        "Achadinhos": "✨ Achadinho do dia",
    }[tone]
    if tone == "Urgente":
        require(
            d["validade"] and 0 < timestamp(d["validade"]) - now() <= 86400,
            "Urgência exige vencimento nas próximas 24 horas.",
        )
    price = money(d["preco"])
    original = Decimal(d["original"]) if d.get("original") else None
    was = "De " + money(original) if original and original > Decimal(d["preco"]) else ""
    if channel == "WhatsApp":
        was = "~" + was + "~" if was else ""
        price = "*Por " + price + "*"
    else:
        price = "💰 Por " + price
    lines = [
        [head, "✨ Olha este achadinho", "🔎 Vale conferir"][i],
        d["nome"],
        str(d["desconto"]) + "% OFF" if d.get("desconto") else "",
        was,
        price,
        "⭐ " + str(d["nota"]) + " de 5" if d.get("nota") else "",
        "🎟 Cupom " + d["cupom"] if d.get("cupom") else "",
        ["Veja a oferta 👇", "Confira na loja 👇", "Veja os detalhes 👇"][i],
    ]
    if channel.startswith("Instagram"):
        lines[-1] += " #achadinhos"
    return "\n".join(filter(None, lines))


def message(text, link, demo=False):
    return (
        ("DEMONSTRAÇÃO\n" if demo else "")
        + text.strip()
        + "\n"
        + link
        + "\n\nPreço e disponibilidade sujeitos a alteração.\nPublicidade • Posso receber comissão pelo link de afiliado."
    )
