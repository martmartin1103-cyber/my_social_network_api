# Analyse de déploiement : my_social_network_api (11 déc. 2026)

Synthèse des trois sous-agents (`api-needs-analyst`, `infra-architect`, `security-ops-reviewer`) lancés en parallèle sur le dépôt, puis recoupée et vérifiée. Sert d'exemple de livrable de la phase 2 du skill et de point de départ pour ce dépôt.

## Ce qui a été vérifié en exécution
- `pytest` : 39 tests verts. Scénario `scripts/scenario.py` : 132/132 étapes conformes, en mémoire et contre le conteneur.
- Image construite depuis `assets/Dockerfile.python-asgi` : utilisateur `app` (uid 10001), HEALTHCHECK `healthy`, 288 Mo, pas d'en-tête `server`.
- Base SQLite sur volume `/data` : données conservées après `docker restart` ; arrêt propre sur SIGTERM.
- `prod_check.sh` contre le conteneur non durci : **5 bloquants** (HTTPS, `/docs`, `/redoc`, `/openapi.json`, pas de rate limit) et 3 points à voir (HSTS, X-Content-Type-Options, Host inconnu accepté).

## Faits clés (fichier:ligne)
| Sujet | Constat |
|---|---|
| Surface | 94 opérations sur 48 chemins ; publiques : `POST /users` (users.py:31), `POST /auth/login` (auth.py:13), lecture des types de billets (tickets.py:100, 112), achat de billet (tickets.py:159) |
| Coût CPU | PBKDF2 260 000 itérations (security.py:14) : ~0,1 à 0,3 s par connexion ou inscription |
| Secret | `SECRET_KEY` a une valeur par défaut publique (security.py:10) : jetons falsifiables si la variable manque |
| Jeton | 24 h (security.py:12), sans révocation |
| Schéma | `create_all` à l'import (main.py:8), pas de migrations |
| Base | SQLite relative `./social_network.db` (database.py:9) : volume + 1 instance + 1 worker, ou PostgreSQL (aucun driver présent) |
| Démarrage | `start.sh` lance `seed --reset` (drop_all, comptes alice/bob/carol à mot de passe connu) : outil de dev uniquement |
| Contrat | `/docs`, `/redoc`, `/openapi.json` ouverts (main.py:24) ; `/api/health` statique, pas de readiness |
| Manques | aucun middleware (CORS, TrustedHost, en-têtes), pas de rate limit, pas de logs structurés, `IntegrityError` → 500 |
| Données | survente possible : contrôle de stock puis insertion sans verrou (tickets.py:176-183) ; la recherche d'utilisateurs expose les emails de tous les comptes (users.py:55, schemas.py:56) |
| Dépendances | épinglées, mais pytest et httpx mêlés aux dépendances d'exécution |
| Dépôt | ni `.env` ni base suivis par git ; pas de Dockerfile ni de CI |

## Exigences retenues
**Bloquant** : secret fort injecté et démarrage refusé sans lui ; base persistante (volume mono-instance ou PostgreSQL) avec sauvegarde ; jamais de seed en prod ; TLS ; rate limit sur connexion, inscription et achat de billet ; docs fermées en prod.
**Important** : migrations Alembic ; `/api/ready` avec `SELECT 1` ; handler `IntegrityError` → 409 ; billetterie atomique ; CORS et TrustedHost ; en-têtes de sécurité ; logs sans secrets ; jeton ≤ 60 min ; email retiré des réponses publiques ; `requirements-dev.txt` ; pip-audit en CI.
**Confort** : pagination de toutes les listes ; N+1 de la billetterie ; codes 429 et 500 documentés ; version 2.0.0 contre préfixe v1.

## Architecture recommandée
- **Démo ou soutenance (A1)** : image Docker sur Render free + PostgreSQL gratuit (Neon). Coût 0 €, démarrage à froid accepté. SQLite exclu (disque éphémère).
- **Production petite équipe (B1)** : Cloud Run + PostgreSQL managé, migrations par job avant bascule, secrets dans Secret Manager. Alternative sans GCP : Render payant (B2).
- Dans les deux cas : `requirements` séparés, durcissement de `references/hardening-fastapi.md`, CI `assets/github/ci.yml`.

## Décisions encore ouvertes (à demander)
Budget et durée de vie, données réelles ou démo, compte cloud disponible, domaine, dépôt public ou privé.
