from ..web import PUBLIC


def register(app):
    app.router.add("GET", "/health", lambda request: {"ok": True}, PUBLIC)
