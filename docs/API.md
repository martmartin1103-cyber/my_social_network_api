# Documentation des endpoints — My Social Networks API v2.1.0

> Fichier généré par `python -m scripts.build_postman` à partir du code (OpenAPI).
> Documentation interactive : `https://127.0.0.1:8443/docs` (Swagger) ou `/redoc`.
> Exemples de requêtes et de réponses : collection Postman `docs/postman/`.

Base URL : `https://127.0.0.1:8443` — 🔒 = en-tête `Authorization: Bearer <jeton>` requis.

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


## Système

État de l'API.

| Méthode | URL | Auth | Succès | Description |
| --- | --- | :-: | :-: | --- |
| `GET` | `/api/health` | — | 200 | Vérifier que l'API répond |

## Auth

Connexion et jeton JWT (en-tête `Authorization: Bearer <jeton>`).

| Méthode | URL | Auth | Succès | Description |
| --- | --- | :-: | :-: | --- |
| `POST` | `/api/v1/auth/login` | — | 200 | Se connecter et obtenir un jeton |
| `GET` | `/api/v1/auth/me` | 🔒 | 200 | Profil de l'utilisateur connecté |

## Users

Utilisateurs (email unique).

| Méthode | URL | Auth | Succès | Description |
| --- | --- | :-: | :-: | --- |
| `POST` | `/api/v1/users` | — | 201 | Créer un compte |
| `GET` | `/api/v1/users` | 🔒 | 200 | Rechercher des utilisateurs |
| `GET` | `/api/v1/users/{user_id}` | 🔒 | 200 | Détail d'un utilisateur |
| `PUT` | `/api/v1/users/{user_id}` | 🔒 | 200 | Modifier son profil |
| `DELETE` | `/api/v1/users/{user_id}` | 🔒 | 204 | Supprimer son compte |
| `GET` | `/api/v1/users/{user_id}/groups` | 🔒 | 200 | Groupes d'un utilisateur |
| `GET` | `/api/v1/users/{user_id}/events` | 🔒 | 200 | Événements d'un utilisateur |

## Groups

Groupes public / privé / secret, membres et administrateurs.

| Méthode | URL | Auth | Succès | Description |
| --- | --- | :-: | :-: | --- |
| `POST` | `/api/v1/groups` | 🔒 | 201 | Créer un groupe |
| `GET` | `/api/v1/groups` | 🔒 | 200 | Rechercher des groupes |
| `GET` | `/api/v1/groups/{group_id}` | 🔒 | 200 | Détail d'un groupe |
| `PUT` | `/api/v1/groups/{group_id}` | 🔒 | 200 | Modifier un groupe (admin) |
| `DELETE` | `/api/v1/groups/{group_id}` | 🔒 | 204 | Supprimer un groupe (admin) |
| `GET` | `/api/v1/groups/{group_id}/members` | 🔒 | 200 | Lister les membres |
| `POST` | `/api/v1/groups/{group_id}/members` | 🔒 | 201 | Ajouter un membre / rejoindre un groupe public |
| `PATCH` | `/api/v1/groups/{group_id}/members/{user_id}` | 🔒 | 200 | Changer le rôle d'un membre |
| `DELETE` | `/api/v1/groups/{group_id}/members/{user_id}` | 🔒 | 204 | Retirer un membre / quitter le groupe |

## Events

Événements, organisateurs, participants, invitations et partage.

| Méthode | URL | Auth | Succès | Description |
| --- | --- | :-: | :-: | --- |
| `POST` | `/api/v1/events` | 🔒 | 201 | Créer un événement |
| `GET` | `/api/v1/events` | 🔒 | 200 | Rechercher des événements |
| `POST` | `/api/v1/groups/{group_id}/events` | 🔒 | 201 | Créer un événement dans un groupe (invite tous les membres) |
| `GET` | `/api/v1/groups/{group_id}/events` | 🔒 | 200 | Événements d'un groupe |
| `GET` | `/api/v1/events/{event_id}` | 🔒 | 200 | Détail d'un événement |
| `PUT` | `/api/v1/events/{event_id}` | 🔒 | 200 | Modifier un événement (organisateur) |
| `DELETE` | `/api/v1/events/{event_id}` | 🔒 | 204 | Supprimer un événement |
| `GET` | `/api/v1/events/{event_id}/share` | 🔒 | 200 | Liens de partage (réseaux sociaux) |
| `GET` | `/api/v1/events/{event_id}/participants` | 🔒 | 200 | Lister organisateurs et participants |
| `POST` | `/api/v1/events/{event_id}/participants` | 🔒 | 201 | Inviter un participant / ajouter un organisateur / s'inscrire |
| `PATCH` | `/api/v1/events/{event_id}/participants/{user_id}` | 🔒 | 200 | Répondre à une invitation / changer un rôle |
| `DELETE` | `/api/v1/events/{event_id}/participants/{user_id}` | 🔒 | 204 | Retirer un participant / se désinscrire |

