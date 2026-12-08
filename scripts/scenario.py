"""
Scénario de démonstration complet de l'API.

Il sert à la fois :
* à générer la collection Postman (scripts/build_postman.py) avec de vraies réponses en exemple ;
* à remplir la base avec des données de démo (scripts/seed.py).

Chaque étape : (dossier, nom, méthode, chemin, corps JSON, utilisateur, variables à enregistrer, code attendu).
Les `{{variables}}` sont celles de la collection Postman.
"""
import json
import re
from dataclasses import dataclass, field
from typing import Any, Optional

V1 = "/api/v1"


@dataclass
class Step:
    folder: str
    name: str
    method: str
    path: str
    body: Optional[dict] = None
    as_user: Optional[str] = None  # "alice", "bob", "carol" ou None (sans jeton)
    save: dict[str, str] = field(default_factory=dict)  # variable -> chemin dans la réponse (ex: "questions.0.id")
    expect: Optional[int] = None  # code attendu (sinon 200/201/204 selon la méthode)
    also_ok: tuple[int, ...] = ()  # autres codes acceptés (ex : 409 si le compte existe déjà)
    description: str = ""


def user_body(name: str, first: str, last: str, bio: str) -> dict:
    return {
        "username": name,
        "email": f"{name}@example.com",
        "password": "motdepasse123",
        "first_name": first,
        "last_name": last,
        "bio": bio,
    }


BUYER = {
    "first_name": "Jean",
    "last_name": "Martin",
    "email": "jean.martin@example.org",
    "address_line": "12 rue de la République",
    "postal_code": "69002",
    "city": "Lyon",
    "country": "France",
}

