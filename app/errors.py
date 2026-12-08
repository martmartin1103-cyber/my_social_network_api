"""Étape 6 — Gestion des erreurs.

* Réponses toujours au même format JSON : {"detail": "..."} (+ "errors" pour la validation).
* Aucune trace de pile, requête SQL ou valeur envoyée n'est renvoyée au client :
  le détail est écrit dans les journaux du serveur, avec un identifiant pour le retrouver.
"""
import logging
import uuid
from http import HTTPStatus

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("app.errors")

_DEFAULT_MESSAGES = {
    400: "Requête invalide.",
    401: "Authentification requise.",
    403: "Accès refusé.",
    404: "Ressource introuvable.",
    405: "Méthode non autorisée.",
    409: "Conflit avec des données existantes.",
    413: "Corps de requête trop volumineux.",
    415: "Type de contenu non supporté.",
    429: "Trop de requêtes.",
}


# Messages en français pour les erreurs de validation les plus courantes
_VALIDATION_MESSAGES = {
    "missing": "Champ obligatoire.",
    "extra_forbidden": "Champ non autorisé.",
    "string_too_short": "{min_length} caractère(s) minimum.",
    "string_too_long": "{max_length} caractères maximum.",
    "string_pattern_mismatch": "Format invalide.",
    "string_type": "Doit être une chaîne de caractères.",
    "too_short": "{min_length} élément(s) minimum.",
    "too_long": "{max_length} éléments maximum.",
    "greater_than_equal": "Doit être supérieur ou égal à {ge}.",
    "greater_than": "Doit être supérieur à {gt}.",
    "less_than_equal": "Doit être inférieur ou égal à {le}.",
    "less_than": "Doit être inférieur à {lt}.",
    "int_parsing": "Doit être un nombre entier.",
    "int_type": "Doit être un nombre entier.",
    "float_parsing": "Doit être un nombre.",
    "bool_parsing": "Doit être un booléen (true / false).",
    "datetime_parsing": "Date invalide (format attendu : AAAA-MM-JJTHH:MM:SS).",
    "datetime_from_date_parsing": "Date invalide (format attendu : AAAA-MM-JJTHH:MM:SS).",
    "enum": "Valeur non autorisée. Valeurs possibles : {expected}.",
    "json_invalid": "JSON invalide.",
    "model_attributes_type": "Objet JSON attendu.",
    "list_type": "Liste attendue.",
}


def _message(err: dict) -> str:
    template = _VALIDATION_MESSAGES.get(err.get("type", ""))
    if template:
        try:
            return template.format(**err.get("ctx", {}))
        except (KeyError, IndexError):
            pass
    message = err.get("msg", "Valeur invalide.")
    if message.startswith("Value error, "):
        message = message[len("Value error, "):]
    if message.startswith("value is not a valid email address"):
        message = "Adresse email invalide."
    return message


def _field_name(loc: tuple) -> str:
    # ("body", "password") -> "password" ; ("query", "limit") -> "query.limit"
    parts = [str(p) for p in loc]
    if parts and parts[0] == "body":
        parts = parts[1:]
    return ".".join(parts) or "body"


async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    detail = exc.detail
    # Message par défaut de Starlette ("Not Found"...) remplacé par sa version française
    if detail == HTTPStatus(exc.status_code).phrase:
        detail = ""
    if not isinstance(detail, str) or detail == "" or exc.status_code >= 500:
        detail = _DEFAULT_MESSAGES.get(exc.status_code, "Erreur.")
    return JSONResponse(status_code=exc.status_code, content={"detail": detail}, headers=exc.headers)


async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """Explique chaque champ refusé, sans renvoyer la valeur envoyée (elle peut contenir un mot de passe)."""
    errors = []
    for err in exc.errors():
        errors.append({"field": _field_name(err.get("loc", ())), "message": _message(err), "type": err.get("type")})
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content={"detail": "Les données envoyées sont invalides.", "errors": errors},
    )


async def integrity_error_handler(request: Request, exc: IntegrityError) -> JSONResponse:
    logger.warning("Contrainte d'intégrité violée sur %s %s : %s", request.method, request.url.path, exc.orig)
    return JSONResponse(status_code=409, content={"detail": _DEFAULT_MESSAGES[409]})


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    error_id = uuid.uuid4().hex[:12]
    logger.exception("Erreur %s sur %s %s", error_id, request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "Erreur interne du serveur.", "error_id": error_id},
    )


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(IntegrityError, integrity_error_handler)
    app.add_exception_handler(SQLAlchemyError, unhandled_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)