## Threads

Fils de discussion d'un groupe OU d'un événement, messages, commentaires.

| Méthode | URL | Auth | Succès | Description |
| --- | --- | :-: | :-: | --- |
| `POST` | `/api/v1/threads` | 🔒 | 201 | Créer un fil |
| `GET` | `/api/v1/groups/{group_id}/threads` | 🔒 | 200 | Fils d'un groupe |
| `GET` | `/api/v1/events/{event_id}/threads` | 🔒 | 200 | Fils d'un événement |
| `GET` | `/api/v1/threads/{thread_id}` | 🔒 | 200 | Détail d'un fil |
| `PUT` | `/api/v1/threads/{thread_id}` | 🔒 | 200 | Renommer un fil |
| `DELETE` | `/api/v1/threads/{thread_id}` | 🔒 | 204 | Supprimer un fil |
| `GET` | `/api/v1/threads/{thread_id}/messages` | 🔒 | 200 | Messages d'un fil |
| `POST` | `/api/v1/threads/{thread_id}/messages` | 🔒 | 201 | Poster un message |
| `GET` | `/api/v1/messages/{message_id}` | 🔒 | 200 | Détail d'un message |
| `PUT` | `/api/v1/messages/{message_id}` | 🔒 | 200 | Modifier son message |
| `DELETE` | `/api/v1/messages/{message_id}` | 🔒 | 204 | Supprimer un message |
| `GET` | `/api/v1/messages/{message_id}/comments` | 🔒 | 200 | Commentaires d'un message |
| `POST` | `/api/v1/messages/{message_id}/comments` | 🔒 | 201 | Commenter un message |
| `PUT` | `/api/v1/messages/{message_id}/comments/{comment_id}` | 🔒 | 200 | Modifier son commentaire |
| `DELETE` | `/api/v1/messages/{message_id}/comments/{comment_id}` | 🔒 | 204 | Supprimer un commentaire |

## Photo albums

Albums photo d'un événement, photos et commentaires.

| Méthode | URL | Auth | Succès | Description |
| --- | --- | :-: | :-: | --- |
| `POST` | `/api/v1/events/{event_id}/albums` | 🔒 | 201 | Créer un album |
| `GET` | `/api/v1/events/{event_id}/albums` | 🔒 | 200 | Albums d'un événement |
| `GET` | `/api/v1/albums/{album_id}` | 🔒 | 200 | Détail d'un album |
| `PUT` | `/api/v1/albums/{album_id}` | 🔒 | 200 | Modifier un album |
| `DELETE` | `/api/v1/albums/{album_id}` | 🔒 | 204 | Supprimer un album |
| `POST` | `/api/v1/albums/{album_id}/photos` | 🔒 | 201 | Poster une photo (participant) |
| `GET` | `/api/v1/albums/{album_id}/photos` | 🔒 | 200 | Photos d'un album |
| `GET` | `/api/v1/photos/{photo_id}` | 🔒 | 200 | Détail d'une photo |
| `PUT` | `/api/v1/photos/{photo_id}` | 🔒 | 200 | Modifier la légende |
| `DELETE` | `/api/v1/photos/{photo_id}` | 🔒 | 204 | Supprimer une photo |
| `GET` | `/api/v1/photos/{photo_id}/comments` | 🔒 | 200 | Commentaires d'une photo |
| `POST` | `/api/v1/photos/{photo_id}/comments` | 🔒 | 201 | Commenter une photo (participant) |
| `PUT` | `/api/v1/photos/{photo_id}/comments/{comment_id}` | 🔒 | 200 | Modifier son commentaire |
| `DELETE` | `/api/v1/photos/{photo_id}/comments/{comment_id}` | 🔒 | 204 | Supprimer un commentaire |

## Polls

Sondages : 1 réponse par question et par participant.

