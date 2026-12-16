"""Single ASGI function. Vercel serves frontend/dist independently."""

import os
from urllib.parse import parse_qsl, urlencode

os.environ["HUB_SERVERLESS"] = "1"
from backend.main import app


@app.middleware("http")
async def restore_route(request, call_next):
    # Preserve the original path when supplied by the runtime. Some proxies
    # forward the destination path instead, with the matched path in the query.
    scope = request.scope
    if scope["path"] in ("/api/handler", "/api/handler.py"):
        pairs = parse_qsl(
            scope["query_string"].decode("latin1"), keep_blank_values=True
        )
        paths = [v for k, v in pairs if k == "__hub_path"]
        if len(paths) == 1 and (
            paths[0].startswith(("/api/", "/media/"))
            or paths[0] in ("/docs", "/redoc", "/openapi.json")
        ):
            scope["path"] = paths[0]
            scope["raw_path"] = paths[0].encode()
            scope["query_string"] = urlencode(
                [(k, v) for k, v in pairs if k != "__hub_path"]
            ).encode()
    return await call_next(request)