S = Step
STEPS: list[Step] = [
    # ------------------------------------------------------------------ Système
    S("Système", "Health check", "GET", "/api/health"),
    # ------------------------------------------------------------------ Auth & utilisateurs
    S("Utilisateurs & Auth", "Créer un compte (Alice)", "POST", f"{V1}/users",
      user_body("alice", "Alice", "Durand", "Organisatrice de sorties"), also_ok=(409,)),
    S("Utilisateurs & Auth", "Créer un compte (Bob)", "POST", f"{V1}/users",
      user_body("bob", "Bob", "Lefebvre", "Amateur de randonnée"), also_ok=(409,)),
    S("Utilisateurs & Auth", "Créer un compte (Carol)", "POST", f"{V1}/users",
      user_body("carol", "Carol", "Petit", "Photographe"), also_ok=(409,)),
    S("Utilisateurs & Auth", "Se connecter (Alice)", "POST", f"{V1}/auth/login",
      {"email": "alice@example.com", "password": "motdepasse123"}, save={"token_alice": "access_token", "alice_id": "user_id"}),
    S("Utilisateurs & Auth", "Se connecter (Bob)", "POST", f"{V1}/auth/login",
      {"email": "bob@example.com", "password": "motdepasse123"}, save={"token_bob": "access_token", "bob_id": "user_id"}),
    S("Utilisateurs & Auth", "Se connecter (Carol)", "POST", f"{V1}/auth/login",
      {"email": "carol@example.com", "password": "motdepasse123"}, save={"token_carol": "access_token", "carol_id": "user_id"}),
    S("Utilisateurs & Auth", "Mon profil", "GET", f"{V1}/auth/me", as_user="alice"),
    S("Utilisateurs & Auth", "Rechercher des utilisateurs", "GET", f"{V1}/users?q=bo", as_user="alice"),
    S("Utilisateurs & Auth", "Détail d'un utilisateur", "GET", f"{V1}/users/{{{{bob_id}}}}", as_user="alice"),
    S("Utilisateurs & Auth", "Modifier son profil", "PUT", f"{V1}/users/{{{{alice_id}}}}",
      {"bio": "Organisatrice de sorties en montagne"}, as_user="alice"),
    S("Utilisateurs & Auth", "Créer un compte temporaire", "POST", f"{V1}/users",
      user_body("temp_user", "Temp", "User", ""), also_ok=(409,)),
    S("Utilisateurs & Auth", "Connexion du compte temporaire", "POST", f"{V1}/auth/login",
      {"email": "temp_user@example.com", "password": "motdepasse123"}, save={"token_temp": "access_token", "temp_user_id": "user_id"}),
    S("Utilisateurs & Auth", "Supprimer son compte", "DELETE", f"{V1}/users/{{{{temp_user_id}}}}", as_user="temp"),
    # ------------------------------------------------------------------ Groupes
    S("Groupes", "Créer un groupe", "POST", f"{V1}/groups",
      {"name": "Randonneurs de Lyon", "description": "Sorties nature autour de Lyon",
       "icon_url": "https://picsum.photos/seed/rando-icon/64", "cover_photo_url": "https://picsum.photos/seed/rando/800/300",
       "group_type": "public", "allow_member_posts": True, "allow_member_events": True},
      as_user="alice", save={"group_id": "id"}),
    S("Groupes", "Rechercher des groupes", "GET", f"{V1}/groups?q=rando", as_user="bob"),
    S("Groupes", "Détail d'un groupe", "GET", f"{V1}/groups/{{{{group_id}}}}", as_user="bob"),
    S("Groupes", "Modifier un groupe (admin)", "PUT", f"{V1}/groups/{{{{group_id}}}}",
      {"description": "Sorties nature et montagne autour de Lyon"}, as_user="alice"),
    S("Groupes", "Rejoindre un groupe public", "POST", f"{V1}/groups/{{{{group_id}}}}/members",
      {"user_id": "{{bob_id}}"}, as_user="bob"),
    S("Groupes", "Ajouter un membre (admin)", "POST", f"{V1}/groups/{{{{group_id}}}}/members",
      {"user_id": "{{carol_id}}", "role": "member"}, as_user="alice"),
    S("Groupes", "Lister les membres", "GET", f"{V1}/groups/{{{{group_id}}}}/members", as_user="alice"),
    S("Groupes", "Promouvoir administrateur", "PATCH", f"{V1}/groups/{{{{group_id}}}}/members/{{{{carol_id}}}}",
      {"role": "admin"}, as_user="alice"),
    S("Groupes", "Mes groupes", "GET", f"{V1}/users/{{{{alice_id}}}}/groups", as_user="alice"),
    S("Groupes", "Créer un groupe secret", "POST", f"{V1}/groups",
      {"name": "Comité d'organisation", "group_type": "secret"}, as_user="alice", save={"temp_group_id": "id"}),
    S("Groupes", "Ajouter un membre au groupe secret", "POST", f"{V1}/groups/{{{{temp_group_id}}}}/members",
      {"user_id": "{{bob_id}}"}, as_user="alice"),
    S("Groupes", "Retirer un membre", "DELETE", f"{V1}/groups/{{{{temp_group_id}}}}/members/{{{{bob_id}}}}",
      as_user="alice"),
    S("Groupes", "Supprimer un groupe (admin)", "DELETE", f"{V1}/groups/{{{{temp_group_id}}}}", as_user="alice"),
    # ------------------------------------------------------------------ Événements
    S("Événements", "Créer un événement dans un groupe (invite tous les membres)", "POST",
      f"{V1}/groups/{{{{group_id}}}}/events",
      {"name": "Rando au lac d'Annecy", "description": "Boucle de 15 km, pique-nique au bord du lac.",
       "start_date": "2027-06-12T08:00:00", "end_date": "2027-06-12T18:00:00",
       "location": "Talloires, Lac d'Annecy", "cover_photo_url": "https://picsum.photos/seed/annecy/800/300",
       "visibility": "private", "has_shopping_list": True, "has_carpooling": True},
      as_user="alice", save={"event_id": "id"}),
    S("Événements", "Événements d'un groupe", "GET", f"{V1}/groups/{{{{group_id}}}}/events", as_user="bob"),
    S("Événements", "Créer un événement public avec billetterie", "POST", f"{V1}/events",
      {"name": "Festival Jazz sur Saône", "description": "Trois scènes, food trucks.",
       "start_date": "2027-07-05T17:00:00", "end_date": "2027-07-05T23:59:00",
       "location": "Quai Saint-Antoine, Lyon", "visibility": "public", "has_ticketing": True,
       "organizer_ids": ["{{bob_id}}"]},
      as_user="alice", save={"public_event_id": "id"}),
    S("Événements", "Rechercher des événements", "GET", f"{V1}/events?q=jazz", as_user="carol"),
    S("Événements", "Détail d'un événement", "GET", f"{V1}/events/{{{{event_id}}}}", as_user="bob"),
    S("Événements", "Modifier un événement (organisateur)", "PUT", f"{V1}/events/{{{{event_id}}}}",
      {"description": "Boucle de 15 km, pique-nique au bord du lac. Prévoir de bonnes chaussures."}, as_user="alice"),
    S("Événements", "Lister organisateurs et participants", "GET", f"{V1}/events/{{{{event_id}}}}/participants",
      as_user="alice"),
    S("Événements", "Accepter une invitation (Bob)", "PATCH",
      f"{V1}/events/{{{{event_id}}}}/participants/{{{{bob_id}}}}", {"status": "accepted"}, as_user="bob"),
    S("Événements", "Accepter une invitation (Carol)", "PATCH",
      f"{V1}/events/{{{{event_id}}}}/participants/{{{{carol_id}}}}", {"status": "accepted"}, as_user="carol"),
    S("Événements", "S'inscrire à un événement public", "POST", f"{V1}/events/{{{{public_event_id}}}}/participants",
      {"user_id": "{{carol_id}}"}, as_user="carol"),
    S("Événements", "Nommer un co-organisateur", "PATCH",
      f"{V1}/events/{{{{public_event_id}}}}/participants/{{{{carol_id}}}}", {"role": "organizer"}, as_user="alice"),
    S("Événements", "Retirer un participant / se désinscrire", "DELETE",
      f"{V1}/events/{{{{public_event_id}}}}/participants/{{{{carol_id}}}}", as_user="carol"),
    S("Événements", "Liens de partage sur les réseaux sociaux", "GET", f"{V1}/events/{{{{public_event_id}}}}/share",
      as_user="alice"),
    S("Événements", "Mes événements", "GET", f"{V1}/users/{{{{alice_id}}}}/events", as_user="alice"),
    S("Événements", "Créer un événement privé (temporaire)", "POST", f"{V1}/events",
      {"name": "Réunion de préparation", "start_date": "2027-06-01T19:00:00", "end_date": "2027-06-01T20:00:00",
       "location": "Visio", "visibility": "private", "participant_ids": ["{{bob_id}}"]},
      as_user="alice", save={"temp_event_id": "id"}),
    S("Événements", "Supprimer un événement", "DELETE", f"{V1}/events/{{{{temp_event_id}}}}", as_user="alice"),
    # ------------------------------------------------------------------ Discussions
    S("Fils de discussion", "Fils d'un groupe", "GET", f"{V1}/groups/{{{{group_id}}}}/threads", as_user="bob",
      save={"group_thread_id": "0.id"}),
    S("Fils de discussion", "Créer un fil (événement)", "POST", f"{V1}/threads",
      {"title": "Infos pratiques", "event_id": "{{event_id}}"}, as_user="alice", save={"thread_id": "id"}),
    S("Fils de discussion", "Fils d'un événement", "GET", f"{V1}/events/{{{{event_id}}}}/threads", as_user="carol"),
    S("Fils de discussion", "Détail d'un fil", "GET", f"{V1}/threads/{{{{thread_id}}}}", as_user="bob"),
    S("Fils de discussion", "Renommer un fil", "PUT", f"{V1}/threads/{{{{thread_id}}}}",
      {"title": "Infos pratiques & horaires"}, as_user="alice"),
    S("Fils de discussion", "Poster un message", "POST", f"{V1}/threads/{{{{thread_id}}}}/messages",
      {"content": "Rendez-vous 7h30 au parking de Perrache ?"}, as_user="bob", save={"message_id": "id"}),
    S("Fils de discussion", "Poster un message dans le groupe", "POST",
      f"{V1}/threads/{{{{group_thread_id}}}}/messages", {"content": "Bienvenue à tous dans le groupe !"},
      as_user="alice"),
    S("Fils de discussion", "Messages d'un fil", "GET", f"{V1}/threads/{{{{thread_id}}}}/messages", as_user="alice"),
    S("Fils de discussion", "Détail d'un message", "GET", f"{V1}/messages/{{{{message_id}}}}", as_user="alice"),
    S("Fils de discussion", "Modifier son message", "PUT", f"{V1}/messages/{{{{message_id}}}}",
      {"content": "Rendez-vous 7h30 au parking de Perrache, ça vous va ?"}, as_user="bob"),
    S("Fils de discussion", "Commenter un message", "POST", f"{V1}/messages/{{{{message_id}}}}/comments",
      {"content": "Parfait pour moi !"}, as_user="carol", save={"comment_id": "id"}),
    S("Fils de discussion", "Commentaires d'un message", "GET", f"{V1}/messages/{{{{message_id}}}}/comments",
      as_user="bob"),
    S("Fils de discussion", "Modifier son commentaire", "PUT",
      f"{V1}/messages/{{{{message_id}}}}/comments/{{{{comment_id}}}}", {"content": "Parfait pour moi, à demain !"},
      as_user="carol"),
    S("Fils de discussion", "Poster un message (temporaire)", "POST", f"{V1}/threads/{{{{thread_id}}}}/messages",
      {"content": "Message à supprimer"}, as_user="carol", save={"temp_message_id": "id"}),
    S("Fils de discussion", "Commentaire (temporaire)", "POST", f"{V1}/messages/{{{{temp_message_id}}}}/comments",
      {"content": "Commentaire à supprimer"}, as_user="bob", save={"temp_comment_id": "id"}),
    S("Fils de discussion", "Supprimer un commentaire", "DELETE",
      f"{V1}/messages/{{{{temp_message_id}}}}/comments/{{{{temp_comment_id}}}}", as_user="bob"),
    S("Fils de discussion", "Supprimer un message (modération organisateur)", "DELETE",
      f"{V1}/messages/{{{{temp_message_id}}}}", as_user="alice"),
    S("Fils de discussion", "Créer un fil (groupe)", "POST", f"{V1}/threads",
      {"title": "Idées de sorties", "group_id": "{{group_id}}"}, as_user="bob", save={"temp_thread_id": "id"}),
    S("Fils de discussion", "Supprimer un fil", "DELETE", f"{V1}/threads/{{{{temp_thread_id}}}}", as_user="bob"),
    # ------------------------------------------------------------------ Albums
    S("Albums photo", "Créer un album", "POST", f"{V1}/events/{{{{event_id}}}}/albums",
      {"title": "Photos de la rando", "description": "Partagez vos plus beaux clichés"},
      as_user="alice", save={"album_id": "id"}),
    S("Albums photo", "Albums d'un événement", "GET", f"{V1}/events/{{{{event_id}}}}/albums", as_user="bob"),
    S("Albums photo", "Détail d'un album", "GET", f"{V1}/albums/{{{{album_id}}}}", as_user="bob"),
    S("Albums photo", "Modifier un album", "PUT", f"{V1}/albums/{{{{album_id}}}}",
      {"title": "Rando Annecy — photos"}, as_user="alice"),
    S("Albums photo", "Poster une photo", "POST", f"{V1}/albums/{{{{album_id}}}}/photos",
      {"url": "https://picsum.photos/seed/lac/1200/800", "caption": "Vue sur le lac"}, as_user="carol",
      save={"photo_id": "id"}),
    S("Albums photo", "Photos d'un album", "GET", f"{V1}/albums/{{{{album_id}}}}/photos", as_user="alice"),
    S("Albums photo", "Détail d'une photo", "GET", f"{V1}/photos/{{{{photo_id}}}}", as_user="alice"),
    S("Albums photo", "Modifier la légende", "PUT", f"{V1}/photos/{{{{photo_id}}}}",
      {"caption": "Vue sur le lac depuis le col"}, as_user="carol"),
    S("Albums photo", "Commenter une photo", "POST", f"{V1}/photos/{{{{photo_id}}}}/comments",
      {"content": "Magnifique !"}, as_user="bob", save={"photo_comment_id": "id"}),
    S("Albums photo", "Commentaires d'une photo", "GET", f"{V1}/photos/{{{{photo_id}}}}/comments", as_user="carol"),
    S("Albums photo", "Modifier son commentaire", "PUT", f"{V1}/photos/{{{{photo_id}}}}/comments/{{{{photo_comment_id}}}}",
      {"content": "Magnifique, quelle lumière !"}, as_user="bob"),
    S("Albums photo", "Poster une photo (temporaire)", "POST", f"{V1}/albums/{{{{album_id}}}}/photos",
      {"url": "https://picsum.photos/seed/flou/800/600", "caption": "Photo floue"}, as_user="bob",
      save={"temp_photo_id": "id"}),
    S("Albums photo", "Commentaire photo (temporaire)", "POST", f"{V1}/photos/{{{{temp_photo_id}}}}/comments",
      {"content": "À supprimer"}, as_user="carol", save={"temp_photo_comment_id": "id"}),
    S("Albums photo", "Supprimer un commentaire", "DELETE",
      f"{V1}/photos/{{{{temp_photo_id}}}}/comments/{{{{temp_photo_comment_id}}}}", as_user="carol"),
    S("Albums photo", "Supprimer une photo", "DELETE", f"{V1}/photos/{{{{temp_photo_id}}}}", as_user="bob"),
    S("Albums photo", "Créer un album (temporaire)", "POST", f"{V1}/events/{{{{event_id}}}}/albums",
      {"title": "Brouillon"}, as_user="bob", save={"temp_album_id": "id"}),
    S("Albums photo", "Supprimer un album", "DELETE", f"{V1}/albums/{{{{temp_album_id}}}}", as_user="bob"),
    # ------------------------------------------------------------------ Sondages
    S("Sondages", "Créer un sondage (organisateur)", "POST", f"{V1}/events/{{{{event_id}}}}/polls",
      {"title": "Organisation de la rando", "description": "Une réponse par question",
       "questions": [
           {"text": "Quel parcours ?", "options": ["Boucle 10 km", "Boucle 15 km", "Sommet 20 km"]},
           {"text": "Repas du midi ?", "options": ["Pique-nique", "Restaurant"]},
       ]},
      as_user="alice",
      save={"poll_id": "id", "q1_id": "questions.0.id", "q1_opt1_id": "questions.0.options.0.id",
            "q1_opt2_id": "questions.0.options.1.id", "q2_id": "questions.1.id",
            "q2_opt1_id": "questions.1.options.0.id"}),
    S("Sondages", "Sondages d'un événement", "GET", f"{V1}/events/{{{{event_id}}}}/polls", as_user="bob"),
    S("Sondages", "Détail d'un sondage", "GET", f"{V1}/polls/{{{{poll_id}}}}", as_user="bob"),
    S("Sondages", "Modifier un sondage", "PUT", f"{V1}/polls/{{{{poll_id}}}}",
      {"title": "Organisation de la rando du 12 juin"}, as_user="alice"),
    S("Sondages", "Ajouter une question", "POST", f"{V1}/polls/{{{{poll_id}}}}/questions",
      {"text": "Heure de départ ?", "options": ["7h", "8h"]}, as_user="alice", save={"q3_id": "questions.2.id"}),
    S("Sondages", "Supprimer une question", "DELETE", f"{V1}/polls/{{{{poll_id}}}}/questions/{{{{q3_id}}}}",
      as_user="alice"),
    S("Sondages", "Répondre au sondage (Bob)", "POST", f"{V1}/polls/{{{{poll_id}}}}/votes",
      {"answers": [{"question_id": "{{q1_id}}", "option_id": "{{q1_opt1_id}}"},
                   {"question_id": "{{q2_id}}", "option_id": "{{q2_opt1_id}}"}]}, as_user="bob"),
    S("Sondages", "Répondre au sondage (Carol)", "POST", f"{V1}/polls/{{{{poll_id}}}}/votes",
      {"answers": [{"question_id": "{{q1_id}}", "option_id": "{{q1_opt2_id}}"},
                   {"question_id": "{{q2_id}}", "option_id": "{{q2_opt1_id}}"}]}, as_user="carol"),
    S("Sondages", "Modifier ses réponses", "PUT", f"{V1}/polls/{{{{poll_id}}}}/votes",
      {"answers": [{"question_id": "{{q1_id}}", "option_id": "{{q1_opt2_id}}"}]}, as_user="bob"),
    S("Sondages", "Mes réponses", "GET", f"{V1}/polls/{{{{poll_id}}}}/votes/me", as_user="bob"),
    S("Sondages", "Résultats du sondage", "GET", f"{V1}/polls/{{{{poll_id}}}}/results", as_user="alice"),
    S("Sondages", "Répondre (Alice)", "POST", f"{V1}/polls/{{{{poll_id}}}}/votes",
      {"answers": [{"question_id": "{{q1_id}}", "option_id": "{{q1_opt1_id}}"}]}, as_user="alice"),
    S("Sondages", "Retirer mes réponses", "DELETE", f"{V1}/polls/{{{{poll_id}}}}/votes/me", as_user="alice"),
    S("Sondages", "Créer un sondage (temporaire)", "POST", f"{V1}/events/{{{{event_id}}}}/polls",
      {"title": "Test", "questions": [{"text": "Oui ou non ?", "options": ["Oui", "Non"]}]},
      as_user="alice", save={"temp_poll_id": "id"}),
    S("Sondages", "Supprimer un sondage", "DELETE", f"{V1}/polls/{{{{temp_poll_id}}}}", as_user="alice"),
    # ------------------------------------------------------------------ Billetterie
    S("Billetterie", "Créer un type de billet", "POST", f"{V1}/events/{{{{public_event_id}}}}/ticket-types",
      {"name": "Pass soirée", "price": 25.0, "quantity": 300}, as_user="alice", save={"ticket_type_id": "id"}),
    S("Billetterie", "Créer un type de billet VIP", "POST", f"{V1}/events/{{{{public_event_id}}}}/ticket-types",
      {"name": "Pass VIP", "price": 60.0, "quantity": 20}, as_user="bob", save={"vip_type_id": "id"}),
    S("Billetterie", "Types de billets disponibles (sans compte)", "GET",
      f"{V1}/events/{{{{public_event_id}}}}/ticket-types"),
    S("Billetterie", "Détail d'un type de billet", "GET", f"{V1}/ticket-types/{{{{vip_type_id}}}}"),
    S("Billetterie", "Modifier un type de billet", "PUT", f"{V1}/ticket-types/{{{{vip_type_id}}}}",
      {"price": 55.0}, as_user="alice"),
    S("Billetterie", "Acheter un billet (sans compte)", "POST", f"{V1}/events/{{{{public_event_id}}}}/tickets",
      {**BUYER, "ticket_type_id": "{{ticket_type_id}}"}, save={"ticket_id": "id"}),
    S("Billetterie", "Billets vendus (organisateur)", "GET", f"{V1}/events/{{{{public_event_id}}}}/tickets",
      as_user="alice"),
    S("Billetterie", "Détail d'un billet", "GET", f"{V1}/tickets/{{{{ticket_id}}}}", as_user="bob"),
    S("Billetterie", "Corriger les données d'un acheteur", "PUT", f"{V1}/tickets/{{{{ticket_id}}}}",
      {"address_line": "14 rue de la République"}, as_user="alice"),
    S("Billetterie", "Acheter un billet VIP", "POST", f"{V1}/events/{{{{public_event_id}}}}/tickets",
      {**BUYER, "first_name": "Léa", "last_name": "Bernard", "email": "lea.bernard@example.org",
       "ticket_type_id": "{{vip_type_id}}"}, save={"temp_ticket_id": "id"}),
    S("Billetterie", "Annuler un billet (remis en vente)", "DELETE", f"{V1}/tickets/{{{{temp_ticket_id}}}}",
      as_user="alice"),
    S("Billetterie", "Créer un type de billet (temporaire)", "POST",
      f"{V1}/events/{{{{public_event_id}}}}/ticket-types", {"name": "Early bird", "price": 15.0, "quantity": 10},
      as_user="alice", save={"temp_ticket_type_id": "id"}),
    S("Billetterie", "Supprimer un type de billet", "DELETE", f"{V1}/ticket-types/{{{{temp_ticket_type_id}}}}",
      as_user="alice"),
    # ------------------------------------------------------------------ Shopping list
    S("Shopping list", "J'apporte quelque chose (Bob)", "POST", f"{V1}/events/{{{{event_id}}}}/shopping-items",
      {"name": "Sandwichs", "quantity": 6, "arrival_time": "2027-06-12T07:45:00"}, as_user="bob",
      save={"item_id": "id"}),
    S("Shopping list", "J'apporte quelque chose (Carol)", "POST", f"{V1}/events/{{{{event_id}}}}/shopping-items",
      {"name": "Thermos de café", "quantity": 2, "arrival_time": "2027-06-12T07:50:00"}, as_user="carol"),
    S("Shopping list", "Shopping list d'un événement", "GET", f"{V1}/events/{{{{event_id}}}}/shopping-items",
      as_user="alice"),
    S("Shopping list", "Détail d'un article", "GET", f"{V1}/shopping-items/{{{{item_id}}}}", as_user="alice"),
    S("Shopping list", "Modifier un article", "PUT", f"{V1}/shopping-items/{{{{item_id}}}}",
      {"quantity": 8}, as_user="bob"),
    S("Shopping list", "Ajouter un article (temporaire)", "POST", f"{V1}/events/{{{{event_id}}}}/shopping-items",
      {"name": "Ballon", "quantity": 1, "arrival_time": "2027-06-12T08:00:00"}, as_user="alice",
      save={"temp_item_id": "id"}),
    S("Shopping list", "Supprimer un article", "DELETE", f"{V1}/shopping-items/{{{{temp_item_id}}}}",
      as_user="alice"),
    # ------------------------------------------------------------------ Covoiturage
    S("Covoiturage", "Proposer un trajet", "POST", f"{V1}/events/{{{{event_id}}}}/carpools",
      {"departure_location": "Lyon Perrache", "departure_time": "2027-06-12T06:30:00", "price": 8.0,
       "seats": 3, "max_detour_minutes": 20}, as_user="carol", save={"carpool_id": "id"}),
    S("Covoiturage", "Trajets proposés", "GET", f"{V1}/events/{{{{event_id}}}}/carpools", as_user="bob"),
    S("Covoiturage", "Réserver une place", "POST", f"{V1}/carpools/{{{{carpool_id}}}}/bookings", as_user="bob"),
    S("Covoiturage", "Détail d'un trajet", "GET", f"{V1}/carpools/{{{{carpool_id}}}}", as_user="bob"),
    S("Covoiturage", "Modifier un trajet (conducteur)", "PUT", f"{V1}/carpools/{{{{carpool_id}}}}",
      {"price": 7.5, "max_detour_minutes": 30}, as_user="carol"),
    S("Covoiturage", "Réserver une place (Alice)", "POST", f"{V1}/carpools/{{{{carpool_id}}}}/bookings",
      as_user="alice"),
    S("Covoiturage", "Annuler une réservation", "DELETE",
      f"{V1}/carpools/{{{{carpool_id}}}}/bookings/{{{{alice_id}}}}", as_user="alice"),
    S("Covoiturage", "Proposer un trajet (temporaire)", "POST", f"{V1}/events/{{{{event_id}}}}/carpools",
      {"departure_location": "Villeurbanne", "departure_time": "2027-06-12T06:45:00", "price": 5.0, "seats": 2},
      as_user="bob", save={"temp_carpool_id": "id"}),
    S("Covoiturage", "Supprimer un trajet", "DELETE", f"{V1}/carpools/{{{{temp_carpool_id}}}}", as_user="bob"),
    # ------------------------------------------------------------------ Règles métier : erreurs attendues
    S("Règles métier (erreurs attendues)", "401 — Requête sans jeton", "GET", f"{V1}/users", expect=401,
      description="Toutes les routes (sauf inscription, connexion et billetterie publique) exigent un jeton."),
    S("Règles métier (erreurs attendues)", "409 — Email déjà utilisé", "POST", f"{V1}/users",
      {**user_body("alice2", "Alice", "Bis", ""), "email": "alice@example.com"}, expect=409,
      description="Il ne peut pas y avoir deux utilisateurs avec le même email."),
    S("Règles métier (erreurs attendues)", "422 — Date de fin avant la date de début", "POST", f"{V1}/events",
      {"name": "Erreur", "start_date": "2027-01-02T10:00:00", "end_date": "2027-01-01T10:00:00", "location": "X"},
      as_user="alice", expect=422),
    S("Règles métier (erreurs attendues)", "403 — Modifier un événement sans être organisateur", "PUT",
      f"{V1}/events/{{{{event_id}}}}", {"name": "Piratage"}, as_user="bob", expect=403),
    S("Règles métier (erreurs attendues)", "422 — Fil lié à un groupe ET à un événement", "POST", f"{V1}/threads",
      {"title": "Erreur", "group_id": "{{group_id}}", "event_id": "{{event_id}}"}, as_user="alice", expect=422,
      description="Un fil de discussion est lié à 1 groupe ou 1 événement, mais pas les deux."),
    S("Règles métier (erreurs attendues)", "409 — Deuxième réponse à la même question", "POST",
      f"{V1}/polls/{{{{poll_id}}}}/votes",
      {"answers": [{"question_id": "{{q1_id}}", "option_id": "{{q1_opt1_id}}"}]}, as_user="carol", expect=409,
      description="Pour chaque question, une seule réponse peut être choisie par participant."),
    S("Règles métier (erreurs attendues)", "409 — Une personne extérieure ne peut avoir qu'un billet", "POST",
      f"{V1}/events/{{{{public_event_id}}}}/tickets", {**BUYER, "ticket_type_id": "{{vip_type_id}}"}, expect=409),
    S("Règles métier (erreurs attendues)", "409 — Article déjà apporté", "POST",
      f"{V1}/events/{{{{event_id}}}}/shopping-items",
      {"name": "sandwichs", "quantity": 2, "arrival_time": "2027-06-12T08:00:00"}, as_user="alice", expect=409,
      description="Chaque chose apportée est unique par événement (insensible à la casse)."),
    S("Règles métier (erreurs attendues)", "400 — Billetterie sur un événement sans billetterie", "POST",
      f"{V1}/events/{{{{event_id}}}}/ticket-types", {"name": "X", "price": 1, "quantity": 1}, as_user="alice",
      expect=400),
]


