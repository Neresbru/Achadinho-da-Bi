"""Affiliate requests use fixed API endpoints. Short links receive no credentials."""

import hashlib, ipaddress, json, re, socket, time
from urllib.parse import urljoin, urlsplit, parse_qs
import httpx
from contextvars import ContextVar

trace = ContextVar("shopee_attempt", default=None)


OFFLINE = "Serviço indisponível"

INVALID = "Credenciais inválidas"
PENDING = "Aguardando autorização"
UNSUPPORTED = "Operação não suportada"
MISSING = "Não configurada"
CONNECTED = "Conectada"
OFFER_FIELDS = "shopId itemId productName imageUrl priceMin priceDiscountRate productCatIds ratingStar sales offerLink"
SHORT = {"s.shopee.com.br", "shope.ee"}
FULL = {"shopee.com.br", "www.shopee.com.br", "m.shopee.com.br"}


class AffiliateError(ValueError):
    """Only safe, local messages may reach logs or the browser."""


class TemporaryFailure(AffiliateError):
    """A read-only page request may be retried within the same budget."""


class RateLimit(AffiliateError):
    """Stop this batch when the provider requests backoff."""


def shopee_url(raw):
    if (
        not isinstance(raw, str)
        or len(raw) > 3000
        or re.search(r"[\s\\\x00-\x1f\x7f]", raw)
    ):
        raise AffiliateError("Link inválido.")
    try:
        u = urlsplit(raw)
    except ValueError:
        raise AffiliateError("Link inválido.") from None
    if u.scheme != "https" or u.netloc.lower() not in FULL | SHORT:
        raise AffiliateError("Destino não autorizado.")
    return u


def ids(raw):
    u = shopee_url(raw)
    if u.hostname in FULL:
        m = re.fullmatch(
            r"/(?:(?:product|opaanlp)/([1-9][0-9]{0,18})/([1-9][0-9]{0,18})|[^/]*-i\.([1-9][0-9]{0,18})\.([1-9][0-9]{0,18}))/?",
            u.path,
        )
        if m:
            return tuple(x for x in m.groups() if x)
        params = parse_qs(u.query)
        values = [params.get(key, []) for key in ("shopid", "itemid")]
        if all(len(v) == 1 and re.fullmatch(r"[1-9][0-9]{0,18}", v[0]) for v in values):
            return tuple(v[0] for v in values)


def location(u):
    # Pin the validated IP while retaining the original TLS identity and Host.
    addresses = [
        ipaddress.ip_address(x[4][0])
        for x in socket.getaddrinfo(u.hostname, 443, type=socket.SOCK_STREAM)
    ]
    if not addresses or any(
        not a.is_global
        or a.is_multicast
        or a.is_reserved
        or getattr(a, "ipv4_mapped", None)
        for a in addresses
    ):
        raise AffiliateError("Endereço não autorizado.")
    ip = min(addresses, key=lambda a: a.version)
    target = httpx.URL(u.geturl()).copy_with(host=str(ip))
    with (
        httpx.Client(trust_env=False) as client,
        client.stream(
            "GET",
            target,
            headers={"Host": u.hostname},
            extensions={"sni_hostname": u.hostname},
            timeout=3,
            follow_redirects=False,
        ) as response,
    ):
        if response.status_code in (301, 302, 303, 307, 308):
            return response.headers.get("location")


def resolve(raw):
    seen = set()
    for _ in range(4):
        u = shopee_url(raw)
        if u.hostname in FULL:
            if re.search(
                r"/(?:verify|captcha|traffic|buyer/login)(?:/|$)", u.path, re.I
            ):
                raise AffiliateError(
                    "Verificação de tráfego. Abra o anúncio no aplicativo e use Compartilhar para copiar o link."
                )
            if u.path == "/an_redir":
                origins = parse_qs(u.query).get("origin_link", [])
                if len(origins) == 1:
                    raw = origins[0]
                    continue
            return ids(raw)
        if raw in seen or not re.fullmatch(r"/[a-zA-Z0-9_-]{1,128}/?", u.path):
            break
        seen.add(raw)
        try:
            dest = location(u)
        except (httpx.HTTPError, httpx.InvalidURL, OSError, ValueError):
            break
        if not dest or re.search(r"[\s\\\x00-\x1f]", dest):
            break
        raw = urljoin(raw, dest)
    raise AffiliateError(
        "Não foi possível resolver o link curto. Cole o link completo."
    )


