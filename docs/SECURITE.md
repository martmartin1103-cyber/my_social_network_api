# TP API & Sécurité — Compte rendu

L'énoncé est écrit pour Node.js / Express. Cette API est en **Python / FastAPI** : chaque étape est
réalisée avec l'outil équivalent de l'écosystème Python.

| Étape | Outil demandé (Express) | Équivalent utilisé ici | Fichier |
| --- | --- | --- | --- |
| 1. En-têtes HTTP | `helmet` | Middleware `SecurityHeadersMiddleware` (mêmes en-têtes que Helmet) | `app/middleware.py` |
| 1. CORS | `cors` | `CORSMiddleware` de FastAPI | `app/main.py` |
| 2. JWT | `jsonwebtoken` | `PyJWT` + dépendance `get_current_user` | `app/security.py`, `app/deps.py` |
| 3. Validation | `validator` / `mongoose` | `Pydantic` (schémas typés) | `app/schemas.py` |
| 4. Rate limiting | `express-rate-limit` | `limits` (moteur de slowapi / Flask-Limiter) | `app/rate_limit.py` |
| 5. HTTPS | `https.createServer` | `uvicorn` avec certificat SSL auto-signé | `scripts/serve.py`, `scripts/gen_cert.py` |
| 6. Erreurs | middleware d'erreur Express | Gestionnaires d'exceptions FastAPI | `app/errors.py` |
| 7. Paquets | `npm audit` / `npm update` | `pip-audit` / versions épinglées à jour | `requirements.txt` |

Les tests automatiques de chaque étape sont dans `tests/test_security.py` (`pytest`).

Lancer l'API en HTTPS avec les données de démo :

```bash
python -m scripts.seed --reset
python -m scripts.serve            # https://127.0.0.1:8443/docs
```

Dans les exemples ci-dessous, `--cacert certs/cert.pem` permet à curl de faire confiance au certificat
auto-signé (`-k` désactive la vérification, à éviter).

---

## 1. En-têtes HTTP de sécurité et CORS

### Helmet
Chaque réponse reçoit les en-têtes que Helmet ajoute par défaut :

| En-tête | Rôle |
| --- | --- |
| `Content-Security-Policy: default-src 'none'; frame-ancestors 'none'` | Une réponse JSON ne charge aucune ressource : un script injecté ne peut pas s'exécuter (XSS) |
| `X-Content-Type-Options: nosniff` | Le navigateur ne « devine » pas le type : un JSON ne peut pas être interprété comme du HTML/JS |
| `X-Frame-Options: DENY` | L'API ne peut pas être affichée dans une iframe (clickjacking) |
| `Strict-Transport-Security: max-age=15552000; includeSubDomains` | Le navigateur n'utilise plus que HTTPS pendant 180 jours |
| `Referrer-Policy: no-referrer` | Aucune URL n'est transmise à un site tiers |
| `Cross-Origin-Opener-Policy`, `Cross-Origin-Resource-Policy: same-origin` | Isolation vis-à-vis des autres sites |
| `X-Permitted-Cross-Domain-Policies: none`, `X-DNS-Prefetch-Control: off`, `X-Download-Options: noopen`, `Origin-Agent-Cluster: ?1` | Comme Helmet |
| `X-XSS-Protection: 0` | Désactive l'ancien filtre XSS des navigateurs, lui-même source de failles (choix de Helmet) |
| `Cache-Control: no-store` (routes `/api/`) | Les données personnelles ne sont pas gardées en cache |

Équivalent de `app.disable("x-powered-by")` : le serveur est lancé avec `server_header=False`, il
n'annonce plus `server: uvicorn`.

Seules les pages `/docs` et `/redoc` ont une politique CSP plus souple, car Swagger UI charge ses
scripts depuis un CDN. En production (`ENV=production`), ces pages sont désactivées.

```bash
curl -i --cacert certs/cert.pem https://127.0.0.1:8443/api/health
```

