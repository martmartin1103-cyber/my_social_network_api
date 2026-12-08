"""
Génère la documentation de l'API :
* docs/postman/My_Social_Networks_API.postman_collection.json — collection Postman v2.1, exécutable
  dans le Runner (les identifiants et jetons sont enregistrés automatiquement) avec une réponse
  réelle en exemple pour chaque requête ;
* docs/openapi.json — spécification OpenAPI ;
* docs/API.md — liste des endpoints (URL, authentification, code de succès, description).

Usage : python -m scripts.build_postman
"""
import json
import os
import re
import sys
import tempfile
from collections import OrderedDict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Base temporaire : la génération ne touche pas à la base locale
os.environ["DATABASE_URL"] = f"sqlite:///{Path(tempfile.mkdtemp()) / 'postman.db'}"
os.environ.setdefault("RATE_LIMIT_ENABLED", "false")  # le scénario dépasse 100 requêtes

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from scripts.scenario import STEPS, VAR_RE, expected_status, run  # noqa: E402

DOCS = ROOT / "docs"
COLLECTION_FILE = DOCS / "postman" / "My_Social_Networks_API.postman_collection.json"
SCHEMA = "https://schema.getpostman.com/json/collection/v2.1.0/collection.json"

FOLDER_DESCRIPTIONS = {
    "Système": "Vérification de l'état du service.",
    "Utilisateurs & Auth": "Inscription, connexion (jeton JWT), profil. **L'email d'un utilisateur est unique.**",
    "Groupes": "Groupes **public / privé / secret**, gérés par 1 ou plusieurs administrateurs. "
    "Paramètres : nom, description, icône, photo de couverture, publication et création d'événements par les membres. "
    "Un groupe secret est invisible (404) pour les non-membres ; le contenu d'un groupe privé est réservé aux membres.",
    "Événements": "Création en une étape (nom, description, dates, lieu, couverture, visibilité, organisateurs et "
    "participants). Un événement créé dans un groupe **invite automatiquement tous ses membres**. "
    "Un événement privé n'est visible que des invités. Un événement a 1 ou plusieurs organisateurs.",
    "Fils de discussion": "Un fil est lié à **1 groupe OU 1 événement** (jamais les deux). Il contient des messages "
    "écrits par les membres / participants, et chaque membre / participant peut commenter un message.",
    "Albums photo": "Un album est associé à 1 événement. Les photos sont postées et commentées par les participants.",
    "Sondages": "Créés par un organisateur ; 1 ou plusieurs questions ; plusieurs réponses possibles mais "
    "**1 seule choisie par question et par participant**.",
    "Billetterie": "Pour les événements **publics** avec billetterie : types de billets (nom, montant, quantité "
    "limitée) et achat **sans compte** (nom, prénom, adresse complète, date d'achat). 1 billet par personne extérieure.",
    "Shopping list": "Si elle est activée : chacun indique ce qu'il apporte (nom, quantité, heure d'arrivée). "
    "**Chaque chose est unique par événement.**",
    "Covoiturage": "Bonus. Si activé : trajets (lieu et heure de départ, prix, places, temps maximum d'écart) "
    "et réservation de places.",
    "Règles métier (erreurs attendues)": "Requêtes volontairement invalides illustrant les règles métier et les "
    "codes d'erreur.",
}