def graphql(credentials, query):
    app, secret = credentials
    ts = str(int(time.time()))
    body = json.dumps({"query": query}, separators=(",", ":")).encode()
    signature = hashlib.sha256((app + ts).encode() + body + secret.encode()).hexdigest()
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"SHA256 Credential={app}, Timestamp={ts}, Signature={signature}",
    }
    current = trace.get()
    try:
        response = httpx.post(
            "https://open-api.affiliate.shopee.com.br/graphql",
            content=body,
            headers=headers,
            timeout=7 if current is None else 4,
            trust_env=False,
            follow_redirects=False,
        )
        status = response.status_code
        if current is not None:
            current["http"] = status
        if status in (408, 500, 502, 503, 504):
            if response.headers.get("retry-after"):
                raise RateLimit("Aguarde o prazo solicitado pelo provedor.")
            raise TemporaryFailure("Erro temporário HTTP " + str(status))
        if response.status_code == 429:
            raise RateLimit(OFFLINE)
        if response.status_code == 401:
            raise AffiliateError(INVALID)
        if response.status_code == 403:
            raise AffiliateError(PENDING)
        if not response.is_success and status != 400:
            raise AffiliateError("Falha HTTP " + str(status))
        result = response.json()
        if result.get("errors"):
            err = result["errors"][0]
            msg = str(err).lower()
            code = str((err.get("extensions") or {}).get("code", err.get("code", "")))
            if current is not None and re.fullmatch(
                r"-?\d{1,10}|BAD_USER_INPUT|GRAPHQL_VALIDATION_FAILED|INTERNAL_SERVER_ERROR|UNAUTHENTICATED|FORBIDDEN",
                code,
            ):
                current["provider"] = code
            if "rate limit" in msg or "too many requests" in msg:
                raise RateLimit(OFFLINE)
            if any(
                s in msg
                for s in (
                    "permission",
                    "not approved",
                    "not authorized",
                    "access denied",
                    "pending",
                )
            ):
                raise AffiliateError(PENDING)
            if str((err.get("extensions") or {}).get("code")) == "10020" or any(
                s in msg
                for s in (
                    "signature",
                    "invalid credential",
                    "invalid app",
                    "invalid authorization",
                )
            ):
                raise AffiliateError(INVALID)
            if any(
                s in msg
                for s in (
                    "unknown argument",
                    "cannot query field",
                    "unknown field",
                    "not supported",
                )
            ):
                raise AffiliateError(UNSUPPORTED)
            if code == "INTERNAL_SERVER_ERROR":
                raise TemporaryFailure("Erro interno da API GraphQL.")
            raise AffiliateError("Consulta rejeitada pela API GraphQL.")
        if response.is_success and isinstance(result.get("data"), dict):
            return result["data"]
    except AffiliateError:
        raise
    except httpx.TimeoutException:
        raise TemporaryFailure("Tempo de resposta excedido.") from None
    except (httpx.NetworkError, httpx.RemoteProtocolError):
        raise TemporaryFailure("Conexão interrompida.") from None
    except httpx.HTTPError:
        raise AffiliateError("Falha no transporte HTTP.") from None
    except (ValueError, TypeError, AttributeError, IndexError, KeyError):
        raise AffiliateError("Resposta inválida da API.") from None
    raise AffiliateError(
        "Resposta sem dados GraphQL." if current is not None else OFFLINE
    )


def offers(credentials, args, fields):
    data = graphql(
        credentials,
        "query { productOfferV2(" + args + ") { nodes { " + fields + " } } }",
    )
    nodes = data.get("productOfferV2") or {}
    nodes = nodes.get("nodes") if isinstance(nodes, dict) else None
    if not isinstance(nodes, list):
        raise AffiliateError("Resposta sem lista de ofertas.")
    return nodes


