# my_social_network_api

TP sur la refonte des API d'un réseau social (type Facebook) visant à améliorer la réactivité, la fiabilité et les performances des services. Cette API REST couvre la gestion des utilisateurs, groupes, événements, interactions sociales (discussions, albums photo, sondages) ainsi que les modules de billetterie, shopping list et covoiturage.

## 📚 Documentation

| Support | Emplacement |
| --- | --- |
| **Documentation Postman publiée** | <https://www.postman.com/martmartin1103-cyber-2264768/martin-s-workspace/documentation/24w3lk4/my-social-networks-api> |
| Collection Postman (132 requêtes avec exemples de réponses) | [`docs/postman/My_Social_Networks_API.postman_collection.json`](docs/postman/My_Social_Networks_API.postman_collection.json) |
| Liste des endpoints (URL, authentification, codes) | [`docs/API.md`](docs/API.md) |
| Spécification OpenAPI | [`docs/openapi.json`](docs/openapi.json) |
| Documentation interactive (API lancée) | Swagger : <http://127.0.0.1:8000/docs> · ReDoc : <http://127.0.0.1:8000/redoc> |
| Backlog et suivi | [`docs/BACKLOG.md`](docs/BACKLOG.md) |

## 🚀 Démarrage rapide

**Windows** : double-cliquer sur **`start.bat`**.
**macOS / Linux** : lancer `./start.sh` dans un terminal.

Le script installe tout, charge des données de démo, démarre l'API et ouvre <http://127.0.0.1:8000/docs>.
Seul prérequis : [Python 3.11 ou plus récent](https://www.python.org/downloads/). Sous Windows, cocher **« Add python.exe to PATH »** pendant l'installation.

**Sans rien installer** : sur GitHub, bouton **Code → Codespaces → Create codespace on main**. L'API démarre toute seule et la page `/docs` s'ouvre dans le navigateur.

Comptes de démo (mot de passe `motdepasse123`) : `alice@example.com`, `bob@example.com`, `carol@example.com`.

### Tester dans le navigateur (Swagger)
1. Ouvrir <http://127.0.0.1:8000/docs>.
2. `POST /api/v1/auth/login` → **Try it out** → `{"email": "alice@example.com", "password": "motdepasse123"}` → **Execute**.
3. Copier `access_token`, cliquer sur **Authorize** 🔓 en haut de la page, coller le jeton, valider.
4. Toutes les routes sont maintenant testables avec **Try it out**.

### Dépannage
| Problème | Solution |
| --- | --- |
| `python` n'est pas reconnu | Installer Python en cochant « Add python.exe to PATH », puis rouvrir le terminal |
| `Address already in use` / port 8000 occupé | Fermer l'autre fenêtre de l'API, ou lancer `python -m uvicorn app.main:app --port 8001` |
| `start.bat` : *Could not open requirements file* | `start.bat` a été lancé seul (par ex. double-clic **dans** le ZIP) : clic droit sur le ZIP → **Extraire tout…**, puis lancer `start.bat` dans le dossier extrait |
| Postman : *Could not send request* | L'API doit être lancée sur votre machine. Avec Postman **dans le navigateur**, installer le *Postman Desktop Agent* (ou utiliser l'application Postman Desktop) : le site web ne peut pas joindre `127.0.0.1` |
| Postman : erreurs 401 | Lancer la collection **en entier et dans l'ordre** (Run collection) : les connexions enregistrent les jetons |
| Postman : erreurs 409 au 2ᵉ lancement | La collection crée des comptes : repartir d'une base vide (`python -m scripts.seed --reset` puis relancer l'API, ou supprimer `social_network.db`) |
| Erreur de base de données après une mise à jour | Supprimer `social_network.db` puis relancer |