### CORS
Seules les origines listées dans `CORS_ORIGINS` (par défaut `http://localhost:3000`) peuvent appeler
l'API depuis un navigateur. Méthodes et en-têtes autorisés limités au nécessaire, pas de cookies
(`allow_credentials=False`, le jeton passe par l'en-tête `Authorization`).

```bash
# Origine autorisée -> access-control-allow-origin: http://localhost:3000
curl -i --cacert certs/cert.pem -X OPTIONS https://127.0.0.1:8443/api/v1/users \
  -H "Origin: http://localhost:3000" -H "Access-Control-Request-Method: GET"

# Origine inconnue -> 400, aucun en-tête access-control-allow-origin
curl -i --cacert certs/cert.pem -X OPTIONS https://127.0.0.1:8443/api/v1/users \
  -H "Origin: https://site-malveillant.example" -H "Access-Control-Request-Method: GET"
```

---

## 2. Authentification JWT

**Création** (`POST /api/v1/auth/login`) : si l'email et le mot de passe sont bons, un jeton est signé
avec la clé secrète `SECRET_KEY` (HS256). Il contient `sub` (id utilisateur), `iss` (émetteur),
`iat` (émission), `exp` (expiration, 60 min par défaut) et `jti` (identifiant unique).

**Vérification** (`get_current_user` dans `app/deps.py`, l'équivalent du middleware Express) : chaque
route protégée exige `Authorization: Bearer <jeton>`. Sont vérifiés : la signature, l'algorithme
(liste fermée `["HS256"]`, ce qui bloque l'attaque `"alg": "none"`), l'émetteur, la présence de
`exp`/`iat`/`sub`, l'expiration, et l'existence de l'utilisateur.

| Cas | Réponse 401 |
| --- | --- |
| Pas d'en-tête | `Jeton manquant : envoyez l'en-tête « Authorization: Bearer <jeton> ».` |
| Jeton expiré | `Jeton expiré : reconnectez-vous.` |
| Signature, algorithme ou format invalide | `Jeton invalide.` |
| Utilisateur supprimé depuis | `Jeton invalide.` |

Autres protections :
* `SECRET_KEY` absente : clé aléatoire en développement, **démarrage refusé en production**.
* Mots de passe hachés en PBKDF2-SHA256 avec sel (260 000 itérations).
* Même temps de réponse que l'email existe ou non (hash factice vérifié) : impossible de deviner
  les comptes existants.

```bash
TOKEN=$(curl -s --cacert certs/cert.pem https://127.0.0.1:8443/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"alice@example.com","password":"motdepasse123"}' | python -c "import sys,json;print(json.load(sys.stdin)['access_token'])")
curl --cacert certs/cert.pem https://127.0.0.1:8443/api/v1/auth/me -H "Authorization: Bearer $TOKEN"
curl --cacert certs/cert.pem https://127.0.0.1:8443/api/v1/auth/me      # 401 Jeton manquant
```

---

## 3. Validation des entrées

Pydantic joue le rôle de validator / mongoose : chaque corps de requête est comparé à un schéma.

| Règle | Exemple |
| --- | --- |
| Champs inconnus refusés (`extra="forbid"`) | Impossible d'envoyer `"is_admin": true` ou `"id": 1` (mass assignment) |
| Espaces en début/fin supprimés | `"  Rando  "` → `"Rando"` |
| Nom d'utilisateur | 3 à 30 caractères, lettres, chiffres, `_ . -` |
| Mot de passe | 8 à 128 caractères, au moins une lettre et un chiffre (128 max : un mot de passe géant coûterait cher à hacher) |
| Email | Format vérifié (`email-validator`) |
| Textes courts (noms, titres, lieux) | Longueur maximale, `<` `>` et caractères de contrôle interdits (pas de HTML injecté) |
| Textes longs (descriptions, messages) | 5 000 caractères max, caractères de contrôle interdits |
| URLs (avatar, photos…) | `http(s)://` uniquement : `javascript:alert(1)` est refusé |
| Nombres et listes | Bornes min/max (prix, quantités, places, nombre de questions…), identifiants ≥ 1 |
| Taille du corps | 1 Mo maximum (`413`) |

Une requête invalide reçoit `422` avec **toutes** les erreurs, sans renvoyer la valeur envoyée
(qui pourrait être un mot de passe) :

```json
{
  "detail": "Les données envoyées sont invalides.",
  "errors": [
    {"field": "username", "message": "Format invalide.", "type": "string_pattern_mismatch"},
    {"field": "email", "message": "Adresse email invalide.", "type": "value_error"},
    {"field": "password", "message": "Le mot de passe doit contenir au moins une lettre et un chiffre.", "type": "value_error"},
    {"field": "is_admin", "message": "Champ non autorisé.", "type": "extra_forbidden"}
  ]
}
```

Les injections SQL sont en plus impossibles : toutes les requêtes passent par l'ORM SQLAlchemy
(requêtes paramétrées).

---

## 4. Rate limiting

| Règle | Valeur par défaut | Clé |
| --- | --- | --- |
| Toute l'API | `RATE_LIMIT=100/hour` | l'utilisateur (jeton valide), sinon l'adresse IP |
| Connexion | `LOGIN_RATE_LIMIT=5/minute` | l'adresse IP (contre le brute force) |

Fenêtre glissante (`MovingWindowRateLimiter`). Chaque réponse indique `X-RateLimit-Limit`,
`X-RateLimit-Remaining` et `X-RateLimit-Reset`. Au-delà : `429` + `Retry-After`.

```bash
for i in 1 2 3 4 5 6; do
  curl -s -o /dev/null -w "%{http_code} " --cacert certs/cert.pem https://127.0.0.1:8443/api/v1/auth/login \
    -H "Content-Type: application/json" -d '{"email":"alice@example.com","password":"mauvais123"}'
done   # 401 401 401 401 401 429
```

Remarques :
* Le choix d'une bibliothèque : slowapi (le portage d'express-rate-limit le plus connu) ne voit pas
  les routes avec la version de FastAPI utilisée (0.165), qui encapsule les routeurs inclus. La limite ne s'appliquait donc
  jamais. Le middleware utilise directement `limits`, la bibliothèque sur laquelle slowapi est construit.
* Les compteurs sont en mémoire : avec plusieurs instances de l'API, il faut un stockage partagé
  (Redis). Le rate limiting applicatif ne suffit pas contre un vrai DDoS : il se complète par une
  protection réseau (reverse proxy, CDN, pare-feu).
* Les tests et la génération de la collection Postman désactivent la limite (`RATE_LIMIT_ENABLED=false`)
  car ils enchaînent des centaines de requêtes.

---

## 5. HTTPS

```bash
python -m scripts.gen_cert   # crée certs/cert.pem et certs/key.pem (valables 1 an)
python -m scripts.serve      # https://127.0.0.1:8443
```

* Certificat **auto-signé** RSA 2048 / SHA-256, valable pour `localhost`, `127.0.0.1` et `::1`.
  Équivalent OpenSSL :
  `openssl req -x509 -newkey rsa:2048 -nodes -keyout certs/key.pem -out certs/cert.pem -days 365 -subj "/CN=localhost"`
* Le dossier `certs/` est dans `.gitignore` : une clé privée ne doit jamais être publiée.
* Le navigateur affiche un avertissement : normal, le certificat n'est signé par aucune autorité.
  Dans Postman : *Settings → General → SSL certificate verification* sur OFF, ou ajouter `certs/cert.pem`
  dans *Settings → Certificates*.
* `FORCE_HTTPS=true` redirige `http://` vers `https://` (utile derrière un reverse proxy).
* L'en-tête HSTS (étape 1) impose ensuite HTTPS au navigateur.
* En production : un vrai certificat (Let's Encrypt), généralement posé sur le reverse proxy (Nginx, Caddy).

---

## 6. Gestion des erreurs

Toutes les erreurs ont le même format `{"detail": "..."}`, en français :

| Situation | Code | Ce que voit le client |
| --- | --- | --- |
| Jeton absent / invalide / expiré | 401 | Message précis (voir étape 2) |
| Données invalides | 422 | Liste des champs en erreur (voir étape 3) |
| Route inexistante | 404 | `Ressource introuvable.` |
| Contrainte de base de données violée | 409 | `Conflit avec des données existantes.` (pas de SQL) |
| Trop de requêtes | 429 | Limite atteinte et délai d'attente |
| Erreur inattendue | 500 | `Erreur interne du serveur.` + `error_id` |

Pour une erreur 500, la trace complète et la requête SQL éventuelle sont **écrites dans les journaux du
serveur**, jamais renvoyées au client. L'`error_id` permet de retrouver la trace correspondante. En
production, `/docs`, `/redoc` et `/openapi.json` sont désactivés pour ne pas exposer la structure de l'API.

---

## 7. Audit et mise à jour des paquets

```bash
pip install -r requirements.txt
pip-audit -r requirements.txt     # équivalent de npm audit
pip list --outdated               # équivalent de npm outdated
```

Résultat au 08/12/2026 : **No known vulnerabilities found**.

| Paquet | Avant | Après |
| --- | --- | --- |
| fastapi | 0.165.0 | 0.165.2 |
| uvicorn | 0.54.0 | 0.56.0 |
| SQLAlchemy | 2.1.9 | 2.1.10 |
| PyJWT | 2.15.0 | 2.15.1 |
| pytest | 9.1.1 | 9.2.0 |
| limits | — | 5.8.0 (nouveau, étape 4) |
| cryptography | — | 51.0.1 (nouveau, étape 5) |
| pip-audit | — | 2.10.1 (nouveau, étape 7) |

pydantic, email-validator, python-dotenv et httpx étaient déjà à la dernière version. Les versions sont
épinglées (`==`) pour que tout le monde installe exactement les versions auditées.
