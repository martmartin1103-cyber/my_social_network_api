# Format de `explainer.json` et du scénario

Exemple complet : `examples/my_social_network_api.explainer.json`.

## Scénario (entrée de `capture.py`)

Liste JSON d'étapes, exécutées dans l'ordre :

```json
[
  {"name": "Se connecter (Alice)", "method": "POST", "path": "/api/v1/auth/login",
   "body": {"email": "alice@example.com", "password": "motdepasse123"},
   "save": {"token_alice": "access_token", "alice_id": "user_id"}},
  {"name": "Créer un groupe", "method": "POST", "path": "/api/v1/groups", "as_user": "alice",
   "body": {"name": "Randonneurs"}, "save": {"group_id": "id"}},
  {"name": "401 — Requête sans jeton", "method": "GET", "path": "/api/v1/users", "expect": 401}
]
```

| Champ | Rôle |
|---|---|
| `name` | identifiant unique, réutilisé dans `explainer.json` |
| `method`, `path` | `{{variable}}` autorisé dans `path` et `body` |
| `as_user` | acteur dont le jeton (variable `token_<acteur>`) est envoyé en `Authorization: Bearer` |
| `save` | variable → chemin dans la réponse (`questions.0.id`) |
| `expect` | code attendu ; par défaut 201 pour POST (200 pour `/login`), 204 pour DELETE, 200 sinon |
| `also_ok` | autres codes acceptés (ex. `[409]` si le compte existe déjà) |

Une liste Python d'objets ayant ces attributs fonctionne aussi (`--python module:ATTR`).

## `explainer.json`

```text
meta     title (2-4 mots), h1, lead (2-3 phrases : le fil conducteur et quoi cliquer),
         search (2-4 phrases neutres décrivant la page), app_name, lang, note (optionnel)
theme    ground, accent, accent2, support : couleurs hex prises dans l'univers du cas d'usage
actors   { clé: {name, full, color} }  — la clé est celle de as_user ; un acteur sans compte a sa clé aussi
stations [ 4 à 12 étapes ]
layers   [ couches dans l'ordre réel d'exécution ]
cases    [ 1 succès puis les erreurs ]
token    (optionnel) {capture, path, lead, notes:{header,payload,signature}}
tech     [ {name, role, where, analogy} ]
quiz     [ 5 à 8 × {q, options[], answer (index), explain} ]
run      [ 3 × {title, text, code?} ]
```

### Étape (`stations[]`)

| Champ | Règle |
|---|---|
| `id`, `short` | `short` ≤ 14 caractères, affiché sur la carte |
| `title` | phrase d'action au présent, du point de vue métier |
| `actor` | clé d'`actors` |
| `story` | 1 à 3 phrases : qui fait quoi et la règle métier visible ; peut citer `{{Capture|champ}}` |
| `screen` | blocs (voir ci-dessous) qui montrent le résultat de l'étape |
| `requests` | 1 à 3 noms de capture, dans l'ordre |
| `code` | 1 ou 2 × `{file, from, to, append?, lang?}` ; `from`/`to` = texte présent dans la première et la dernière ligne ; 25 lignes max |
| `concept` | `{title, text}` : une seule notion, 2 à 3 phrases, du concret de l'étape vers le général |
| `tables` | tables ou collections touchées |

### Blocs d'écran (`screen[]`)

Toutes les chaînes acceptent `{{Nom de capture|chemin}}` (remplacé par la vraie valeur à la construction).

| `type` | Champs |
|---|---|
| `card` | `title`, `subtitle`, `text`, `cover` (bandeau coloré), `chips` (texte ou `{text, tone: ok\|wait\|bad}`), `rows` (`{actor?, text, sub?, value?, chip?}`) |
| `bubble` | `actor`, `text`, `reply` (décalé, pour un commentaire) |
| `bars` | `title`, `items` (`{label, value}`) : résultats, répartition |
| `buttons` | `items` (`{text, on}`) : le choix fait par l'utilisateur |
| `ticket` | `lines` (3 lignes : en-tête, titre, détail), `stub` (prix, code…) |
| `note` | `text` : une précision en petit |

### Couches et cas

- `layers[]` = `{name, where (fichiers), role (une ligne, avec les codes d'erreur qu'elle produit)}`. Ordre exact du framework (FastAPI : routage → dépendances → validation du corps → code de la route → ORM → base).
- `cases[]` = `{capture, label, stop (index de la couche qui refuse), why (la raison, avec le nom de la fonction)}`. Le premier cas est un succès (pas de `stop`).

## Règles de rédaction

- Tutoiement ou vouvoiement selon l'utilisateur ; phrases courtes ; pas de jargon sans l'expliquer une fois.
- Une notion par étape, sans répétition d'une étape à l'autre. Ordre conseillé : authentification → REST et ressources → logique métier et transaction → droits (403) → validation (422) → unicité (409) → requêtes ORM → champs calculés / modèles de réponse → dépendances réutilisables → routes publiques.
- Le quiz pose des situations (« Bob fait X, que répond l'API ? »), jamais des définitions ; chaque explication cite la fonction responsable.
- `tech.analogy` reste dans l'univers du cas d'usage.
