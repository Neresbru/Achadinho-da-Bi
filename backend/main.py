import collections
from .scheduler import lifespan, lock, task, tick
from .runtime import serverless, hosts
from fastapi import Body
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.dialects.postgresql import insert as pg_insert
from fastapi.responses import StreamingResponse
from fastapi.encoders import jsonable_encoder
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import IntegrityError
from pydantic import ValidationError
from .service import *

app = FastAPI(
    title="Achadinho da Bi", version="1.0", lifespan=None if serverless else lifespan
)

rates = collections.defaultdict(list)


@app.middleware("http")
async def security(request: Request, call_next):
    host = request.headers.get("host", "").lower()
    if host not in hosts():
        return Response(status_code=403)
    if engine is None and request.url.path != "/api/health":
        return JSONResponse({"detail": "Serviço sem configuração de produção."}, 503)
    if request.method == "POST":
        origin = "https://" + host if serverless else str(request.base_url).rstrip("/")
        if (
            request.headers.get("x-hub") != "1"
            or request.headers.get("origin", origin) != origin
        ):
            return Response(status_code=403)
        length = request.headers.get("content-length")
        if length is not None and (not length.isdigit() or int(length) > 8000000):
            return Response(status_code=413)
        login = request.url.path == "/api/login"
        key = (request.client.host if request.client else "unknown", login)
        if serverless:
            key = (
                request.headers.get("x-vercel-forwarded-for", key[0])
                .split(",")[0]
                .strip(),
                login,
            )
        if len(rates) > 10000:
            rates.clear()
        rates[key] = [x for x in rates[key] if now() - x < 60]
        if len(rates[key]) >= (10 if login else 300):
            return JSONResponse(
                {"detail": "Muitas solicitações. Aguarde um minuto."}, 429
            )
        rates[key].append(now())
    r = await call_next(request)
    r.headers.update(
        {
            "Cache-Control": "no-store",
            "Referrer-Policy": "no-referrer",
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
        }
    )
    if request.url.path not in ("/docs", "/redoc"):
        r.headers["Content-Security-Policy"] = (
            "default-src 'self'; connect-src 'self' https://*.susercontent.com https://*.shopeemobile.com; img-src 'self' data: blob: https:; style-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
        )
    return r


@app.exception_handler(ValidationError)
async def invalid(request, e):
    return JSONResponse({"detail": "Confira os campos, valores e limites."}, 422)


from fastapi.exceptions import RequestValidationError

app.add_exception_handler(RequestValidationError, invalid)


def current(c, r):
    token = digest(r.cookies.get("hub", ""))
    user = (
        c.execute(
            select(users.c.id, users.c.name, user_roles.c.role)
            .join(user_roles)
            .join(sessions, sessions.c.user == users.c.id)
            .where(
                users.c.active == 1, sessions.c.id == token, sessions.c.expires > now()
            )
        )
        .mappings()
        .first()
    )
    if not user:
        raise HTTPException(401, "Entre para continuar.")
    return dict(user)


def stream_bytes(content, media_type):
    return StreamingResponse(
        (content[i : i + 65536] for i in range(0, len(content), 65536)),
        media_type=media_type,
    )


@app.exception_handler(SQLAlchemyError)
async def unavailable(request, exc):
    return JSONResponse(
        {"detail": "Banco de dados indisponível ou não inicializado."}, 503
    )


@app.get("/api/health")
def health():
    try:
        if engine is None:
            raise RuntimeError()
        with engine.connect() as c:
            version = c.scalar(text("SELECT version_num FROM alembic_version"))
            if version != "003" or not c.scalar(
                select(settings.c.id).where(settings.c.id == "config")
            ):
                raise RuntimeError()
            c.execute(select(media_files.c.id).limit(1))
            c.execute(select(search_items.c.id).limit(1))
        return {"status": "ok", "database": "connected"}
    except Exception:
        return JSONResponse({"status": "unavailable", "database": "not_ready"}, 503)


@app.get("/api/cron", include_in_schema=False)
def cron(request: Request):
    secret = os.getenv("CRON_SECRET", "")
    if len(secret) < 32 or not secrets.compare_digest(
        request.headers.get("authorization", "").encode(), ("Bearer " + secret).encode()
    ):
        raise HTTPException(401, "Não autorizado.")
    with engine.begin() as c:
        from .discovery import cleanup

        cleanup(c)
        c.execute(delete(upload_parts).where(upload_parts.c.created < now() - 300))
    return {
        "executed": sum(
            tick(space, external=True) is not None for space in ("real", "demo")
        )
    }


@app.get("/media/{name}")
def media(name: str, request: Request):
    if not re.fullmatch("[a-f0-9]{32}.png", name):
        raise HTTPException(404)
    with engine.connect() as c:
        current(c, request)
        if serverless or engine.dialect.name == "postgresql":
            body = c.scalar(select(media_files.c.body).where(media_files.c.id == name))
            if body:
                return stream_bytes(body, "image/png")
    if serverless or not (root / name).is_file():
        raise HTTPException(404)
    return FileResponse(root / name)


