# Backlog — reste à réaliser (My Social Networks API v2.0.0)

> Établi le 08/12/2026 à partir du sujet PDF et de l'état du dépôt (commit `0ab516f`).
> Priorité : **P0** = bloquant pour le rendu · **P1** = exigé par le cahier des charges · **P2** = bonus / qualité.
> Taille : S (< 1 h) · M (1–3 h) · L (> 3 h).

## Déjà fait
Utilisateurs, groupes et événements, avec leurs routes de création, lecture, modification, suppression et recherche · invitation automatique des membres d'un groupe à ses événements · schéma Mermaid · specs pour les Sprints 1 et 2.

---

## EPIC 0 — Corrections du socle (P0)
| ID | Tâche | Taille |
|---|---|---|
| T-01 | `app/main.py` : inclure chaque routeur **une seule fois** (supprime les « Duplicate Operation ID ») | S |
| T-02 | Réencoder `requirements.txt` en UTF-8 (actuellement UTF-16, `pip install -r` peut échouer) | S |
| T-03 | Ajouter à `Event` les champs `has_shopping_list`, `has_carpooling`, `has_ticketing` (présents dans le schéma, absents du modèle) | S |
| T-04 | Événement : gérer **plusieurs organisateurs** (ajouter/retirer, interdire de retirer le dernier) | M |
| T-05 | Protéger l'accès : événement privé visible des seuls invités, groupe privé/secret réservé aux membres (lecture du détail et des listes) | M |
| T-06 | Respecter `allow_member_posts` du groupe (utilisé par les fils de discussion) | S |
| T-07 | Hash du mot de passe : remplacer SHA-256 sans sel par bcrypt/argon2 (`passlib`) | S |
| T-08 | Fichier `docs/Spécifications Fonctionnelles & Endpoints (Sprint 1)` : renommer en `.md` ou le fusionner avec `specifications.md` | S |

## EPIC 1 — Fils de discussion (2.4) (P1)
| ID | User story / règle | Taille |
|---|---|---|
| US-20 | Modèles `Thread`, `Message`, `MessageComment` + schémas Pydantic | M |
| US-21 | Création, lecture, modification, suppression et liste des fils ; un fil est lié **soit** à un groupe, **soit** à un événement (XOR → `400` si 0 ou 2 liens) | M |
| US-22 | Fil automatique à la création d'un groupe (cahier des charges 1.2) | S |
| US-23 | Messages : créer, lister, modifier, supprimer — réservé aux membres du groupe ou aux participants de l'événement (`403` sinon) | M |
| US-24 | Commentaires sur un message : créer, lister, modifier, supprimer — réservé aux membres ou participants | M |
| US-25 | Seul l'auteur ou un admin/organisateur modifie ou supprime un message ou un commentaire | S |

## EPIC 2 — Albums photo (2.5) (P1)
| ID | User story / règle | Taille |
|---|---|---|
| US-30 | Modèles `PhotoAlbum`, `Photo`, `PhotoComment` | S |
| US-31 | Albums d'un événement : créer, lire, modifier, supprimer (`/events/{id}/albums`) | M |
| US-32 | Photos : ajout (URL) **uniquement par un participant** de l'événement ; lister, supprimer | M |
| US-33 | Commentaires de photo par les participants : créer, lister, modifier, supprimer | M |

## EPIC 3 — Sondages (2.6) (P1)
| ID | User story / règle | Taille |
|---|---|---|
| US-40 | Modèles `Poll`, `PollQuestion`, `PollOption`, `PollVote` | M |
| US-41 | Sondages : créer, lire, modifier, supprimer — **seulement par un organisateur** ; un sondage a au moins une question, chacune avec au moins deux réponses possibles | M |
| US-42 | Vote par un participant : **une seule réponse par question** (contrainte unique `question_id + user_id`, `409` en cas de doublon) ; l'option doit appartenir à la question | M |
| US-43 | Endpoint de résultats (nombre de votes par option) | S |

