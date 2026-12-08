"""Hachage des mots de passe et jetons JWT."""
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

import jwt

from app.config import ACCESS_TOKEN_EXPIRE_MINUTES, JWT_ALGORITHM, JWT_ISSUER, SECRET_KEY

_PBKDF2_ITERATIONS = 260_000


def hash_password(password: str) -> str:
    """PBKDF2-SHA256 avec sel aléatoire. Format : pbkdf2_sha256$iterations$sel$hash."""
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), _PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${_PBKDF2_ITERATIONS}${salt}${digest.hex()}"


# Hash factice : permet de faire le même calcul quand l'email n'existe pas,
# pour qu'un attaquant ne puisse pas deviner les comptes existants au temps de réponse.
DUMMY_PASSWORD_HASH = hash_password(secrets.token_hex(16))


def verify_password(password: str, password_hash: str) -> bool:
    try:
        algorithm, iterations, salt, expected = password_hash.split("$")
    except ValueError:
        return False
    if algorithm != "pbkdf2_sha256":
        return False
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), int(iterations))
    return hmac.compare_digest(digest.hex(), expected)


# --------------------------------------------------------------------------
# JWT
# --------------------------------------------------------------------------
class TokenError(Exception):
    """Jeton refusé. `message` est destiné au client."""

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


def create_access_token(user_id: int) -> str:
    """Jeton signé avec la clé secrète (HS256), valable ACCESS_TOKEN_EXPIRE_MINUTES minutes."""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "iss": JWT_ISSUER,
        "iat": now,
        "exp": now + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES),
        "jti": secrets.token_hex(8),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> int:
    """Vérifie signature, algorithme, émetteur et expiration. Lève TokenError sinon."""
    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[JWT_ALGORITHM],  # liste fermée : refuse "alg": "none" et les autres algorithmes
            issuer=JWT_ISSUER,
            options={"require": ["exp", "iat", "sub", "iss"]},
        )
        return int(payload["sub"])
    except jwt.ExpiredSignatureError:
        raise TokenError("Jeton expiré : reconnectez-vous.") from None
    except (jwt.PyJWTError, ValueError):
        raise TokenError("Jeton invalide.") from None


def user_id_from_token(token: str) -> int | None:
    """Version silencieuse (utilisée par le rate limiting)."""
    try:
        return decode_access_token(token)
    except TokenError:
        return None