COLLECTION_DESCRIPTION = """# My Social Networks API — v2.1.0

API REST de réseau social : utilisateurs, groupes, événements, fils de discussion, albums photo,
sondages, billetterie, shopping list et covoiturage.

## Démarrage
1. Lancer l'API en HTTPS : `python -m scripts.serve` (base vide conseillée).
2. Vérifier la variable de collection `baseUrl` (par défaut `https://127.0.0.1:8443`).
   Certificat auto-signé : dans Postman, *Settings → General → SSL certificate verification* sur OFF
   (ou ajouter `certs/cert.pem` dans *Settings → Certificates → CA certificates*).
3. Exécuter la collection **dans l'ordre** avec le *Collection Runner* : les requêtes enregistrent
   automatiquement les identifiants (`group_id`, `event_id`…) et les jetons (`token_alice`…).

## Sécurité
* HTTPS, en-têtes de sécurité (équivalent Helmet) et CORS limité aux origines autorisées.
* Rate limiting : 100 requêtes / heure par utilisateur (ou par IP sans jeton), 5 connexions / minute
  par IP. Au-delà : `429` avec `Retry-After`. La collection tient en un lancement par heure.
* Entrées validées : champ inconnu, format ou longueur invalide → `422` avec la liste des erreurs.

## Authentification
`POST /api/v1/auth/login` renvoie un jeton JWT (valable 60 minutes) à envoyer dans l'en-tête
`Authorization: Bearer <jeton>`. Seules l'inscription, la connexion, la consultation des billets
d'un événement public et l'achat de billets sont accessibles sans jeton.

## Codes de retour
| Code | Signification |
| --- | --- |
| 200 | Succès (lecture, modification) |
| 201 | Ressource créée |
| 204 | Ressource supprimée (pas de contenu) |
| 400 | Règle métier non respectée (ex : billetterie non activée) |
| 401 | Jeton absent, invalide ou expiré |
| 403 | Action non autorisée pour cet utilisateur |
| 404 | Ressource introuvable (ou invisible : groupe secret, événement privé) |
| 409 | Conflit / doublon (email, vote, billet, article) |
| 413 | Corps de requête trop volumineux (> 1 Mo) |
| 422 | Données invalides (format, champ manquant ou inconnu, dates incohérentes) |
| 429 | Trop de requêtes (rate limiting) |
| 500 | Erreur interne (aucun détail technique renvoyé, seulement un `error_id`) |

Les erreurs ont la forme `{"detail": "message"}`. Les erreurs de validation (422) ajoutent la liste
`errors` : `[{"field": "password", "message": "...", "type": "..."}]`.
"""


def openapi_index() -> list[tuple[re.Pattern, str, str, dict]]:
    spec = app.openapi()
    index = []
    for path, ops in spec["paths"].items():
        pattern = re.compile("^" + re.sub(r"\{[^}]+\}", r"[^/]+", path) + "$")
        for method, op in ops.items():
            index.append((pattern, method.upper(), path, op))
    return index


def find_operation(index, method: str, concrete_path: str):
    path_only = concrete_path.split("?")[0]
    for pattern, m, template, op in index:
        if m == method and pattern.match(path_only):
            return template, op
    return None, {}


def raw_body(body) -> str:
    text = json.dumps(body, ensure_ascii=False, indent=2)
    return re.sub(r'"(\{\{\w+\}\})"', r"\1", text)  # "{{bob_id}}" -> {{bob_id}} (nombre)


def postman_url(path: str) -> dict:
    path_part, _, query = path.partition("?")
    url = {
        "raw": "{{baseUrl}}" + path,
        "host": ["{{baseUrl}}"],
        "path": [p for p in path_part.split("/") if p],
    }
    if query:
        url["query"] = [{"key": k, "value": v} for k, _, v in (q.partition("=") for q in query.split("&"))]
    return url


def js_accessor(path: str) -> str:
    return "json" + "".join(f"[{p}]" if p.isdigit() else f".{p}" for p in path.split("."))


def build_item(step, response, index) -> dict:
    concrete = str(response.request.url.path) + (f"?{response.request.url.query.decode()}" if response.request.url.query else "")
    template, op = find_operation(index, step.method, concrete)
    status = expected_status(step)

    lines = []
    if op.get("summary"):
        lines.append(f"**{op['summary']}**")
    if op.get("description"):
        lines.append(op["description"].strip())
    if step.description:
        lines.append(step.description)
    lines.append(f"`{step.method} {template or step.path}`")
    lines.append(
        f"Authentification : jeton de **{step.as_user.capitalize()}**" if step.as_user else "Authentification : aucune"
    )
    lines.append(f"Réponse attendue : **{status}**")

    request = {
        "method": step.method,
        "header": [],
        "url": postman_url(step.path),
        "description": "\n\n".join(lines),
        "auth": (
            {"type": "bearer", "bearer": [{"key": "token", "value": f"{{{{token_{step.as_user}}}}}", "type": "string"}]}
            if step.as_user
            else {"type": "noauth"}
        ),
    }
    if step.body is not None:
        request["header"].append({"key": "Content-Type", "value": "application/json"})
        request["body"] = {"mode": "raw", "raw": raw_body(step.body), "options": {"raw": {"language": "json"}}}

    if step.also_ok:
        codes = [status, *step.also_ok]
        script = [
            f'pm.test("Statut {" ou ".join(map(str, codes))}", function () {{',
            f"    pm.expect(pm.response.code).to.be.oneOf({codes});",
            "});",
        ]
        lines.append(f"(**{' / '.join(map(str, step.also_ok))}** accepté : le compte existe déjà, par exemple après `scripts.seed`.)")
        request["description"] = "\n\n".join(lines)
    else:
        script = [f'pm.test("Statut {status}", function () {{', f"    pm.response.to.have.status({status});", "});"]
    if step.save:
        if step.also_ok:
            script.append("if (pm.response.code < 300) {")
        script.append("const json = pm.response.json();")
        script += [f'pm.collectionVariables.set("{var}", {js_accessor(path)});' for var, path in step.save.items()]
        if step.also_ok:
            script.append("}")

    example_body = json.dumps(response.json(), ensure_ascii=False, indent=2) if response.content else ""
    example = {
        "name": f"{response.status_code} — {step.name}",
        "originalRequest": {k: v for k, v in request.items() if k not in ("description",)},
        "status": response.reason_phrase,
        "code": response.status_code,
        "_postman_previewlanguage": "json" if example_body else "text",
        "header": [{"key": "Content-Type", "value": "application/json"}] if example_body else [],
        "body": example_body,
    }
    return {
        "name": step.name,
        "event": [{"listen": "test", "script": {"type": "text/javascript", "exec": script}}],
        "request": request,
        "response": [example],
    }


