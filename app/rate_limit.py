"""Étape 4 — Rate limiting (équivalent Python d'express-rate-limit).

Construit sur `limits`, la bibliothèque utilisée par slowapi et Flask-Limiter :
* toute l'API : RATE_LIMIT (100 requêtes / heure par défaut), un compteur par utilisateur connecté
  (identifié par son jeton) ou, à défaut, par adresse IP ;
* connexion : LOGIN_RATE_LIMIT (5 / minute par IP) contre le brute force des mots de passe.

Au-delà : 429 Too Many Requests avec l'en-tête Retry-After.
Les compteurs sont en mémoire : en production avec plusieurs instances, utiliser Redis
(`limits.storage.RedisStorage`).
"""
import math
import time

from limits import parse
from limits.storage import MemoryStorage
from limits.strategies import MovingWindowRateLimiter
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.config import LOGIN_RATE_LIMIT, RATE_LIMIT, RATE_LIMIT_ENABLED
from app.security import user_id_from_token

EXEMPT_PATHS = {"/api/health"}
LOGIN_PATH = "/api/v1/auth/login"


def client_ip(request: Request) -> str:
    # Derrière un proxy inverse, lancer uvicorn avec --proxy-headers pour obtenir la vraie IP
    return request.client.host if request.client else "inconnu"


def client_key(request: Request) -> str:
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        user_id = user_id_from_token(auth[7:].strip())
        if user_id is not None:
            return f"user:{user_id}"
    return f"ip:{client_ip(request)}"


class RateLimiter:
    def __init__(self, enabled: bool = RATE_LIMIT_ENABLED):
        self.enabled = enabled
        self.storage = MemoryStorage()
        self.strategy = MovingWindowRateLimiter(self.storage)
        self.global_limit = parse(RATE_LIMIT)
        self.login_limit = parse(LOGIN_RATE_LIMIT)

    def reset(self) -> None:
        self.storage.reset()

    def rules_for(self, request: Request):
        """(nom, limite, clé) à vérifier pour cette requête."""
        if request.method == "OPTIONS" or request.url.path in EXEMPT_PATHS:
            return []
        rules = [("api", self.global_limit, client_key(request))]
        if request.url.path == LOGIN_PATH and request.method == "POST":
            rules.append(("login", self.login_limit, f"ip:{client_ip(request)}"))
        return rules

    def headers(self, limit, key: str, name: str) -> dict:
        stats = self.strategy.get_window_stats(limit, name, key)
        return {
            "X-RateLimit-Limit": str(limit.amount),
            "X-RateLimit-Remaining": str(max(stats.remaining, 0)),
            "X-RateLimit-Reset": str(math.ceil(stats.reset_time)),
        }


limiter = RateLimiter()


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        if not limiter.enabled:
            return await call_next(request)

        rules = limiter.rules_for(request)
        for name, limit, key in rules:
            if not limiter.strategy.hit(limit, name, key):
                headers = limiter.headers(limit, key, name)
                retry_after = max(1, math.ceil(int(headers["X-RateLimit-Reset"]) - time.time()))
                return JSONResponse(
                    status_code=429,
                    content={"detail": f"Trop de requêtes : limite de {limit.amount} par "
                                       f"{_period(limit)} atteinte. Réessayez dans {retry_after} s."},
                    headers={**headers, "Retry-After": str(retry_after)},
                )

        response = await call_next(request)
        if rules:  # la règle la plus stricte de la requête est annoncée au client
            name, limit, key = rules[-1]
            response.headers.update(limiter.headers(limit, key, name))
        return response


def _period(limit) -> str:
    seconds = limit.get_expiry()
    if seconds % 3600 == 0:
        return "heure" if seconds == 3600 else f"{seconds // 3600} heures"
    if seconds % 60 == 0:
        return "minute" if seconds == 60 else f"{seconds // 60} minutes"
    return f"{seconds} secondes"
