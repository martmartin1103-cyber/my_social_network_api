import os
from typing import Iterable, List, Optional
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import (
    Pagination,
    bad_request,
    can_manage_event,
    conflict,
    forbidden,
    get_current_user,
    get_event_or_404,
    get_group_or_404,
    get_membership,
    get_participation,
    not_found,
    pagination,
    require_event_manager,
    require_group_content_access,
)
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
from app.schemas import (
    EventCreate,
    EventParticipantAdd,
    EventParticipantResponse,
    EventParticipantUpdate,
    EventResponse,
    EventUpdate,
    ShareLinksResponse,
)

router = APIRouter(prefix="/api/v1", tags=["Events"])

PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "https://mysocialnetwork.example.com")


def _check_users_exist(db: Session, user_ids: Iterable[int]) -> None:
    ids = set(user_ids)
    if not ids:
        return
    found = {uid for (uid,) in db.query(User.id).filter(User.id.in_(ids))}
    missing = ids - found
    if missing:
        raise not_found(f"Utilisateur(s) {sorted(missing)}")


def _create_event(db: Session, payload: EventCreate, creator: User, group: Optional[Group]) -> Event:
    _check_users_exist(db, payload.organizer_ids + payload.participant_ids)
    data = payload.model_dump(exclude={"organizer_ids", "participant_ids"})
    event = Event(**data, group_id=group.id if group else None)
    db.add(event)
    db.flush()

    # Rôles : le créateur et les co-organisateurs sont organisateurs (acceptés)
    roles: dict[int, tuple[EventRole, InvitationStatus]] = {}
    if group is not None:
        # Invitation automatique de tous les membres du groupe en un clic
        for (uid,) in db.query(GroupMember.user_id).filter(GroupMember.group_id == group.id):
            roles[uid] = (EventRole.participant, InvitationStatus.pending)
    for uid in payload.participant_ids:
        roles[uid] = (EventRole.participant, InvitationStatus.pending)
    for uid in payload.organizer_ids:
        roles[uid] = (EventRole.organizer, InvitationStatus.accepted)
    roles[creator.id] = (EventRole.organizer, InvitationStatus.accepted)

    db.add_all(
        EventParticipant(event_id=event.id, user_id=uid, role=role, status=st) for uid, (role, st) in roles.items()
    )
    db.commit()
    db.refresh(event)
    return event


