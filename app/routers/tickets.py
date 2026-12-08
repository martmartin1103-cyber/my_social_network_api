"""Billetterie des événements publics : types de billets en quantité limitée, 1 billet par personne."""
from typing import List

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import (
    bad_request,
    conflict,
    get_current_user,
    get_event_or_404,
    not_found,
    require_event_manager,
)
from app.models import Event, EventVisibility, Ticket, TicketType, User
from app.schemas import (
    TicketPurchase,
    TicketResponse,
    TicketTypeCreate,
    TicketTypeResponse,
    TicketTypeUpdate,
    TicketUpdate,
)

router = APIRouter(prefix="/api/v1", tags=["Ticketing"])


def _sold(db: Session, ticket_type_id: int) -> int:
    return db.query(Ticket).filter(Ticket.ticket_type_id == ticket_type_id).count()


def _type_response(db: Session, tt: TicketType) -> TicketTypeResponse:
    sold = _sold(db, tt.id)
    return TicketTypeResponse(
        id=tt.id,
        event_id=tt.event_id,
        name=tt.name,
        price=tt.price,
        quantity=tt.quantity,
        sold=sold,
        remaining=max(tt.quantity - sold, 0),
    )


def _get_ticketing_event(db: Session, event_id: int) -> Event:
    """Événement public avec billetterie activée (accessible sans compte)."""
    event = db.get(Event, event_id)
    if event is None or event.visibility != EventVisibility.public:
        raise not_found("Événement")
    if not event.has_ticketing:
        raise bad_request("La billetterie n'est pas activée pour cet événement.")
    return event


def _get_managed_ticket_type(db: Session, ticket_type_id: int, user: User) -> TicketType:
    tt = db.get(TicketType, ticket_type_id)
    if tt is None:
        raise not_found("Type de billet")
    require_event_manager(db, get_event_or_404(db, tt.event_id, user), user)
    return tt


def _get_managed_ticket(db: Session, ticket_id: int, user: User) -> Ticket:
    ticket = db.get(Ticket, ticket_id)
    if ticket is None:
        raise not_found("Billet")
    require_event_manager(db, get_event_or_404(db, ticket.event_id, user), user)
    return ticket


# --------------------------------------------------------------------------
# Types de billets
# --------------------------------------------------------------------------
@router.post(
    "/events/{event_id}/ticket-types",
    response_model=TicketTypeResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Créer un type de billet (organisateur)",
)
def create_ticket_type(
    event_id: int,
    payload: TicketTypeCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    event = get_event_or_404(db, event_id, current_user)
    require_event_manager(db, event, current_user)
    if event.visibility != EventVisibility.public:
        raise bad_request("La billetterie n'est possible que pour un événement public.")
    if not event.has_ticketing:
        raise bad_request("La billetterie n'est pas activée pour cet événement.")
    tt = TicketType(event_id=event_id, **payload.model_dump())
    db.add(tt)
    db.commit()
    db.refresh(tt)
    return _type_response(db, tt)


@router.get(
    "/events/{event_id}/ticket-types",
    response_model=List[TicketTypeResponse],
    summary="Types de billets disponibles (public)",
)
def list_ticket_types(event_id: int, db: Session = Depends(get_db)):
    """Accessible sans authentification : billetterie ouverte aux personnes extérieures."""
    _get_ticketing_event(db, event_id)
    types = db.query(TicketType).filter(TicketType.event_id == event_id).order_by(TicketType.id).all()
    return [_type_response(db, tt) for tt in types]


@router.get("/ticket-types/{ticket_type_id}", response_model=TicketTypeResponse, summary="Détail d'un type de billet")
def get_ticket_type(ticket_type_id: int, db: Session = Depends(get_db)):
    tt = db.get(TicketType, ticket_type_id)
    if tt is None:
        raise not_found("Type de billet")
    _get_ticketing_event(db, tt.event_id)
    return _type_response(db, tt)


@router.put("/ticket-types/{ticket_type_id}", response_model=TicketTypeResponse, summary="Modifier un type de billet")
def update_ticket_type(
    ticket_type_id: int,
    payload: TicketTypeUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    tt = _get_managed_ticket_type(db, ticket_type_id, current_user)
    data = payload.model_dump(exclude_unset=True)
    if "quantity" in data and data["quantity"] < _sold(db, tt.id):
        raise bad_request("La quantité ne peut pas être inférieure au nombre de billets déjà vendus.")
    for field, value in data.items():
        setattr(tt, field, value)
    db.commit()
    db.refresh(tt)
    return _type_response(db, tt)


@router.delete(
    "/ticket-types/{ticket_type_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Supprimer un type de billet",
)
def delete_ticket_type(
    ticket_type_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    tt = _get_managed_ticket_type(db, ticket_type_id, current_user)
    if _sold(db, tt.id):
        raise conflict("Des billets de ce type ont déjà été vendus : suppression impossible.")
    db.delete(tt)
    db.commit()


# --------------------------------------------------------------------------
# Billets
# --------------------------------------------------------------------------
@router.post(
    "/events/{event_id}/tickets",
    response_model=TicketResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Acheter un billet (sans compte)",
)
def buy_ticket(event_id: int, payload: TicketPurchase, db: Session = Depends(get_db)):
    """
    * Accessible sans authentification (personne extérieure).
    * 409 si le type de billet est épuisé.
    * 409 si cette personne (même email) possède déjà un billet pour l'événement.
    """
    _get_ticketing_event(db, event_id)
    tt = db.get(TicketType, payload.ticket_type_id)
    if tt is None or tt.event_id != event_id:
        raise not_found("Type de billet")
    email = payload.email.lower()
    if db.query(Ticket).filter(Ticket.event_id == event_id, Ticket.buyer_email == email).first():
        raise conflict("Cette personne possède déjà un billet pour cet événement (1 billet maximum).")
    if _sold(db, tt.id) >= tt.quantity:
        raise conflict("Ce type de billet est épuisé.")
    data = payload.model_dump(exclude={"email", "ticket_type_id"})
    ticket = Ticket(event_id=event_id, ticket_type_id=tt.id, buyer_email=email, **data)
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    return ticket


@router.get("/events/{event_id}/tickets", response_model=List[TicketResponse], summary="Billets vendus (organisateur)")
def list_tickets(event_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    event = get_event_or_404(db, event_id, current_user)
    require_event_manager(db, event, current_user)
    return db.query(Ticket).filter(Ticket.event_id == event_id).order_by(Ticket.id).all()


@router.get("/tickets/{ticket_id}", response_model=TicketResponse, summary="Détail d'un billet (organisateur)")
def get_ticket(ticket_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return _get_managed_ticket(db, ticket_id, current_user)


@router.put("/tickets/{ticket_id}", response_model=TicketResponse, summary="Corriger les données d'un acheteur")
def update_ticket(
    ticket_id: int,
    payload: TicketUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ticket = _get_managed_ticket(db, ticket_id, current_user)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(ticket, field, value)
    db.commit()
    db.refresh(ticket)
    return ticket


@router.delete("/tickets/{ticket_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Annuler un billet")
def cancel_ticket(ticket_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Le billet annulé est remis en vente."""
    ticket = _get_managed_ticket(db, ticket_id, current_user)
    db.delete(ticket)
    db.commit()
