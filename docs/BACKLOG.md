# Backlog — My Social Networks API v2.0.0

> Mis à jour le 08/12/2026. Légende : ✅ fait · ⏳ action manuelle restante.

## Bilan
**Tout le cahier des charges est implémenté** (parties 2.1 à 2.8 + bonus covoiturage). Tests : 39 pytest, et la collection Postman passe entièrement dans Newman (132 requêtes, 0 échec).

**Une seule action reste à faire à la main :** publier la documentation Postman et mettre son URL dans le README (L-02).

---

## EPIC 0 — Corrections du socle
| ID | Tâche | Statut |
|---|---|---|
| T-01 | `app/main.py` : chaque routeur inclus une seule fois | ✅ |
| T-02 | `requirements.txt` en UTF-8 (et dépendances à jour) | ✅ |
| T-03 | Options `has_shopping_list`, `has_carpooling`, `has_ticketing` sur les événements | ✅ |
| T-04 | Plusieurs organisateurs (ajout, promotion, dernier organisateur protégé) | ✅ |
| T-05 | Accès : événement privé réservé aux invités, groupe privé/secret réservé aux membres | ✅ |
| T-06 | `allow_member_posts` respecté dans les fils de discussion | ✅ |
| T-07 | Mots de passe en PBKDF2-SHA256 salé | ✅ |
| T-08 | Fichiers de specs renommés (`specifications_sprint1.md`, `notes_conception_sprint0.md`) | ✅ |

## EPIC 1 — Fils de discussion (2.4)
| ID | User story / règle | Statut |
|---|---|---|
| US-20 | Modèles `Thread`, `Message`, `MessageComment` | ✅ |
| US-21 | Création, lecture, modification, suppression des fils ; lien groupe **XOR** événement (422 + contrainte en base) | ✅ |
| US-22 | Fil « Discussion générale » créé automatiquement avec chaque groupe | ✅ |
| US-23 | Messages réservés aux membres ou participants | ✅ |
| US-24 | Commentaires sur les messages par les membres ou participants | ✅ |
| US-25 | Modification par l'auteur ; suppression par l'auteur ou modération admin/organisateur | ✅ |

## EPIC 2 — Albums photo (2.5)
| ID | User story / règle | Statut |
|---|---|---|
| US-30 | Modèles `PhotoAlbum`, `Photo`, `PhotoComment` | ✅ |
| US-31 | Albums d'un événement : créer, lire, modifier, supprimer | ✅ |
| US-32 | Photos postées uniquement par les participants | ✅ |
| US-33 | Commentaires de photos par les participants | ✅ |

## EPIC 3 — Sondages (2.6)
| ID | User story / règle | Statut |
|---|---|---|
| US-40 | Modèles `Poll`, `PollQuestion`, `PollOption`, `PollVote` | ✅ |
| US-41 | Créés par un organisateur ; au moins 1 question, au moins 2 réponses par question ; ajout et suppression de questions | ✅ |
| US-42 | 1 seule réponse par question (unicité en base, 409) ; modification et retrait de ses réponses | ✅ |
| US-43 | Résultats (nombre de votes par réponse) | ✅ |

## EPIC 4 — Billetterie (2.7)
| ID | User story / règle | Statut |
|---|---|---|
| US-50 | Modèles `TicketType` et `Ticket` (nom, prénom, adresse complète, date d'achat) | ✅ |
| US-51 | Types de billets gérés par les organisateurs, uniquement pour un événement public avec billetterie | ✅ |
| US-52 | Achat sans compte ; stock limité (409) ; 1 billet par personne extérieure (même email → 409) | ✅ |
| US-53 | Liste des billets vendus, correction, annulation (billet remis en vente) | ✅ |

## EPIC 5 — Shopping list (2.8)
| ID | User story / règle | Statut |
|---|---|---|
| US-60 | Modèle `ShoppingItem` (nom, quantité, heure d'arrivée) avec unicité `(event_id, name)` | ✅ |
| US-61 | Articles gérés par les participants si l'option est activée ; doublon (insensible à la casse) → 409 | ✅ |

## EPIC 6 — Covoiturage (bonus)
| ID | User story / règle | Statut |
|---|---|---|
| US-70 | Modèles `Carpool` (départ, heure, prix, places, écart max) et `CarpoolBooking` | ✅ |
| US-71 | Trajets : créer, lire, modifier, supprimer si l'option est activée ; réservation et annulation de places ; trajet complet → 409 | ✅ |

## EPIC 7 — Recherche & partage
| ID | Tâche | Statut |
|---|---|---|
| US-80 | Recherche `?q=` sur utilisateurs, groupes et événements, en respectant la visibilité | ✅ |
| US-81 | Liens de partage (Facebook, X, LinkedIn, WhatsApp, email) pour les événements publics | ✅ |
| US-82 | Pagination `skip` / `limit` sur les listes | ✅ |

## EPIC 8 — Qualité & sécurité
| ID | Tâche | Statut |
|---|---|---|
| Q-01 | Authentification JWT (`/auth/login`, `/auth/me`) ; fin des `creator_id` passés dans le corps des requêtes | ✅ |
| Q-02 | Tests pytest (39) dont le scénario complet de la collection | ✅ |
| Q-03 | Erreurs homogènes `{"detail": ...}` et codes 400 / 401 / 403 / 404 / 409 / 422 | ✅ |

## EPIC 9 — Livrables du rendu
| ID | Tâche | Statut |
|---|---|---|
| L-01 | Collection Postman : 132 requêtes avec description, URL, corps et exemple de réponse réelle | ✅ |
| L-02 | **Publier la documentation Postman et mettre l'URL dans le README** | ⏳ manuel (procédure dans le README) |
| L-03 | Collection exportée dans `docs/postman/` + `docs/openapi.json` + `docs/API.md` | ✅ |
| L-04 | README : stack, installation, tests, architecture, règles d'accès | ✅ |
| L-05 | Schéma Mermaid complet et aligné sur le code | ✅ |
| L-06 | Données de démo (`python -m scripts.seed --reset`) | ✅ |

## EPIC 10 — TP API & Sécurité (compte rendu : [`SECURITE.md`](SECURITE.md))
| ID | Étape du TP | Statut |
|---|---|---|
| S-01 | En-têtes HTTP de sécurité (équivalent Helmet) + CORS limité aux origines autorisées | ✅ |
| S-02 | JWT : signature, émetteur, expiration, algorithme imposé ; messages clairs (manquant / invalide / expiré) | ✅ |
| S-03 | Validation et assainissement des entrées (Pydantic) : champs inconnus refusés, formats, longueurs, mot de passe fort, erreurs détaillées | ✅ |
| S-04 | Rate limiting : 100 requêtes / heure par utilisateur, 5 connexions / minute par IP | ✅ |
| S-05 | HTTPS avec certificat auto-signé (`python -m scripts.serve`) | ✅ |
| S-06 | Gestion des erreurs sans fuite d'information (traces et SQL dans les journaux seulement) | ✅ |
| S-07 | Audit `pip-audit` (0 vulnérabilité) et paquets à la dernière version | ✅ |
| S-08 | 25 tests de sécurité (`tests/test_security.py`) | ✅ |
