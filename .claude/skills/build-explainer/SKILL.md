---
name: build-explainer
description: Produit une interface graphique standardisée pour comprendre un build généré par IA (API, backend, appli web) : un parcours métier concret en étapes, où chaque étape montre l'écran de l'utilisateur, la vraie requête HTTP, la vraie réponse, le code réel concerné et la notion à retenir, plus le trajet d'une requête couche par couche, les cas d'erreur, les technos, un quiz et comment relancer. À utiliser après un build complet, ou quand l'utilisateur dit « je ne comprends pas ce que l'IA a fait », « explique-moi mon projet / mon TP », « fais-moi une interface pour comprendre », « onboarding sur ce code ».
---

# build-explainer : comprendre un build par un parcours métier

Objectif : que la personne qui reçoit un projet construit par une IA comprenne **ce qu'il fait, comment, et avec quelles technos**, à partir d'un cas d'usage métier concret qui lui parle, et **uniquement avec du vrai** : vraies requêtes, vraies réponses, vrai code.

Le format de sortie est toujours le même (c'est le standard) :

| Section | Contenu | Source de vérité |
|---|---|---|
| 1. Le parcours | 4 à 12 étapes métier sur une carte cliquable | `stations` |
| 1a. Écran | ce que voit l'utilisateur (téléphone simulé) | blocs `screen` qui citent les réponses capturées |
| 1b. Échanges | requête et réponse HTTP réelles | `captures.json` (exécution réelle) |
| 1c. Code | 1 ou 2 extraits de 25 lignes max | lus dans le dépôt par marqueurs |
| 1d. Notion | un concept expliqué en 2 à 3 phrases + données touchées | `concept`, `tables` |
| 2. Trajet d'une requête | couches traversées ; chaque erreur montre la couche qui refuse | `layers`, `cases` |
| 3. Jeton (optionnel) | le jeton d'authentification décodé | `token` |
| 4. Technos | rôle, emplacement dans le projet, image | `tech` |
| 5. Quiz | 5 à 8 situations tirées du code | `quiz` |
| 6. Le refaire | lancer, rejouer, provoquer les erreurs, tester | `run` |

Fichiers du skill :
- `scripts/capture.py` : rejoue un scénario et enregistre les échanges réels (`captures.json`).
- `scripts/build_page.py` : assemble `explainer.json` + captures + code du dépôt en une page HTML autonome ; refuse toute référence introuvable.
- `scripts/check_page.js` : contrôle Playwright (erreurs JS, débordement à 1280 et 400 px, chaque étape et chaque cas).
- `assets/template.html` : le gabarit de page (ne pas le réécrire, le paramétrer).
- `references/explainer-schema.md` : format exact de `explainer.json` et du scénario, règles de rédaction.
- `examples/my_social_network_api.explainer.json` : exemple complet (API FastAPI de réseau social).

## Déroulé

### 1. Comprendre le build (lecture seule)
Inventorie : langage et framework, point d'entrée, routes et endpoints, modèles de données, règles métier (validateurs, contrôles de droits, contraintes d'unicité), authentification, tests existants, scénario ou collection existants (pytest, Postman, scripts de seed). Lance les tests une fois et note le résultat exact.

Si le projet est gros (plus de ~40 fichiers source), répartis la lecture entre sous-agents (`Explore`) par zone (routes, modèles, sécurité, tests) et demande à chacun une liste de règles métier avec `fichier:ligne`.

### 2. Choisir le cas d'usage métier
Un fil conducteur unique avec 2 à 4 personnages nommés et un objectif concret (organiser une sortie, passer une commande, traiter un dossier…). Il doit :
- couvrir **toutes** les fonctionnalités majeures, chacune dans une étape ;
- suivre l'ordre naturel du métier, de la connexion au résultat final ;
- inclure au moins un acteur sans compte si l'API a des routes publiques.

Si le projet contient déjà un scénario (ex. `scripts/scenario.py`), réutilise ses données et ses noms d'étapes. Si le domaine est ambigu ou si plusieurs publics sont possibles, propose deux fils conducteurs en une phrase chacun et demande lequel ; sinon, choisis.

### 3. Capturer les échanges réels
Écris le scénario (format JSON dans `references/explainer-schema.md`) ou réutilise une liste Python existante, avec des cas d'erreur volontaires (401, 403, 404, 409, 422…) nommés « 4xx — description ». Puis, sur une base **jetable** :

```bash
python .claude/skills/build-explainer/scripts/capture.py --app app.main:app \
  --python scripts.scenario:STEPS --env DATABASE_URL=sqlite:////tmp/explainer.db \
  --out /tmp/captures.json
```

(`--base-url http://127.0.0.1:8000` pour une API déjà lancée ; `--scenario steps.json` pour un scénario JSON.) Ne jamais pointer une base ou une URL de production : le scénario écrit des données. Tout code inattendu arrête la capture : corrige le scénario, pas les attentes. Si l'appli ne peut vraiment pas être exécutée, dis-le et arrête-toi plutôt que d'inventer des réponses.

### 4. Rédiger `explainer.json`
Suis `references/explainer-schema.md`. Points non négociables :
- une étape référence ses requêtes **par nom de capture** ; l'écran cite les réponses avec `{{Nom de l'étape|chemin.champ}}`, jamais de valeur recopiée à la main ;
- le code est désigné par fichier + marqueurs `from` / `to`, jamais collé ;
- chaque concept est formulé pour un débutant : ce que c'est, pourquoi ici, et ce qui se passerait sans ;
- les couches (`layers`) suivent l'ordre réel d'exécution du framework, et le `stop` de chaque cas d'erreur désigne la couche qui refuse vraiment (vérifie dans le code) ;
- le premier cas est un succès qui traverse tout.

### 5. Construire et vérifier
```bash
python .claude/skills/build-explainer/scripts/build_page.py --explainer <explainer.json> \
  --captures /tmp/captures.json --root . --out <dossier>/index.html
node .claude/skills/build-explainer/scripts/check_page.js <dossier>/index.html <dossier>
```
Corrige jusqu'à 0 erreur. Regarde une fois la capture d'écran à 1280 px (`explainer_1280.png`).

### 6. Livrer
- Si un outil de publication d'artefacts est disponible (ex. `mcp__claude-artifacts__publish_files`), publie `index.html` (titre = `meta.title`) et donne le lien.
- Sinon, laisse `index.html` dans le dossier de travail et indique son chemin complet.
- Garde `explainer.json` à côté (ex. `docs/explainer/`) pour pouvoir régénérer la page après chaque build ; ne commit que si l'utilisateur le demande.
- Termine par 3 lignes : le fil conducteur choisi, ce qui a été réellement exécuté (nombre d'étapes, tests verts ou non), et la suite conseillée (rejouer le parcours dans Swagger/Postman).

## Règles
- **Rien d'inventé.** Pas de réponse, de chiffre ou de code qui ne vienne pas de l'exécution ou du dépôt. Les éléments purement illustratifs de l'écran (date affichée, libellé de bouton) restent sobres et cohérents avec les données.
- Langue de la page = langue de l'utilisateur.
- Pas de secrets réels dans la page : les jetons montrés doivent venir d'une base jetable et d'une clé de développement.
- Ne modifie pas le code du projet pour le besoin de l'explication.