def build_collection(results) -> dict:
    index = openapi_index()
    folders: "OrderedDict[str, list]" = OrderedDict()
    variables: list[str] = []
    for step, response in results:
        folders.setdefault(step.folder, []).append(build_item(step, response, index))
        for var in step.save:
            if var not in variables:
                variables.append(var)
    return {
        "info": {
            "name": "My Social Networks API",
            "description": COLLECTION_DESCRIPTION,
            "schema": SCHEMA,
            "version": app.version,
        },
        "variable": [{"key": "baseUrl", "value": "https://127.0.0.1:8443", "type": "string"}]
        + [{"key": v, "value": "", "type": "string"} for v in variables],
        "item": [
            {"name": name, "description": FOLDER_DESCRIPTIONS.get(name, ""), "item": items}
            for name, items in folders.items()
        ],
    }


def build_markdown() -> str:
    spec = app.openapi()
    by_tag: "OrderedDict[str, list]" = OrderedDict((t["name"], []) for t in spec.get("tags", []))
    for path, ops in spec["paths"].items():
        for method, op in ops.items():
            success = next((c for c in op["responses"] if c.startswith("2")), "200")
            auth = "🔒" if op.get("security") else "—"
            tag = (op.get("tags") or ["Autres"])[0]
            by_tag.setdefault(tag, []).append((path, method.upper(), auth, success, op.get("summary", "")))

    out = [
        "# Documentation des endpoints — My Social Networks API v2.1.0",
        "",
        "> Fichier généré par `python -m scripts.build_postman` à partir du code (OpenAPI).",
        "> Documentation interactive : `https://127.0.0.1:8443/docs` (Swagger) ou `/redoc`.",
        "> Exemples de requêtes et de réponses : collection Postman `docs/postman/`.",
        "",
        "Base URL : `https://127.0.0.1:8443` — 🔒 = en-tête `Authorization: Bearer <jeton>` requis.",
        "",
        "## Codes de retour" + COLLECTION_DESCRIPTION.split("## Codes de retour", 1)[1],
    ]
    descriptions = {t["name"]: t.get("description", "") for t in spec.get("tags", [])}
    for tag, rows in by_tag.items():
        if not rows:
            continue
        out += ["", f"## {tag}", "", descriptions.get(tag, ""), ""]
        out += ["| Méthode | URL | Auth | Succès | Description |", "| --- | --- | :-: | :-: | --- |"]
        out += [f"| `{m}` | `{p}` | {a} | {s} | {d} |" for p, m, a, s, d in rows]
    count = sum(len(r) for r in by_tag.values())
    out += ["", f"_{count} endpoints._", ""]
    return "\n".join(out)


def main() -> None:
    with TestClient(app) as client:
        results = run(client)
    collection = build_collection(results)
    COLLECTION_FILE.parent.mkdir(parents=True, exist_ok=True)
    COLLECTION_FILE.write_text(json.dumps(collection, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (DOCS / "openapi.json").write_text(json.dumps(app.openapi(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (DOCS / "API.md").write_text(build_markdown(), encoding="utf-8")
    print(f"{len(results)} requêtes -> {COLLECTION_FILE.relative_to(ROOT)}")
    print("docs/openapi.json et docs/API.md mis à jour")


if __name__ == "__main__":
    main()
