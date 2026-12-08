import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.httpsredirect import HTTPSRedirectMiddleware

from app import models  # noqa: F401  (enregistre les tables)
from app.config import CORS_ORIGINS, ENABLE_DOCS, FORCE_HTTPS, MAX_BODY_SIZE
from app.database import Base, engine
from app.errors import register_error_handlers
from app.middleware import MaxBodySizeMiddleware, SecurityHeadersMiddleware
from app.rate_limit import RateLimitMiddleware
from app.routers import albums, auth, carpools, events, groups, polls, shopping, threads, tickets, users

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s : %(message)s")
for _noisy in ("httpx", "httpx2"):
    logging.getLogger(_noisy).setLevel(logging.WARNING)

# Crée automatiquement les tables SQL au démarrage
Base.metadata.create_all(bind=engine)

tags_metadata = [
    {"name": "Système", "description": "État de l'API."},
    {"name": "Auth", "description": "Connexion et jeton JWT (en-tête `Authorization: Bearer <jeton>`)."},
    {"name": "Users", "description": "Utilisateurs (email unique)."},
    {"name": "Groups", "description": "Groupes public / privé / secret, membres et administrateurs."},
    {"name": "Events", "description": "Événements, organisateurs, participants, invitations et partage."},
    {"name": "Threads", "description": "Fils de discussion d'un groupe OU d'un événement, messages, commentaires."},
    {"name": "Photo albums", "description": "Albums photo d'un événement, photos et commentaires."},
    {"name": "Polls", "description": "Sondages : 1 réponse par question et par participant."},
    {"name": "Ticketing", "description": "Billetterie des événements publics."},
    {"name": "Shopping list", "description": "Ce que chaque participant apporte (unique par événement)."},
    {"name": "Carpooling", "description": "Covoiturage (bonus)."},
]

app = FastAPI(
    title="My Social Networks API",
    version="2.1.0",
    description="Refonte des API d'un réseau social : groupes, événements, discussions, albums, "
    "sondages, billetterie, shopping list et covoiturage.",
    openapi_tags=tags_metadata,
    # La documentation interactive décrit toute l'API : désactivée en production
    docs_url="/docs" if ENABLE_DOCS else None,
    redoc_url="/redoc" if ENABLE_DOCS else None,
    openapi_url="/openapi.json" if ENABLE_DOCS else None,
)

# --------------------------------------------------------------------------
# Sécurité. Le dernier middleware ajouté est le premier exécuté.
# --------------------------------------------------------------------------
# Étape 4 : rate limiting (100 requêtes / heure par défaut)
app.add_middleware(RateLimitMiddleware)

# Taille maximale du corps des requêtes
app.add_middleware(MaxBodySizeMiddleware, max_size=MAX_BODY_SIZE)

# Étape 1 : CORS, seules les origines autorisées peuvent appeler l'API depuis un navigateur
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=False,  # l'authentification passe par l'en-tête Authorization, pas par des cookies
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
    expose_headers=["X-RateLimit-Limit", "X-RateLimit-Remaining", "X-RateLimit-Reset", "Retry-After"],
    max_age=600,
)

# Étape 1 : en-têtes de sécurité façon Helmet (ajouté en dernier : s'applique aussi aux erreurs 429/413)
app.add_middleware(SecurityHeadersMiddleware)

# Étape 5 : redirection http:// -> https:// si demandé
if FORCE_HTTPS:
    app.add_middleware(HTTPSRedirectMiddleware)

# Étape 6 : erreurs propres, sans fuite d'informations
register_error_handlers(app)

for module in (auth, users, groups, events, threads, albums, polls, tickets, shopping, carpools):
    app.include_router(module.router)


@app.get("/api/health", tags=["Système"], summary="Vérifier que l'API répond")
def health_check():
    return {"status": "ok", "message": "L'API fonctionne parfaitement"}
