"""Étape 1 — En-têtes HTTP de sécurité (équivalent Python du middleware Helmet d'Express)."""
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

# Mêmes en-têtes que Helmet par défaut
SECURITY_HEADERS = {
    # Interdit tout chargement de ressource : une réponse JSON n'en a pas besoin (bloque les XSS)
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Origin-Agent-Cluster": "?1",
    "Referrer-Policy": "no-referrer",
    # Le navigateur n'utilisera plus que HTTPS pendant 180 jours (ignoré en HTTP)
    "Strict-Transport-Security": "max-age=15552000; includeSubDomains",
    "X-Content-Type-Options": "nosniff",  # pas de devinette du type MIME
    "X-DNS-Prefetch-Control": "off",
    "X-Download-Options": "noopen",
    "X-Frame-Options": "DENY",  # anti-clickjacking
    "X-Permitted-Cross-Domain-Policies": "none",
    "X-XSS-Protection": "0",  # filtre obsolète des vieux navigateurs, désactivé comme le fait Helmet
}

# Swagger UI et ReDoc chargent leurs scripts depuis un CDN : politique adaptée pour ces pages seulement
DOCS_CSP = (
    "default-src 'self'; "
    "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://fonts.googleapis.com; "
    "font-src 'self' https://fonts.gstatic.com; "
    "img-src 'self' data: https://fastapi.tiangolo.com https://cdn.redoc.ly; "
    "worker-src 'self' blob:; connect-src 'self'; frame-ancestors 'none'"
)
DOCS_PATHS = ("/docs", "/redoc")


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)
        for name, value in SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        if request.url.path.startswith(DOCS_PATHS):
            response.headers["Content-Security-Policy"] = DOCS_CSP
        if request.url.path.startswith("/api/"):
            # Données personnelles : ne jamais les garder dans un cache
            response.headers.setdefault("Cache-Control", "no-store")
        return response


class MaxBodySizeMiddleware(BaseHTTPMiddleware):
    """Refuse les corps de requête trop gros (protection contre l'épuisement mémoire)."""

    def __init__(self, app, max_size: int):
        super().__init__(app)
        self.max_size = max_size

    async def dispatch(self, request: Request, call_next) -> Response:
        length = request.headers.get("content-length")
        if length is not None and (not length.isdigit() or int(length) > self.max_size):
            return JSONResponse(status_code=413, content={"detail": "Corps de requête trop volumineux."})
        return await call_next(request)