| Méthode | URL | Auth | Succès | Description |
| --- | --- | :-: | :-: | --- |
| `POST` | `/api/v1/events/{event_id}/polls` | 🔒 | 201 | Créer un sondage (organisateur) |
| `GET` | `/api/v1/events/{event_id}/polls` | 🔒 | 200 | Sondages d'un événement |
| `GET` | `/api/v1/polls/{poll_id}` | 🔒 | 200 | Détail d'un sondage |
| `PUT` | `/api/v1/polls/{poll_id}` | 🔒 | 200 | Modifier un sondage (organisateur) |
| `DELETE` | `/api/v1/polls/{poll_id}` | 🔒 | 204 | Supprimer un sondage |
| `POST` | `/api/v1/polls/{poll_id}/questions` | 🔒 | 201 | Ajouter une question |
| `DELETE` | `/api/v1/polls/{poll_id}/questions/{question_id}` | 🔒 | 204 | Supprimer une question |
| `POST` | `/api/v1/polls/{poll_id}/votes` | 🔒 | 201 | Répondre au sondage (participant) |
| `PUT` | `/api/v1/polls/{poll_id}/votes` | 🔒 | 200 | Modifier ses réponses |
| `GET` | `/api/v1/polls/{poll_id}/votes/me` | 🔒 | 200 | Mes réponses |
| `DELETE` | `/api/v1/polls/{poll_id}/votes/me` | 🔒 | 204 | Retirer mes réponses |
| `GET` | `/api/v1/polls/{poll_id}/results` | 🔒 | 200 | Résultats du sondage |

## Ticketing

Billetterie des événements publics.

| Méthode | URL | Auth | Succès | Description |
| --- | --- | :-: | :-: | --- |
| `POST` | `/api/v1/events/{event_id}/ticket-types` | 🔒 | 201 | Créer un type de billet (organisateur) |
| `GET` | `/api/v1/events/{event_id}/ticket-types` | — | 200 | Types de billets disponibles (public) |
| `GET` | `/api/v1/ticket-types/{ticket_type_id}` | — | 200 | Détail d'un type de billet |
| `PUT` | `/api/v1/ticket-types/{ticket_type_id}` | 🔒 | 200 | Modifier un type de billet |
| `DELETE` | `/api/v1/ticket-types/{ticket_type_id}` | 🔒 | 204 | Supprimer un type de billet |
| `POST` | `/api/v1/events/{event_id}/tickets` | — | 201 | Acheter un billet (sans compte) |
| `GET` | `/api/v1/events/{event_id}/tickets` | 🔒 | 200 | Billets vendus (organisateur) |
| `GET` | `/api/v1/tickets/{ticket_id}` | 🔒 | 200 | Détail d'un billet (organisateur) |
| `PUT` | `/api/v1/tickets/{ticket_id}` | 🔒 | 200 | Corriger les données d'un acheteur |
| `DELETE` | `/api/v1/tickets/{ticket_id}` | 🔒 | 204 | Annuler un billet |

## Shopping list

Ce que chaque participant apporte (unique par événement).

| Méthode | URL | Auth | Succès | Description |
| --- | --- | :-: | :-: | --- |
| `GET` | `/api/v1/events/{event_id}/shopping-items` | 🔒 | 200 | Shopping list d'un événement |
| `POST` | `/api/v1/events/{event_id}/shopping-items` | 🔒 | 201 | Indiquer ce que j'apporte |
| `GET` | `/api/v1/shopping-items/{item_id}` | 🔒 | 200 | Détail d'un article |
| `PUT` | `/api/v1/shopping-items/{item_id}` | 🔒 | 200 | Modifier un article |
| `DELETE` | `/api/v1/shopping-items/{item_id}` | 🔒 | 204 | Supprimer un article |

## Carpooling

Covoiturage (bonus).

| Méthode | URL | Auth | Succès | Description |
| --- | --- | :-: | :-: | --- |
| `GET` | `/api/v1/events/{event_id}/carpools` | 🔒 | 200 | Trajets proposés |
| `POST` | `/api/v1/events/{event_id}/carpools` | 🔒 | 201 | Proposer un trajet |
| `GET` | `/api/v1/carpools/{carpool_id}` | 🔒 | 200 | Détail d'un trajet |
| `PUT` | `/api/v1/carpools/{carpool_id}` | 🔒 | 200 | Modifier un trajet (conducteur) |
| `DELETE` | `/api/v1/carpools/{carpool_id}` | 🔒 | 204 | Supprimer un trajet |
| `POST` | `/api/v1/carpools/{carpool_id}/bookings` | 🔒 | 201 | Réserver une place |
| `DELETE` | `/api/v1/carpools/{carpool_id}/bookings/{user_id}` | 🔒 | 204 | Annuler une réservation |

_94 endpoints._