## Fonctionnalités principales
* **Utilisateurs** : gestion complète (CRUDS) avec unicité de l'email, authentification par jeton JWT.
* **Groupes** : groupes publics, privés ou secrets ; 1 ou plusieurs administrateurs ; autorisation (ou non) des membres à publier et à créer des événements.
* **Événements** : création guidée, 1 ou plusieurs organisateurs, participants et invitations, visibilité publique / privée, **invitation automatique de tous les membres** d'un groupe, liens de partage sur les réseaux sociaux (groupes publics).
* **Fils de discussion** : liés **soit** à un groupe, **soit** à un événement ; messages et commentaires.
* **Albums photo** : associés à un événement, photos postées et commentées par les participants.
* **Sondages** : créés par les organisateurs, plusieurs questions, **1 seule réponse par participant et par question**, résultats.
* **Billetterie** : types de billets en quantité limitée pour les événements publics, achat sans compte, **1 billet max par personne extérieure**.
* **Shopping list** : ce que chacun apporte (nom, quantité, heure d'arrivée), **unique par événement**.
* **Covoiturage (bonus)** : trajets avec lieu et heure de départ, prix, places et temps maximum d'écart ; réservation de places.

## Stack technique
* **Langage / Framework** : Python 3.11+ / [FastAPI](https://fastapi.tiangolo.com/)
* **Base de données** : SQLite (par défaut) via l'ORM SQLAlchemy 2 — toute base SQL compatible via `DATABASE_URL`
* **Validation** : Pydantic 2
* **Sécurité** : JWT (PyJWT), mots de passe hachés en PBKDF2-SHA256 avec sel
* **Tests** : pytest
* **Documentation** : Postman, OpenAPI (Swagger / ReDoc)

## Installation et lancement
1. Cloner le dépôt :
   ```bash
   git clone https://github.com/martmartin1103-cyber/my_social_network_api
   cd my_social_network_api
   ```
2. Créer un environnement virtuel et installer les dépendances :
   ```bash
   python -m venv .venv
   source .venv/bin/activate   # Windows : .venv\Scripts\activate
   pip install -r requirements.txt
   ```
3. (Optionnel) Configurer l'application dans un fichier `.env` :
   ```dotenv
   DATABASE_URL=sqlite:///./social_network.db
   SECRET_KEY=une-cle-secrete-longue-et-aleatoire
   ACCESS_TOKEN_EXPIRE_MINUTES=1440
   PUBLIC_BASE_URL=https://mysocialnetwork.example.com
   ```
4. Lancer l'API :
   ```bash
   uvicorn app.main:app --reload
   ```
   L'API répond sur <http://127.0.0.1:8000> ; la documentation interactive est sur `/docs`.
5. (Optionnel) Charger les données de démonstration :
   ```bash
   python -m scripts.seed --reset
   ```
   Comptes créés (mot de passe `motdepasse123`) : `alice@example.com`, `bob@example.com`, `carol@example.com`.

> ⚠️ Les tables sont créées au démarrage. Si vous aviez une base issue d'une version précédente, supprimez `social_network.db` (le schéma a changé).

## Utilisation rapide
```bash
# 1. Créer un compte
curl -X POST http://127.0.0.1:8000/api/v1/users -H "Content-Type: application/json" \
  -d '{"username":"alice","email":"alice@example.com","password":"motdepasse123"}'

# 2. Se connecter et récupérer le jeton
curl -X POST http://127.0.0.1:8000/api/v1/auth/login -H "Content-Type: application/json" \
  -d '{"email":"alice@example.com","password":"motdepasse123"}'

# 3. Appeler une route protégée
curl http://127.0.0.1:8000/api/v1/auth/me -H "Authorization: Bearer <jeton>"
```

## Tests
```bash
pytest
```
39 tests : règles métier de chaque module, plus l'exécution du scénario complet de la collection Postman.

## Collection Postman
La collection est **générée à partir du code** par un scénario de démonstration exécuté contre l'API : chaque requête contient une description, son URL, son corps et un exemple de réponse réelle.

```bash
python -m scripts.build_postman   # régénère docs/postman, docs/openapi.json et docs/API.md
```

### Importer et exécuter
1. Postman → **Import** → `docs/postman/My_Social_Networks_API.postman_collection.json`.
2. Lancer l'API sur une base vide (`python -m scripts.seed --reset` n'est pas nécessaire ici).
3. **Run collection** : les 132 requêtes s'exécutent dans l'ordre. Les identifiants et jetons sont enregistrés automatiquement dans les variables de collection.

### Publier la documentation Postman
1. Dans Postman, ouvrir la collection → **⋯** → **View documentation**.
2. Cliquer sur **Publish** et valider les options de publication.
3. Copier l'URL publique (`https://documenter.getpostman.com/view/...`) dans le tableau **Documentation** en haut de ce README.

## Architecture du projet
```text
app/
├── main.py          # Application FastAPI, enregistrement des routeurs
├── database.py      # Moteur SQLAlchemy, session, clés étrangères SQLite
├── models.py        # Modèles (tables)
├── schemas.py       # Schémas Pydantic (entrées / sorties)
├── security.py      # Hachage des mots de passe, jetons JWT
├── deps.py          # Utilisateur connecté, pagination, règles d'accès partagées
└── routers/         # Un routeur par module
    ├── auth.py  users.py  groups.py  events.py  threads.py
    └── albums.py  polls.py  tickets.py  shopping.py  carpools.py
scripts/
├── scenario.py      # Scénario de démo complet (source de la collection Postman)
├── build_postman.py # Génère la collection Postman, openapi.json et API.md
└── seed.py          # Charge les données de démo dans la base locale
tests/               # Tests pytest
docs/                # Documentation (Postman, OpenAPI, endpoints, backlog, specs)
```

## Règles d'accès principales
| Ressource | Lecture | Écriture |
| --- | --- | --- |
| Groupe public | tout utilisateur connecté | administrateurs (membres : rejoindre seul) |
| Groupe privé | infos : tous ; contenu : membres | administrateurs |
| Groupe secret | membres uniquement (404 sinon) | administrateurs |
| Événement public | tout utilisateur connecté | organisateurs / admins du groupe |
| Événement privé | invités uniquement (404 sinon) | organisateurs / admins du groupe |
| Fil de discussion | comme le groupe / l'événement parent | membres (selon `allow_member_posts`) / participants |
| Albums, photos, sondages (votes), shopping list, covoiturage | comme l'événement | participants n'ayant pas décliné |
| Sondages (création), billetterie (gestion) | — | organisateurs |
| Achat de billet | sans compte | sans compte |

## Modélisation de la base de données
```mermaid
erDiagram
    %% ==========================================
    %% NOYAU : UTILISATEURS, GROUPES & ÉVÉNEMENTS
    %% ==========================================
    USERS {
        INT id PK
        VARCHAR username UK
        VARCHAR email UK
        VARCHAR password_hash
        VARCHAR first_name
        VARCHAR last_name
        VARCHAR avatar_url
        TEXT bio
        DATETIME created_at
    }

    GROUPS {
        INT id PK
        VARCHAR name
        TEXT description
        VARCHAR icon_url
        VARCHAR cover_photo_url
        ENUM group_type "public, private, secret"
        BOOLEAN allow_member_posts
        BOOLEAN allow_member_events
        DATETIME created_at
    }

    GROUP_MEMBERS {
        INT group_id PK,FK
        INT user_id PK,FK
        ENUM role "admin, member"
        DATETIME joined_at
    }

    EVENTS {
        INT id PK
        INT group_id FK "nullable"
        VARCHAR name
        TEXT description
        DATETIME start_date
        DATETIME end_date
        VARCHAR location
        VARCHAR cover_photo_url
        ENUM visibility "public, private"
        BOOLEAN has_ticketing
        BOOLEAN has_shopping_list
        BOOLEAN has_carpooling
        DATETIME created_at
    }

    EVENT_PARTICIPANTS {
        INT event_id PK,FK
        INT user_id PK,FK
        ENUM role "organizer, participant"
        ENUM status "pending, accepted, declined"
        DATETIME invited_at
    }

    USERS ||--o{ GROUP_MEMBERS : "est membre"
    GROUPS ||--|{ GROUP_MEMBERS : contient
    GROUPS |o--o{ EVENTS : organise
    USERS ||--o{ EVENT_PARTICIPANTS : participe
    EVENTS ||--|{ EVENT_PARTICIPANTS : "a pour membres"

    %% ==========================================
    %% FILS DE DISCUSSION
    %% ==========================================
    THREADS {
        INT id PK
        VARCHAR title
        INT group_id FK "XOR event_id"
        INT event_id FK "XOR group_id"
        INT author_id FK
        DATETIME created_at
    }

    MESSAGES {
        INT id PK
        INT thread_id FK
        INT author_id FK
        TEXT content
        DATETIME created_at
        DATETIME updated_at
    }

    MESSAGE_COMMENTS {
        INT id PK
        INT message_id FK
        INT author_id FK
        TEXT content
        DATETIME created_at
        DATETIME updated_at
    }

    GROUPS |o--o{ THREADS : "a des fils"
    EVENTS |o--o{ THREADS : "a des fils"
    THREADS ||--o{ MESSAGES : contient
    MESSAGES ||--o{ MESSAGE_COMMENTS : "est commenté"
    USERS ||--o{ MESSAGES : ecrit
    USERS ||--o{ MESSAGE_COMMENTS : ecrit

    %% ==========================================
    %% ALBUMS PHOTO
    %% ==========================================
    PHOTO_ALBUMS {
        INT id PK
        INT event_id FK
        INT creator_id FK
        VARCHAR title
        TEXT description
        DATETIME created_at
    }

    PHOTOS {
        INT id PK
        INT album_id FK
        INT author_id FK
        VARCHAR url
        TEXT caption
        DATETIME created_at
    }

    PHOTO_COMMENTS {
        INT id PK
        INT photo_id FK
        INT author_id FK
        TEXT content
        DATETIME created_at
        DATETIME updated_at
    }

    EVENTS ||--o{ PHOTO_ALBUMS : possede
    PHOTO_ALBUMS ||--o{ PHOTOS : contient
    PHOTOS ||--o{ PHOTO_COMMENTS : "est commentée"
    USERS ||--o{ PHOTOS : poste

    %% ==========================================
    %% SONDAGES
    %% ==========================================
    POLLS {
        INT id PK
        INT event_id FK
        INT creator_id FK
        VARCHAR title
        TEXT description
        DATETIME created_at
    }

    POLL_QUESTIONS {
        INT id PK
        INT poll_id FK
        VARCHAR text
        INT position
    }

    POLL_OPTIONS {
        INT id PK
        INT question_id FK
        VARCHAR text
        INT position
    }

    POLL_VOTES {
        INT id PK
        INT question_id FK "UK avec user_id"
        INT option_id FK
        INT user_id FK "UK avec question_id"
        DATETIME created_at
    }

    EVENTS ||--o{ POLLS : propose
    POLLS ||--|{ POLL_QUESTIONS : contient
    POLL_QUESTIONS ||--|{ POLL_OPTIONS : propose
    POLL_OPTIONS ||--o{ POLL_VOTES : recoit
    USERS ||--o{ POLL_VOTES : vote

    %% ==========================================
    %% BILLETTERIE, SHOPPING LIST, COVOITURAGE
    %% ==========================================
    TICKET_TYPES {
        INT id PK
        INT event_id FK
        VARCHAR name
        FLOAT price
        INT quantity
    }

    TICKETS {
        INT id PK
        INT event_id FK "UK avec buyer_email"
        INT ticket_type_id FK
        VARCHAR first_name
        VARCHAR last_name
        VARCHAR buyer_email "UK avec event_id"
        VARCHAR address_line
        VARCHAR postal_code
        VARCHAR city
        VARCHAR country
        DATETIME purchased_at
    }

    SHOPPING_ITEMS {
        INT id PK
        INT event_id FK "UK avec name"
        INT user_id FK
        VARCHAR name "UK avec event_id"
        INT quantity
        DATETIME arrival_time
        DATETIME created_at
    }

    CARPOOLS {
        INT id PK
        INT event_id FK
        INT driver_id FK
        VARCHAR departure_location
        DATETIME departure_time
        FLOAT price
        INT seats
        INT max_detour_minutes
        DATETIME created_at
    }

    CARPOOL_BOOKINGS {
        INT carpool_id PK,FK
        INT user_id PK,FK
        DATETIME booked_at
    }

    EVENTS ||--o{ TICKET_TYPES : propose
    TICKET_TYPES ||--o{ TICKETS : genere
    EVENTS ||--o{ SHOPPING_ITEMS : liste
    USERS ||--o{ SHOPPING_ITEMS : apporte
    EVENTS ||--o{ CARPOOLS : organise
    USERS ||--o{ CARPOOLS : conduit
    CARPOOLS ||--o{ CARPOOL_BOOKINGS : reserve
    USERS ||--o{ CARPOOL_BOOKINGS : voyage
```