# --------------------------------------------------------------------------
# Événements
# --------------------------------------------------------------------------
@router.post("/events", response_model=EventResponse, status_code=status.HTTP_201_CREATED, summary="Créer un événement")
def create_event(event: EventCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Le créateur devient organisateur. `organizer_ids` / `participant_ids` permettent d'inviter directement."""
    return _create_event(db, event, current_user, group=None)


@router.post(
    "/groups/{group_id}/events",
    response_model=EventResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Créer un événement dans un groupe (invite tous les membres)",
)
def create_group_event(
    group_id: int,
    event: EventCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    group = get_group_or_404(db, group_id, current_user)
    membership = get_membership(db, group_id, current_user.id)
    if membership is None:
        raise forbidden("Vous devez être membre du groupe pour y créer un événement.")
    if not group.allow_member_events and membership.role != GroupRole.admin:
        raise forbidden("Seuls les administrateurs peuvent créer un événement dans ce groupe.")
    return _create_event(db, event, current_user, group=group)


@router.get("/events", response_model=List[EventResponse], summary="Rechercher des événements")
def search_events(
    q: Optional[str] = Query(None, description="Recherche dans le nom, le lieu ou la description"),
    page: Pagination = Depends(pagination),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Événements publics hors groupes privés/secrets, plus ceux auxquels l'utilisateur est invité."""
    mine = db.query(EventParticipant.event_id).filter(EventParticipant.user_id == current_user.id)
    hidden_groups = db.query(Group.id).filter(Group.group_type != GroupType.public)
    visible_public = (Event.visibility == EventVisibility.public) & (
        Event.group_id.is_(None) | Event.group_id.not_in(hidden_groups)
    )
    query = db.query(Event).filter(or_(visible_public, Event.id.in_(mine)))
    if q:
        p = f"%{q}%"
        query = query.filter(or_(Event.name.ilike(p), Event.location.ilike(p), Event.description.ilike(p)))
    return query.order_by(Event.start_date).offset(page.skip).limit(page.limit).all()


@router.get("/groups/{group_id}/events", response_model=List[EventResponse], summary="Événements d'un groupe")
def list_group_events(group_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    group = get_group_or_404(db, group_id, current_user)
    membership = require_group_content_access(db, group, current_user)
    query = db.query(Event).filter(Event.group_id == group_id)
    if membership is None:  # non-membre d'un groupe public : événements publics ou invités
        mine = db.query(EventParticipant.event_id).filter(EventParticipant.user_id == current_user.id)
        query = query.filter(or_(Event.visibility == EventVisibility.public, Event.id.in_(mine)))
    return query.order_by(Event.start_date).all()


@router.get("/events/{event_id}", response_model=EventResponse, summary="Détail d'un événement")
def get_event(event_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return get_event_or_404(db, event_id, current_user)


@router.put("/events/{event_id}", response_model=EventResponse, summary="Modifier un événement (organisateur)")
def update_event(
    event_id: int,
    event_update: EventUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    event = get_event_or_404(db, event_id, current_user)
    require_event_manager(db, event, current_user)

    data = event_update.model_dump(exclude_unset=True)
    start = data.get("start_date", event.start_date)
    end = data.get("end_date", event.end_date)
    if end <= start:
        raise bad_request("La date de fin doit être postérieure à la date de début.")
    visibility = data.get("visibility", event.visibility)
    has_ticketing = data.get("has_ticketing", event.has_ticketing)
    if has_ticketing and visibility != EventVisibility.public:
        raise bad_request("La billetterie n'est possible que pour un événement public.")

    for field, value in data.items():
        setattr(event, field, value)
    db.commit()
    db.refresh(event)
    return event


@router.delete("/events/{event_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Supprimer un événement")
def delete_event(event_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    event = get_event_or_404(db, event_id, current_user)
    require_event_manager(db, event, current_user)
    db.delete(event)
    db.commit()


@router.get("/events/{event_id}/share", response_model=ShareLinksResponse, summary="Liens de partage (réseaux sociaux)")
def share_event(event_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Réservé aux organisateurs, pour un événement public hors groupe ou dans un groupe public."""
    event = get_event_or_404(db, event_id, current_user)
    require_event_manager(db, event, current_user)
    if event.visibility != EventVisibility.public:
        raise bad_request("Seul un événement public peut être partagé.")
    if event.group_id is not None and db.get(Group, event.group_id).group_type != GroupType.public:
        raise bad_request("Seuls les événements des groupes publics peuvent être partagés.")
    url = f"{PUBLIC_BASE_URL}/events/{event.id}"
    u, t = quote(url, safe=""), quote(event.name, safe="")
    return ShareLinksResponse(
        event_id=event.id,
        url=url,
        facebook=f"https://www.facebook.com/sharer/sharer.php?u={u}",
        x=f"https://twitter.com/intent/tweet?url={u}&text={t}",
        linkedin=f"https://www.linkedin.com/sharing/share-offsite/?url={u}",
        whatsapp=f"https://wa.me/?text={t}%20{u}",
        email=f"mailto:?subject={t}&body={u}",
    )


# --------------------------------------------------------------------------
# Participants & organisateurs
# --------------------------------------------------------------------------
def _organizer_count(db: Session, event_id: int) -> int:
    return (
        db.query(EventParticipant)
        .filter(EventParticipant.event_id == event_id, EventParticipant.role == EventRole.organizer)
        .count()
    )


@router.get(
    "/events/{event_id}/participants",
    response_model=List[EventParticipantResponse],
    summary="Lister organisateurs et participants",
)
def list_event_participants(
    event_id: int,
    role: Optional[EventRole] = Query(None, description="Filtrer par rôle"),
    status_filter: Optional[InvitationStatus] = Query(None, alias="status", description="Filtrer par statut"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    get_event_or_404(db, event_id, current_user)
    query = db.query(EventParticipant).filter(EventParticipant.event_id == event_id)
    if role:
        query = query.filter(EventParticipant.role == role)
    if status_filter:
        query = query.filter(EventParticipant.status == status_filter)
    return query.order_by(EventParticipant.invited_at).all()


@router.post(
    "/events/{event_id}/participants",
    response_model=EventParticipantResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Inviter un participant / ajouter un organisateur / s'inscrire",
)
def add_event_participant(
    event_id: int,
    participant: EventParticipantAdd,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    * Un organisateur invite n'importe qui (participant ou co-organisateur).
    * Un utilisateur peut s'inscrire seul à un événement **public** (participant, statut accepté).
    """
    event = get_event_or_404(db, event_id, current_user)
    if not db.get(User, participant.user_id):
        raise not_found("Utilisateur")
    if get_participation(db, event_id, participant.user_id):
        raise conflict("Cet utilisateur est déjà invité ou participant à l'événement.")

    if can_manage_event(db, event, current_user.id):
        st = InvitationStatus.accepted if participant.role == EventRole.organizer else InvitationStatus.pending
    elif (
        participant.user_id == current_user.id
        and participant.role == EventRole.participant
        and event.visibility == EventVisibility.public
    ):
        st = InvitationStatus.accepted
    else:
        raise forbidden("Seuls les organisateurs peuvent inviter à cet événement.")

    db_participant = EventParticipant(event_id=event_id, user_id=participant.user_id, role=participant.role, status=st)
    db.add(db_participant)
    db.commit()
    db.refresh(db_participant)
    return db_participant


@router.patch(
    "/events/{event_id}/participants/{user_id}",
    response_model=EventParticipantResponse,
    summary="Répondre à une invitation / changer un rôle",
)
def update_event_participant(
    event_id: int,
    user_id: int,
    payload: EventParticipantUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """L'invité modifie son `status` (accepted / declined). Un organisateur modifie le `role`."""
    event = get_event_or_404(db, event_id, current_user)
    participation = get_participation(db, event_id, user_id)
    if participation is None:
        raise not_found("Participant")

    if payload.status is not None:
        if user_id != current_user.id:
            raise forbidden("Seul l'invité peut répondre à son invitation.")
        if participation.role == EventRole.organizer and payload.status == InvitationStatus.declined:
            raise bad_request("Un organisateur ne peut pas décliner : retirez d'abord son rôle d'organisateur.")
        participation.status = payload.status

    if payload.role is not None and payload.role != participation.role:
        require_event_manager(db, event, current_user)
        if participation.role == EventRole.organizer and _organizer_count(db, event_id) <= 1:
            raise bad_request("L'événement doit conserver au moins un organisateur.")
        participation.role = payload.role
        if payload.role == EventRole.organizer:
            participation.status = InvitationStatus.accepted

    db.commit()
    db.refresh(participation)
    return participation


@router.delete(
    "/events/{event_id}/participants/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Retirer un participant / se désinscrire",
)
def remove_event_participant(
    event_id: int,
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    event = get_event_or_404(db, event_id, current_user)
    if user_id != current_user.id:
        require_event_manager(db, event, current_user)
    participation = get_participation(db, event_id, user_id)
    if participation is None:
        raise not_found("Participant")
    if participation.role == EventRole.organizer and _organizer_count(db, event_id) <= 1:
        raise bad_request("Impossible de retirer le dernier organisateur de l'événement.")
    db.delete(participation)
    db.commit()