## EPIC 4 — Billetterie (2.7) (P1)
| ID | User story / règle | Taille |
|---|---|---|
| US-50 | Modèles `TicketType` (nom, montant, quantité) et `Ticket` (type, nom, prénom, adresse complète, date d'achat) | S |
| US-51 | Types de billets : créer, lire, modifier, supprimer — par un organisateur, **sur un événement public avec billetterie activée** uniquement | M |
| US-52 | Achat d'un billet : refusé si le stock est épuisé (`409`) ; **1 seul billet par personne extérieure** (dédoublonnage par email ou nom, prénom et adresse) | M |
| US-53 | Liste des billets vendus (organisateur), annulation d'un billet (remise en stock) | S |

## EPIC 5 — Shopping list (2.8) (P1)
| ID | User story / règle | Taille |
|---|---|---|
| US-60 | Modèle `ShoppingItem` (nom, quantité, heure d'arrivée, user, event) + **unicité `(event_id, nom)`** | S |
| US-61 | Articles : créer, lire, modifier, supprimer — seulement si `has_shopping_list` est activé (`400` sinon), par un participant ; `409` si l'article existe déjà pour l'événement | M |

## EPIC 6 — Covoiturage (3, bonus) (P2)
| ID | User story / règle | Taille |
|---|---|---|
| US-70 | Modèle `Carpool` (lieu de départ, heure de départ, prix, places, écart max en minutes) + réservations de places | M |
| US-71 | Trajets : créer, lire, modifier, supprimer — seulement si `has_carpooling` est activé ; réserver ou annuler une place (refusé quand il n'y a plus de place) | M |

## EPIC 7 — Recherche & partage (P2)
| ID | Tâche | Taille |
|---|---|---|
| US-80 | Recherche `?q=` sur événements en respectant la visibilité (déjà partielle sur users/groups) | S |
| US-81 | Lien de partage d'un événement d'un groupe public, pour les autres réseaux sociaux (cahier des charges 1.2) | S |
| US-82 | Pagination (`skip`/`limit`) homogène sur toutes les listes | S |

## EPIC 8 — Qualité & sécurité (P1)
| ID | Tâche | Taille |
|---|---|---|
| Q-01 | Authentification JWT (`/auth/login`) + dépendance `get_current_user` à la place des `creator_id` / `organizer_id` passés dans le body | L |
| Q-02 | Tests `pytest` + `TestClient` (base SQLite en mémoire) : un fichier par module, cas nominaux et règles métier | L |
| Q-03 | Gestion d'erreurs homogène (format `{"detail": ...}`, codes 400/401/403/404/409) | S |

## EPIC 9 — Livrables du rendu (P0)
| ID | Tâche | Taille |
|---|---|---|
| L-01 | **Collection Postman** pour toutes les routes : URL, explication fonctionnelle et exemples de réponse pour chacune | L |
| L-02 | **Publier la documentation Postman** et mettre son URL dans le README | S |
| L-03 | Exporter la collection dans le dépôt (`docs/postman/*.json`) | S |
| L-04 | README : finir « Stack technique » (FastAPI / SQLite), installation complète (venv, `pip install`, `uvicorn app.main:app --reload`), lien Swagger `/docs` | S |
| L-05 | Compléter le schéma Mermaid : tables `SHOPPING_ITEMS`, `CARPOOLS`, `CARPOOL_BOOKINGS` | S |
| L-06 | Données de démo (`seed.py`) pour la démonstration | S |

---

## Ordre de réalisation proposé
1. **Sprint 2a** : EPIC 0, puis EPIC 1 (discussions) et EPIC 2 (albums)
2. **Sprint 2b** : EPIC 3 (sondages), EPIC 4 (billetterie), EPIC 5 (shopping list)
3. **Sprint 3** : Q-02 (tests), EPIC 9 (Postman et README), puis Q-01 (authentification) et EPIC 6/7 s'il reste du temps
