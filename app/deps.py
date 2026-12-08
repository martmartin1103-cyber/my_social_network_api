"""Dépendances partagées : utilisateur connecté, pagination et règles d'accès."""
from dataclasses import dataclass

from fastapi import Depends, HTTPException, Query, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    Event,
    EventParticipant,
    EventRole,
    EventVisibility,
    Group,
    GroupMember,
    GroupRole,
    GroupType,
    InvitationStatus,
    User,
)
from app.security import TokenError, decode_access_token

bearer_scheme = HTTPBearer(auto_error=False, description="Jeton obtenu via POST /api/v1/auth/login")


# --------------------------------------------------------------------------
# Erreurs
# --------------------------------------------------------------------------
def not_found(what: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{what} introuvable.")


def forbidden(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=detail)


def bad_request(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail)


def conflict(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


# --------------------------------------------------------------------------
# Authentification
# --------------------------------------------------------------------------
def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Middleware JWT : vérifie l'en-tête `Authorization: Bearer <jeton>` avant d'accéder à la route."""
    if credentials is None:
        raise _unauthorized("Jeton manquant : envoyez l'en-tête « Authorization: Bearer <jeton> ».")
    try:
        user_id = decode_access_token(credentials.credentials)
    except TokenError as exc:
        raise _unauthorized(exc.message) from None
    user = db.get(User, user_id)
    if user is None:  # compte supprimé depuis l'émission du jeton
        raise _unauthorized("Jeton invalide.")
    return user


# --------------------------------------------------------------------------
# Pagination
# --------------------------------------------------------------------------
@dataclass
class Pagination:
    skip: int
    limit: int


def pagination(
    skip: int = Query(0, ge=0, description="Nombre d'éléments à ignorer"),
    limit: int = Query(50, ge=1, le=200, description="Nombre maximum d'éléments retournés"),
) -> Pagination:
    return Pagination(skip=skip, limit=limit)


# --------------------------------------------------------------------------
# Groupes
# --------------------------------------------------------------------------
def get_membership(db: Session, group_id: int, user_id: int) -> GroupMember | None:
    return db.get(GroupMember, (group_id, user_id))


def is_group_admin(db: Session, group_id: int, user_id: int) -> bool:
    m = get_membership(db, group_id, user_id)
    return m is not None and m.role == GroupRole.admin


def get_group_or_404(db: Session, group_id: int, user: User) -> Group:
    """Un groupe secret n'existe pas (404) pour qui n'en est pas membre."""
    group = db.get(Group, group_id)
    if group is None:
        raise not_found("Groupe")
    if group.group_type == GroupType.secret and get_membership(db, group_id, user.id) is None:
        raise not_found("Groupe")
    return group


def require_group_content_access(db: Session, group: Group, user: User) -> GroupMember | None:
    """Contenu (membres, événements, discussions) : public = tous, privé/secret = membres."""
    membership = get_membership(db, group.id, user.id)
    if group.group_type != GroupType.public and membership is None:
        raise forbidden("Ce groupe est réservé à ses membres.")
    return membership


def require_group_admin(db: Session, group: Group, user: User) -> None:
    if not is_group_admin(db, group.id, user.id):
        raise forbidden("Action réservée aux administrateurs du groupe.")


# --------------------------------------------------------------------------
# Événements
# --------------------------------------------------------------------------
def get_participation(db: Session, event_id: int, user_id: int) -> EventParticipant | None:
    return db.get(EventParticipant, (event_id, user_id))


def is_organizer(db: Session, event: Event, user_id: int) -> bool:
    p = get_participation(db, event.id, user_id)
    return p is not None and p.role == EventRole.organizer


def can_manage_event(db: Session, event: Event, user_id: int) -> bool:
    """Organisateur de l'événement ou administrateur du groupe de l'événement."""
    if is_organizer(db, event, user_id):
        return True
    return event.group_id is not None and is_group_admin(db, event.group_id, user_id)


def is_active_participant(db: Session, event: Event, user_id: int) -> bool:
    """Organisateur ou participant n'ayant pas décliné l'invitation."""
    p = get_participation(db, event.id, user_id)
    return p is not None and p.status != InvitationStatus.declined


def can_view_event(db: Session, event: Event, user_id: int) -> bool:
    if get_participation(db, event.id, user_id) is not None:
        return True
    if event.group_id is not None:
        group = db.get(Group, event.group_id)
        is_member = get_membership(db, event.group_id, user_id) is not None
        if group.group_type != GroupType.public and not is_member:
            return False
        if is_member:
            return True
    return event.visibility == EventVisibility.public


def get_event_or_404(db: Session, event_id: int, user: User) -> Event:
    """Un événement privé n'est visible que des invités (404 pour les autres)."""
    event = db.get(Event, event_id)
    if event is None or not can_view_event(db, event, user.id):
        raise not_found("Événement")
    return event


def require_event_manager(db: Session, event: Event, user: User) -> None:
    if not can_manage_event(db, event, user.id):
        raise forbidden("Action réservée aux organisateurs de l'événement.")


def require_event_participant(db: Session, event: Event, user: User) -> None:
    if not is_active_participant(db, event, user.id):
        raise forbidden("Action réservée aux participants de l'événement.")
