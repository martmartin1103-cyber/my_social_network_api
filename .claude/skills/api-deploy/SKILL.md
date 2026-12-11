---
name: api-deploy
description: Gère le déploiement complet d'une API (Python/FastAPI en priorité, adaptable) de bout en bout : inventaire du dépôt, analyse préalable par trois sous-agents en parallèle (besoins API, architecture infra, sécurité et exploitation), décision d'architecture argumentée, durcissement du code, conteneurisation, CI/CD, vérification locale dans un vrai conteneur, déploiement sur la plateforme choisie, contrôles post-déploiement et runbook. À utiliser quand l'utilisateur dit « déploie mon API », « mettre en prod », « héberger l'API », « Dockerfile / CI/CD pour l'API », « quelle infra pour mon API ».
---

# api-deploy : déployer une API, de l'analyse à la prod

Principe : **réfléchir avant de construire**. Trois analyses indépendantes, une décision écrite et validée par l'utilisateur, puis des artefacts testés dans un vrai conteneur avant tout déploiement. Rien n'est poussé vers une plateforme sans accord explicite.

Fichiers du skill :
- `scripts/inventory.py` : inventaire factuel du dépôt (entrée commune des sous-agents).
- `scripts/smoke.py` : test de fumée contre une URL ; rejoue un scénario seulement avec `--i-know-this-writes-data`.
- `scripts/prod_check.sh` : contrôles « prêt pour la prod » en lecture seule contre une URL (code de sortie = nombre de bloquants).
- `assets/` : `Dockerfile.python-asgi`, `dockerignore`, `env.example`, `docker-compose.{postgres,sqlite}.yml`, `github/ci.yml`, `github/deploy-{render,cloudrun}.yml`, `platforms/{render.yaml,fly.toml}`.
- `references/platforms.md` : options, matrice de décision, questions à poser.
- `references/hardening-fastapi.md` : corrections de code type (secret, docs, hôtes, CORS, en-têtes, readiness, rate limit, seed, migrations, PostgreSQL, intégrité).
- `references/analyse-my_social_network_api.md` : exemple complet de synthèse sur ce dépôt.
- Sous-agents : `.claude/agents/api-needs-analyst.md`, `infra-architect.md`, `security-ops-reviewer.md`.

## Phase 1 : inventaire (lecture seule)
```bash
python .claude/skills/api-deploy/scripts/inventory.py . > /tmp/inventory.md
python -m pytest -q     # ou le lanceur de tests du projet : noter le résultat exact
```
Si les tests échouent, s'arrêter et le dire : on ne déploie pas un build rouge.

## Phase 2 : analyse par trois sous-agents en parallèle
Lancer **dans un même message** trois appels à l'outil Agent, `subagent_type` = `api-needs-analyst`, `infra-architect`, `security-ops-reviewer` (à défaut, `general-purpose` avec le contenu du fichier de l'agent comme consigne). Donner à chacun : le chemin du dépôt, le contenu de `/tmp/inventory.md` et les contraintes déjà connues de l'utilisateur. Ils ne modifient rien.

