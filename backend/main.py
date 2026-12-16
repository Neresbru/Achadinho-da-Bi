import collections
from .scheduler import lifespan, lock, task
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import IntegrityError
from pydantic import ValidationError
from .service import *

app = FastAPI(title="Achadinho da Bi", version="1.0", lifespan=lifespan)

rates = collections.defaultdict(list)


@app.middleware("http")
async def security(request: Request, call_next):
    host = request.headers.get("host")
    if host not in os.getenv("HUB_HOSTS", "localhost:8080,127.0.0.1:8080").split(","):
        return Response(status_code=403)
    if request.method == "POST":
        if request.headers.get("x-hub") != "1" or request.headers.get(
            "origin", str(request.base_url).rstrip("/")
        ) != str(request.base_url).rstrip("/"):
            return Response(status_code=403)
        if (
            not request.headers.get("content-length", "").isdigit()
            or int(request.headers["content-length"]) > 8000000
        ):
            return Response(status_code=413)
        login = request.url.path == "/api/login"
        key = (request.client.host, login)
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
            "default-src 'self'; img-src 'self' data: blob: https:; style-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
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


@app.get("/media/{name}")
def media(name: str, request: Request):
    with engine.connect() as c:
        current(c, request)
    if not re.fullmatch("[a-f0-9]{32}.png", name) or not (root / name).is_file():
        raise HTTPException(404)
    return FileResponse(root / name)


@app.post("/api/login")
def login(b: dict, request: Request, response: Response):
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
            secure=request.url.scheme == "https",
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
            return Hub(c, user, space).run(op, b)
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


app.mount("/", StaticFiles(directory="frontend/dist", html=True, check_dir=False))