def details(credentials, pair):
    shop, item = pair
    if not all(re.fullmatch("[1-9][0-9]{0,18}", v) for v in pair):
        raise AffiliateError(UNSUPPORTED)
    nodes = offers(
        credentials,
        f"itemId: {item}, limit: 1",
        OFFER_FIELDS,
    )
    for n in nodes:
        if (
            not isinstance(n, dict)
            or (str(n.get("shopId")), str(n.get("itemId"))) != pair
        ):
            continue
        product = normalize(n)
        if not product.get("afiliado") or product["afiliado"] == product["url"]:
            product.pop("afiliado", None)
            try:
                link = short_link(credentials, product["url"])
                if link != product["url"]:
                    product["afiliado"] = link
            except AffiliateError:
                product["notice"] = (
                    "Link oficial indisponível. Confira a integração ou informe seu link."
                )
        return product
    raise AffiliateError(
        "Nenhuma oferta elegível para este produto. Confira o link ou preencha manualmente."
    )


def short_link(credentials, raw):
    pair = ids(raw)
    if not pair:
        raise AffiliateError("Use uma página de produto da Shopee.")
    origin = "https://shopee.com.br/product/" + "/".join(pair)
    data = graphql(
        credentials,
        'mutation { generateShortLink(input: {originUrl: "'
        + origin
        + '"}) { shortLink } }',
    )
    node = data.get("generateShortLink")
    value = node.get("shortLink") if isinstance(node, dict) else None
    shopee_url(value)
    return value


def normalize(n):
    shop, item = str(n.get("shopId")), str(n.get("itemId"))
    if not all(re.fullmatch("[1-9][0-9]{0,18}", v) for v in (shop, item)):
        raise AffiliateError("Identificador inválido")
    product = {
        "externo": shop + ":" + item,
        "nome": n.get("productName") or "",
        "notice": "Oferta Shopee. Confirme a variante, o preço e o estoque antes de divulgar.",
    }
    for field, key in [
        ("priceMin", "preco"),
        ("priceDiscountRate", "desconto_informado"),
        ("ratingStar", "nota"),
        ("sales", "vendas_api"),
    ]:
        value = str(n.get(field))
        if re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", value):
            if key in ("vendas_api", "desconto_informado") and not value.isdigit():
                continue
            if key == "nota" and not 0 < float(value) <= 5:
                continue
            if key == "desconto_informado" and int(value) > 100:
                continue
            if key == "preco" and float(value) <= 0:
                continue
            product[key] = value
    if isinstance(n.get("productCatIds"), list) and n["productCatIds"]:
        product["categoria"] = "Shopee ID " + " / ".join(map(str, n["productCatIds"]))
    if isinstance(n.get("imageUrl"), str) and re.fullmatch(
        r"https://[a-zA-Z0-9.-]+/[^\s\\]{1,2850}", n["imageUrl"]
    ):
        product["imagem"] = n["imageUrl"]
    if n.get("offerLink"):
        try:
            shopee_url(n["offerLink"])
        except AffiliateError:
            pass
        else:
            product["afiliado"] = n["offerLink"]
    product["url"] = "https://shopee.com.br/product/" + shop + "/" + item
    if product.get("afiliado") == product["url"]:
        product.pop("afiliado", None)
    return product


def search(credentials, *, keyword="", category="", page=1, limit=10):
    if not (1 <= page <= 10 and 1 <= limit <= 30):
        raise AffiliateError(UNSUPPORTED)
    args = [f"page: {page}", f"limit: {limit}"]
    if keyword:
        args.append("keyword: " + json.dumps(keyword, ensure_ascii=False))
    if category:
        if not re.fullmatch("[1-9][0-9]{0,8}", str(category)):
            raise AffiliateError("ID de categoria inválido")
        args.append("productCatId: " + str(category))
    return offers(credentials, ", ".join(args), OFFER_FIELDS)
