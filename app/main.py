from fastapi import FastAPI

from app import models  # noqa: F401  (enregistre les tables)
from app.database import Base, engine
from app.routers import albums, auth, carpools, events, groups, polls, shopping, threads, tickets, users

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
    version="2.0.0",
    description="Refonte des API d'un réseau social : groupes, événements, discussions, albums, "
    "sondages, billetterie, shopping list et covoiturage.",
    openapi_tags=tags_metadata,
)

for module in (auth, users, groups, events, threads, albums, polls, tickets, shopping, carpools):
    app.include_router(module.router)


@app.get("/api/health", tags=["Système"], summary="Vérifier que l'API répond")
def health_check():
    return {"status": "ok", "message": "L'API fonctionne parfaitement"}