def throttle_login(request):
    if not serverless:
        return
    addr = request.headers.get("x-vercel-forwarded-for") or (
        request.client.host if request.client else "unknown"
    )
    key = digest(addr.split(",")[0].strip() + ":" + str(now() // 60))
    with engine.begin() as c:
        c.execute(delete(login_limits).where(login_limits.c.expires < now()))
        stmt = pg_insert(login_limits).values(id=key, hits=1, expires=now() + 120)
        n = c.scalar(
            stmt.on_conflict_do_update(
                index_elements=[login_limits.c.id],
                set_={"hits": login_limits.c.hits + 1},
            ).returning(login_limits.c.hits)
        )
    if n > 10:
        raise HTTPException(429, "Aguarde um minuto para tentar novamente.")


@app.post("/api/login")
def login(b: dict, request: Request, response: Response):
    throttle_login(request)
    with engine.begin() as c:
        u = (
            c.execute(
                select(users).where(
                    users.c.name == str(b.get("name")).lower().strip(),
                    users.c.active == 1,
                )
            )
            .mappings()
            .first()
        )
        try:
            password.verify(u["hash"], b["password"])
        except Exception:
            raise HTTPException(401, "Usuário ou senha inválidos.")
        token = secrets.token_urlsafe(32)
        c.execute(
            delete(sessions).where(
                or_(
                    sessions.c.expires <= now(),
                    sessions.c.id == digest(request.cookies.get("hub", "")),
                )
            )
        )
        c.execute(
            insert(sessions).values(
                id=digest(token), user=u["id"], expires=now() + 43200
            )
        )
        c.execute(
            insert(records["audit_logs"]).values(
                space="real", actor=u["id"], data={"ação": "Entrada"}
            )
        )
        response.set_cookie(
            "hub",
            token,
            httponly=True,
            samesite="strict",
            secure=serverless or request.url.scheme == "https",
            max_age=43200,
        )
        return True


from typing import Literal
from fastapi import Query


@app.get("/api/task")
def task_status(request: Request, space: Literal["real", "demo"] = "real"):
    with engine.connect() as c:
        current(c, request)
        return task(c, space)


@app.get("/api/products")
def list_products(
    request: Request,
    space: Literal["real", "demo"] = "real",
    offset: int = Query(0, ge=0),
    limit: int = Query(30, ge=1, le=100),
    q: str = Query("", max_length=200),
):
    """Catálogo paginado do ambiente selecionado."""
    with engine.connect() as c:
        current(c, request)
        query = select(products).where(
            products.c.space == space,
            products.c.name.contains(norm(q), autoescape=True),
        )
        result = c.execute(
            query.order_by(products.c.created.desc(), products.c.id)
            .offset(offset)
            .limit(limit)
        ).mappings()
        return [dict(r) for r in result]


@app.get("/api/products/{product_id}")
def product_details(
    product_id: str, request: Request, space: Literal["real", "demo"] = "real"
):
    with engine.connect() as c:
        current(c, request)
        item = (
            c.execute(
                select(products).where(
                    products.c.space == space, products.c.id == product_id
                )
            )
            .mappings()
            .first()
        )
        if not item:
            raise HTTPException(404, "Produto não encontrado.")
        return dict(item)


@app.post("/api/products", status_code=201)
def create_product(
    product: Product,
    request: Request,
    response: Response,
    space: Literal["real", "demo"] = "real",
):
    return api(
        "save",
        {"data": product.model_dump(mode="json"), "space": space},
        request,
        response,
    )


@app.post("/api/parts/{op}", include_in_schema=False)
def large_request(
    op: str,
    request: Request,
    response: Response,
    chunk: bytes = Body(media_type="application/octet-stream"),
):
    """Reassemble at most two authenticated pieces, never a client-supplied file path."""
    if (
        op not in {"save", "manual", "asset", "csv", "report"}
        or not 0 < len(chunk) <= 4000000
    ):
        raise HTTPException(413)
    token = request.headers.get("x-hub-part")
    with lock, engine.begin() as c:
        user = current(c, request)
        owner = upload_parts.c.owner == user["id"]
        c.execute(delete(upload_parts).where(upload_parts.c.created < now() - 300))
        if not token:
            c.execute(delete(upload_parts).where(owner))
            key = uid()
            c.execute(insert(upload_parts).values(id=key, owner=user["id"], body=chunk))
            return {"part": key}
        start = c.scalar(
            delete(upload_parts)
            .where(owner, upload_parts.c.id == token)
            .returning(upload_parts.c.body)
        )
        if not start:
            raise HTTPException(409, "Envio expirado. Tente novamente.")
    try:
        payload = json.loads(start + chunk)
        if not isinstance(payload, dict):
            raise ValueError()
    except (ValueError, UnicodeError):
        raise HTTPException(422, "Envio inválido.")
    return api(op, payload, request, response)


@app.post(
    "/api/{op}",
    description="Envie o cabeçalho X-Hub com valor 1 e o cookie de sessão. Consulte o README para as operações.",
)
def api(op: str, b: dict, request: Request, response: Response):
    try:
        with lock, engine.begin() as c:
            user = current(c, request)
            if op == "logout":
                c.execute(
                    delete(sessions).where(
                        sessions.c.id == digest(request.cookies.get("hub", ""))
                    )
                )
                response.delete_cookie("hub")
                return
            space = b.get("space", "real")
            require(space in ("demo", "real"))
            if serverless and op not in ("state", "generate", "lookup"):
                c.execute(text("SELECT pg_advisory_xact_lock(72359001)"))
            result = Hub(c, user, space).run(op, b)
            if serverless and op == "state":
                return stream_bytes(
                    json.dumps(
                        jsonable_encoder(result),
                        ensure_ascii=False,
                        separators=(",", ":"),
                    ).encode(),
                    "application/json",
                )
            return result
    except ValidationError:
        raise HTTPException(422, "Confira os dados do formulário.")
    except ValueError as e:
        raise HTTPException(
            400, str(e)[:160] if type(e) == ValueError else "Dados inválidos."
        )
    except IntegrityError:
        raise HTTPException(409, "Registro duplicado ou inválido.")
    except (
        KeyError,
        TypeError,
        IndexError,
        AttributeError,
        ArithmeticError,
        OverflowError,
        csv.Error,
    ):
        raise HTTPException(422, "Confira os dados enviados.")


if not serverless:
    app.mount("/", StaticFiles(directory="frontend/dist", html=True, check_dir=False))
