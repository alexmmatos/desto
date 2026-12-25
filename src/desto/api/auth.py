"""Password protection for the FastAPI app: same DESTO_PASSWORD contract as the NiceGUI dashboard.

A signed, timestamped cookie (itsdangerous, already a dependency via starlette) replaces NiceGUI's
server-side session storage. The middleware is plain ASGI (not Starlette's BaseHTTPMiddleware) so it
can also gate websocket connections, not just HTTP requests.
"""

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from starlette.requests import HTTPConnection
from starlette.responses import JSONResponse, RedirectResponse, Response
from starlette.types import ASGIApp, Receive, Scope, Send

from desto.core.auth import check_password

COOKIE_NAME = "desto_session"
SESSION_MAX_AGE = 30 * 24 * 60 * 60  # 30 days
PUBLIC_PATHS = ("/login",)


def _serializer(secret: str) -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(secret, salt="desto-session")


class PasswordAuthMiddleware:
    """Gates every HTTP and websocket request behind DESTO_PASSWORD. A no-op when it is empty."""

    def __init__(self, app: ASGIApp, password: str, storage_secret: str) -> None:
        self.app = app
        self.password = password
        self.serializer = _serializer(storage_secret)

    def _is_authenticated(self, scope: Scope) -> bool:
        cookies = HTTPConnection(scope).cookies
        token = cookies.get(COOKIE_NAME)
        if not token:
            return False
        try:
            data = self.serializer.loads(token, max_age=SESSION_MAX_AGE)
        except (BadSignature, SignatureExpired):
            return False
        return bool(data.get("authenticated"))

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if not self.password or scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return

        if scope["path"] in PUBLIC_PATHS or self._is_authenticated(scope):
            await self.app(scope, receive, send)
            return

        if scope["type"] == "websocket":
            await receive()  # the "websocket.connect" handshake event
            await send({"type": "websocket.close", "code": 4401})
            return

        if scope["path"].startswith("/api"):
            response = JSONResponse({"detail": "Not authenticated"}, status_code=401)
        else:
            response = RedirectResponse(f"/login?redirect_to={scope['path']}")
        await response(scope, receive, send)


def make_session_cookie(secret: str) -> str:
    return _serializer(secret).dumps({"authenticated": True})


def set_session_cookie(response: Response, secret: str) -> None:
    response.set_cookie(
        COOKIE_NAME,
        make_session_cookie(secret),
        max_age=SESSION_MAX_AGE,
        httponly=True,
        samesite="lax",
    )


def login_page_html(error: bool = False) -> str:
    error_html = '<p class="error">Senha incorreta.</p>' if error else ""
    return f"""<!DOCTYPE html>
<html lang="pt-br">
<head>
<meta charset="utf-8" />
<title>desto login</title>
<style>
  body {{ display: flex; align-items: center; justify-content: center; height: 100vh; margin: 0;
         font-family: Roboto, sans-serif; background: #0f1115; }}
  form {{ background: #1a1d24; padding: 2rem; border-radius: 8px; width: 280px; box-shadow: 0 2px 14px rgba(0,0,0,.4); }}
  h1 {{ color: #fff; font-size: 1.5rem; margin: 0 0 1rem; }}
  input {{ width: 100%; box-sizing: border-box; padding: .6rem; margin-bottom: 1rem; border-radius: 4px;
          border: 1px solid #333; background: #0f1115; color: #fff; }}
  button {{ width: 100%; padding: .6rem; border: none; border-radius: 4px; background: #2196f3; color: #fff;
           cursor: pointer; font-size: 1rem; }}
  .error {{ color: #f44336; font-size: .9rem; }}
</style>
</head>
<body>
  <form method="post" action="/login">
    <h1>desto</h1>
    {error_html}
    <input type="password" name="password" placeholder="Password" autofocus />
    <button type="submit">Log in</button>
  </form>
</body>
</html>"""