# --------------------------------------------------------------------------
# Exécution (TestClient ou httpx.Client)
# --------------------------------------------------------------------------
VAR_RE = re.compile(r"\{\{(\w+)\}\}")


def resolve(value: Any, variables: dict[str, Any]) -> Any:
    """Remplace les {{variables}} ; une chaîne réduite à "{{x}}" garde le type de x (ex : entier)."""
    if isinstance(value, str):
        whole = VAR_RE.fullmatch(value)
        if whole:
            return variables[whole.group(1)]
        return VAR_RE.sub(lambda m: str(variables[m.group(1)]), value)
    if isinstance(value, dict):
        return {k: resolve(v, variables) for k, v in value.items()}
    if isinstance(value, list):
        return [resolve(v, variables) for v in value]
    return value


def extract(data: Any, path: str) -> Any:
    for part in path.split("."):
        data = data[int(part)] if part.lstrip("-").isdigit() else data[part]
    return data


def expected_status(step: Step) -> int:
    if step.expect is not None:
        return step.expect
    if step.path.endswith("/auth/login"):
        return 200
    return {"POST": 201, "DELETE": 204}.get(step.method, 200)


def run(client, steps: list[Step] = STEPS, verbose: bool = False) -> list[tuple[Step, Any]]:
    """Exécute le scénario. Retourne (étape, réponse) ; lève une erreur au premier code inattendu."""
    variables: dict[str, Any] = {}
    results = []
    for step in steps:
        headers = {}
        if step.as_user:
            headers["Authorization"] = f"Bearer {variables[f'token_{step.as_user}']}"
        url = resolve(step.path, variables)
        body = resolve(step.body, variables) if step.body is not None else None
        response = client.request(step.method, url, json=body, headers=headers)
        if response.status_code not in (expected_status(step), *step.also_ok):
            raise RuntimeError(
                f"[{step.folder}] {step.name} : {step.method} {url} -> {response.status_code} "
                f"(attendu {expected_status(step)})\n{response.text}"
            )
        if verbose:
            print(f"  {response.status_code}  {step.method:6} {url}")
        payload = response.json() if response.content else None
        for var, path in (step.save.items() if response.status_code < 300 else ()):
            variables[var] = extract(payload, path)
        results.append((step, response))
    return results


if __name__ == "__main__":  # pragma: no cover
    print(json.dumps([s.name for s in STEPS], ensure_ascii=False, indent=1))