Puis **synthétiser soi-même**, sans recopier :
- recouper les constats (deux agents peuvent se contredire, et les chiffres d'un agent peuvent être faux : recalculer les scores, recompter les endpoints, vérifier les `fichier:ligne` douteux) ;
- écrire `docs/deploy/ANALYSE.md` sur le modèle de `references/analyse-my_social_network_api.md` : faits clés, exigences Bloquant / Important / Confort, options et matrice recalculée, recommandation, décisions ouvertes.

## Phase 3 : décision avec l'utilisateur
Poser en une fois (AskUserQuestion si disponible) les questions de `references/platforms.md` qui restent ouvertes : contexte (démo ou prod), budget, plateforme ou compte cloud existant, données réelles, domaine. Proposer l'option recommandée en premier. Consigner le choix dans `docs/deploy/ADR-001-architecture.md` (contexte, options, décision, conséquences).

## Phase 4 : durcissement du code
Appliquer les points **bloquants** de l'analyse avec `references/hardening-fastapi.md`, un changement à la fois, tests verts après chacun, et un test ajouté par règle (ex. démarrage refusé sans `SECRET_KEY` en production, `/docs` en 404 en production). Les points **Important** sont proposés en une liste ; les appliquer si l'utilisateur dit oui. Ne pas toucher au comportement métier.

## Phase 5 : artefacts de déploiement
À partir de `assets/`, en remplaçant les valeurs `__ENTRE_TIRETS__` (module ASGI, chemin du health, dossiers à copier, nom du service) :
- `Dockerfile`, `.dockerignore`, `.env.example` (sans aucune valeur secrète) ;
- `docker-compose.yml` : variante PostgreSQL ou SQLite selon la décision ;
- `requirements-dev.txt` si les dépendances de test sont mêlées ;
- `.github/workflows/ci.yml` (tests, pip-audit, garde-fou secrets, image GHCR, fumée de l'image) ;
- config de la plateforme choisie et `.github/workflows/deploy.yml` correspondant ;
- `docs/deploy/RUNBOOK.md` : déployer, variables et secrets à créer (où et comment), migrations, rollback (redéployer le tag SHA précédent), sauvegarde et restauration, supervision.

Vérifier : `grep -rn "__[A-Z_]*__"` ne renvoie rien dans les fichiers produits ; YAML et TOML se chargent.

## Phase 6 : vérification locale dans un vrai conteneur
```bash
docker build -t api:local .
docker run -d --name api-local -p 8000:8000 -e APP_ENV=staging \
  -e SECRET_KEY="$(python -c 'import secrets;print(secrets.token_urlsafe(48))')" \
  -e DATABASE_URL=sqlite:////data/app.db -e WEB_CONCURRENCY=1 -v api-local-data:/data api:local
python .claude/skills/api-deploy/scripts/smoke.py http://127.0.0.1:8000 --scenario <module:STEPS> --i-know-this-writes-data
docker restart api-local   # la donnée doit survivre (volume) ; puis docker stop : arrêt propre
bash .claude/skills/api-deploy/scripts/prod_check.sh http://127.0.0.1:8000 --skip-ratelimit
```
Attendus : image non-root, HEALTHCHECK `healthy`, scénario 100 % conforme, données conservées après redémarrage, arrêt propre. En local (HTTP), seul l'échec « HTTPS » de `prod_check` est normal. Si le daemon Docker n'est pas lancé, le démarrer (`dockerd &`) ou demander à l'utilisateur ; derrière un proxy TLS d'entreprise, ajouter le certificat au **seul** étage de build d'un Dockerfile de test, jamais au Dockerfile livré.

## Phase 7 : déploiement (accord explicite obligatoire)
Annoncer en une phrase ce qui va être créé ou poussé, où, et ce que ça coûte, puis attendre le « oui ».
- Créer les secrets dans le coffre de la plateforme (l'utilisateur les saisit ; ne jamais les écrire dans le chat, un fichier suivi ou un log).
- Créer la base managée, lancer les migrations, déployer l'image taguée par SHA.
- Si la plateforme exige une connexion (Render, GCP, Fly…) et que la session n'a ni CLI connectée ni accès réseau à son API, préparer tout ce qui est dans le dépôt et donner à l'utilisateur la liste exacte des clics et commandes restants ; ne pas prétendre avoir déployé.

## Phase 8 : contrôle après déploiement et rapport
```bash
bash .claude/skills/api-deploy/scripts/prod_check.sh "$BASE_URL" --ready /api/ready
python .claude/skills/api-deploy/scripts/smoke.py "$BASE_URL"          # lecture seule en production
```
Le scénario complet ne tourne que sur staging ou un environnement éphémère. Rapport final : URL, résultat de `prod_check` (0 bloquant attendu), ce qui a été exécuté et vérifié, ce qui reste à faire (points Important non traités), coût mensuel estimé, procédure de rollback. Proposer ensuite le skill `build-explainer` pour produire l'interface de compréhension du build.

## Règles
- Aucun secret dans le dépôt, l'image, les logs ou la conversation ; `.env` reste ignoré par git.
- Jamais de seed, de scénario d'écriture ni de `--reload` contre la production.
- Une base sur disque éphémère est perdue au redéploiement : SQLite seulement avec volume, une instance et un worker.
- Chaque affirmation du rapport (« testé », « déployé », « 0 bloquant ») correspond à une commande réellement exécutée ; sinon, écrire « non vérifié » et dire pourquoi.
- Commits et push seulement si l'utilisateur le demande, sur la branche de travail.
