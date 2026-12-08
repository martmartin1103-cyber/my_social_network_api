"""Covoiturage (bonus) : trajets proposés par les participants et réservation de places."""
from typing import List

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import (
    bad_request,
    can_manage_event,
    conflict,
    forbidden,
    get_current_user,
    get_event_or_404,
    not_found,
    require_event_participant,
)
from app.models import Carpool, CarpoolBooking, Event, User
from app.schemas import CarpoolBookingResponse, CarpoolCreate, CarpoolResponse, CarpoolUpdate

router = APIRouter(prefix="/api/v1", tags=["Carpooling"])


def _require_enabled(event: Event) -> None:
    if not event.has_carpooling:
        raise bad_request("Le covoiturage n'est pas activé pour cet événement.")


def _passengers(db: Session, carpool_id: int) -> list[int]:
    return [
        uid
        for (uid,) in db.query(CarpoolBooking.user_id)
        .filter(CarpoolBooking.carpool_id == carpool_id)
        .order_by(CarpoolBooking.booked_at)
    ]


def _response(db: Session, carpool: Carpool) -> CarpoolResponse:
    passengers = _passengers(db, carpool.id)
    return CarpoolResponse(
        id=carpool.id,
        event_id=carpool.event_id,
        driver_id=carpool.driver_id,
        departure_location=carpool.departure_location,
        departure_time=carpool.departure_time,
        price=carpool.price,
        seats=carpool.seats,
        max_detour_minutes=carpool.max_detour_minutes,
        remaining_seats=max(carpool.seats - len(passengers), 0),
        passenger_ids=passengers,
        created_at=carpool.created_at,
    )


def _get_carpool(db: Session, carpool_id: int, user: User) -> tuple[Carpool, Event]:
    carpool = db.get(Carpool, carpool_id)
    if carpool is None:
        raise not_found("Trajet")
    return carpool, get_event_or_404(db, carpool.event_id, user)


@router.get("/events/{event_id}/carpools", response_model=List[CarpoolResponse], summary="Trajets proposés")
def list_carpools(event_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    event = get_event_or_404(db, event_id, current_user)
    _require_enabled(event)
    carpools = db.query(Carpool).filter(Carpool.event_id == event_id).order_by(Carpool.departure_time).all()
    return [_response(db, c) for c in carpools]


@router.post(
    "/events/{event_id}/carpools",
    response_model=CarpoolResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Proposer un trajet",
)
def create_carpool(
    event_id: int,
    payload: CarpoolCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    event = get_event_or_404(db, event_id, current_user)
    _require_enabled(event)
    require_event_participant(db, event, current_user)
    if payload.departure_time >= event.end_date:
        raise bad_request("Le départ doit avoir lieu avant la fin de l'événement.")
    carpool = Carpool(event_id=event_id, driver_id=current_user.id, **payload.model_dump())
    db.add(carpool)
    db.commit()
    db.refresh(carpool)
    return _response(db, carpool)


@router.get("/carpools/{carpool_id}", response_model=CarpoolResponse, summary="Détail d'un trajet")
def get_carpool(carpool_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return _response(db, _get_carpool(db, carpool_id, current_user)[0])


@router.put("/carpools/{carpool_id}", response_model=CarpoolResponse, summary="Modifier un trajet (conducteur)")
def update_carpool(
    carpool_id: int,
    payload: CarpoolUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    carpool, _ = _get_carpool(db, carpool_id, current_user)
    if carpool.driver_id != current_user.id:
        raise forbidden("Seul le conducteur peut modifier ce trajet.")
    data = payload.model_dump(exclude_unset=True)
    if "seats" in data and data["seats"] < len(_passengers(db, carpool.id)):
        raise bad_request("Le nombre de places ne peut pas être inférieur au nombre de passagers déjà inscrits.")
    for field, value in data.items():
        setattr(carpool, field, value)
    db.commit()
    db.refresh(carpool)
    return _response(db, carpool)


@router.delete("/carpools/{carpool_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Supprimer un trajet")
def delete_carpool(carpool_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    carpool, event = _get_carpool(db, carpool_id, current_user)
    if carpool.driver_id != current_user.id and not can_manage_event(db, event, current_user.id):
        raise forbidden("Seul le conducteur ou un organisateur peut supprimer ce trajet.")
    db.delete(carpool)
    db.commit()


@router.post(
    "/carpools/{carpool_id}/bookings",
    response_model=CarpoolBookingResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Réserver une place",
)
def book_seat(carpool_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    carpool, event = _get_carpool(db, carpool_id, current_user)
    require_event_participant(db, event, current_user)
    if carpool.driver_id == current_user.id:
        raise bad_request("Le conducteur ne peut pas réserver une place dans son propre trajet.")
    passengers = _passengers(db, carpool.id)
    if current_user.id in passengers:
        raise conflict("Vous avez déjà réservé une place dans ce trajet.")
    if len(passengers) >= carpool.seats:
        raise conflict("Ce trajet est complet.")
    booking = CarpoolBooking(carpool_id=carpool.id, user_id=current_user.id)
    db.add(booking)
    db.commit()
    db.refresh(booking)
    return booking


@router.delete(
    "/carpools/{carpool_id}/bookings/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Annuler une réservation",
)
def cancel_booking(
    carpool_id: int,
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Le passager annule sa place, ou le conducteur retire un passager."""
    carpool, _ = _get_carpool(db, carpool_id, current_user)
    if current_user.id not in (user_id, carpool.driver_id):
        raise forbidden("Seul le passager ou le conducteur peut annuler cette réservation.")
    booking = db.get(CarpoolBooking, (carpool_id, user_id))
    if booking is None:
        raise not_found("Réservation")
    db.delete(booking)
    db.commit()
