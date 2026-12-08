"""Configuration de l'application, lue dans les variables d'environnement (ou le fichier .env)."""
import logging
import os
import secrets

from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger("app.config")


def _bool(name: str, default: bool) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def _list(name: str, default: str) -> list[str]:
    return [item.strip() for item in os.getenv(name, default).split(",") if item.strip()]


# "development" ou "production"
ENV = os.getenv("ENV", "development").strip().lower()
IS_PRODUCTION = ENV == "production"

# --------------------------------------------------------------------------
# JWT (étape 2)
# --------------------------------------------------------------------------
SECRET_KEY = os.getenv("SECRET_KEY", "")
if len(SECRET_KEY) < 32:
    if IS_PRODUCTION:
        raise RuntimeError("SECRET_KEY doit être définie (32 caractères minimum) en production.")
    # En développement : clé aléatoire à chaque démarrage (les jetons ne survivent pas à un redémarrage).
    logger.warning("SECRET_KEY absente ou trop courte : une clé aléatoire temporaire est utilisée.")
    SECRET_KEY = secrets.token_urlsafe(48)

JWT_ALGORITHM = "HS256"
JWT_ISSUER = "my-social-network-api"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))

# --------------------------------------------------------------------------
# CORS (étape 1) : seules ces origines peuvent appeler l'API depuis un navigateur
# --------------------------------------------------------------------------
CORS_ORIGINS = _list("CORS_ORIGINS", "http://localhost:3000,https://localhost:3000,http://127.0.0.1:3000")

# --------------------------------------------------------------------------
# Rate limiting (étape 4)
# --------------------------------------------------------------------------
RATE_LIMIT_ENABLED = _bool("RATE_LIMIT_ENABLED", True)
RATE_LIMIT = os.getenv("RATE_LIMIT", "100/hour")  # par utilisateur connecté, sinon par adresse IP
LOGIN_RATE_LIMIT = os.getenv("LOGIN_RATE_LIMIT", "5/minute")  # contre le brute force des mots de passe

# --------------------------------------------------------------------------
# HTTPS (étape 5)
# --------------------------------------------------------------------------
FORCE_HTTPS = _bool("FORCE_HTTPS", False)  # redirige http:// vers https://
SSL_CERTFILE = os.getenv("SSL_CERTFILE", "certs/cert.pem")
SSL_KEYFILE = os.getenv("SSL_KEYFILE", "certs/key.pem")

# --------------------------------------------------------------------------
# Divers
# --------------------------------------------------------------------------
MAX_BODY_SIZE = int(os.getenv("MAX_BODY_SIZE", str(1024 * 1024)))  # 1 Mo
# La documentation interactive expose la structure de l'API : désactivée en production
ENABLE_DOCS = _bool("ENABLE_DOCS", not IS_PRODUCTION)
