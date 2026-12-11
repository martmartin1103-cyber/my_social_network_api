# Durcissement d'une API FastAPI avant déploiement

Chaque bloc correspond à un contrôle de `scripts/prod_check.sh` ou à un point bloquant des sous-agents. Adapter les noms aux fichiers du projet, garder les tests verts après **chaque** changement, et ajouter un test par règle.

Version de chaque nouveau paquet : épingler la dernière version publiée au moment de l'ajout (`pip index versions <paquet>`), jamais une version recopiée d'ici.

## 1. Configuration centralisée et démarrage refusé sans secret
```python
# app/config.py
import os

APP_ENV = os.getenv("APP_ENV", "development")          # development | ci | staging | production
IS_PROD = APP_ENV in ("production", "staging")
_DEV_KEY = "dev-only-insecure-key-change-me-0123456789"
SECRET_KEY = os.getenv("SECRET_KEY") or ("" if IS_PROD else _DEV_KEY)
if IS_PROD and (len(SECRET_KEY) < 32 or SECRET_KEY == _DEV_KEY):
    raise RuntimeError("SECRET_KEY absente ou trop faible : démarrage refusé en production.")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60" if IS_PROD else "1440"))
ALLOWED_HOSTS = [h.strip() for h in os.getenv("ALLOWED_HOSTS", "*").split(",") if h.strip()]
CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()]
```
`security.py` importe `SECRET_KEY` depuis `config` au lieu de `os.getenv("SECRET_KEY", "<défaut>")`.
Test : `APP_ENV=production SECRET_KEY= python -c "import app.main"` doit échouer.

## 2. Docs fermées, hôtes de confiance, CORS, en-têtes
```python
# app/main.py
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from app import config

app = FastAPI(..., docs_url=None if config.IS_PROD else "/docs",
              redoc_url=None if config.IS_PROD else "/redoc",
              openapi_url=None if config.IS_PROD else "/openapi.json")
app.add_middleware(TrustedHostMiddleware, allowed_hosts=config.ALLOWED_HOSTS)
if config.CORS_ORIGINS:
    app.add_middleware(CORSMiddleware, allow_origins=config.CORS_ORIGINS,
                       allow_methods=["*"], allow_headers=["Authorization", "Content-Type"])

@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    if config.IS_PROD:
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response
```
Le `TestClient` envoie `Host: testserver` : en tests, laisser `ALLOWED_HOSTS=*` (défaut) ou y ajouter `testserver`.

## 3. Readiness qui teste la base
```python
from sqlalchemy import text

@app.get("/api/ready", tags=["Système"])
def ready(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ready"}
```
Le health reste la liveness (sans base) ; l'hébergeur ou l'orchestrateur sonde `/api/ready` avant d'envoyer du trafic.

## 4. Rate limiting (slowapi)
```python
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address, enabled=config.IS_PROD or os.getenv("RATE_LIMIT") == "1")
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

@router.post("/login")
@limiter.limit("10/minute")
def login(request: Request, credentials: LoginRequest, ...): ...
```
À poser au minimum sur : connexion, création de compte, toute route publique qui écrit (achat de billet…). Avec plusieurs instances, préférer une limite au proxy ou un stockage Redis (`storage_uri`). Désactivé en tests sauf test dédié.

## 5. Seed et scripts de démo interdits en production
```python
# en tête de scripts/seed.py
from app import config
if config.IS_PROD:
    raise SystemExit("Seed interdit quand APP_ENV=production.")
```
Les scripts `start.sh` / `start.bat` restent des outils de développement ; l'image Docker ne les copie pas et ne les lance pas.

## 6. Schéma : migrations au lieu de create_all
1. Ajouter `alembic` aux dépendances ; `alembic init migrations`.
2. `migrations/env.py` : `from app.database import Base, DATABASE_URL` ; `from app import models` ; `target_metadata = Base.metadata` ; `config.set_main_option("sqlalchemy.url", DATABASE_URL)`.
3. `alembic revision --autogenerate -m "schema initial"`, relire le fichier généré.
4. `create_all` seulement hors production (`if not config.IS_PROD: Base.metadata.create_all(...)`) : les tests qui en dépendent continuent de fonctionner.
5. Au déploiement : `alembic upgrade head` (Render `preDeployCommand`, job Cloud Run, `docker compose run api alembic upgrade head`) **avant** de basculer le trafic.

## 7. PostgreSQL
Ajouter `psycopg[binary]` ; URL `postgresql+psycopg://user:pwd@host:5432/db` ; `create_engine(url, pool_pre_ping=True)` ; garder les options SQLite conditionnelles (déjà le cas si `connect_args` dépend du préfixe d'URL). Les plateformes donnent parfois `postgres://...` : convertir le préfixe au chargement.

## 8. Erreurs d'intégrité et courses critiques
```python
from sqlalchemy.exc import IntegrityError
from fastapi.responses import JSONResponse

@app.exception_handler(IntegrityError)
async def integrity_error(request, exc):
    return JSONResponse(status_code=409, content={"detail": "Conflit avec une donnée existante."})
```
Pour un stock (billets, places) : contrainte unique en base + vérification et insertion dans la même transaction, avec `SELECT ... FOR UPDATE` sur PostgreSQL.

## 9. Dépendances et logs
- `requirements.txt` : exécution seulement ; `requirements-dev.txt` : `-r requirements.txt` + pytest, httpx, pip-audit.
- Logs : `--access-log` d'uvicorn sur stdout ; ne jamais journaliser l'en-tête `Authorization`, les corps de requête ni les mots de passe.
- `--no-server-header` et `--proxy-headers` déjà dans le Dockerfile du skill.
