"""Shopping list : ce que chaque participant apporte. Chaque chose est unique par événement."""
from typing import List

from fastapi import APIRouter, Depends, status
from sqlalchemy import func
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
from app.models import Event, ShoppingItem, User
from app.schemas import ShoppingItemCreate, ShoppingItemResponse, ShoppingItemUpdate

router = APIRouter(prefix="/api/v1", tags=["Shopping list"])


def _require_enabled(event: Event) -> None:
    if not event.has_shopping_list:
        raise bad_request("La shopping list n'est pas activée pour cet événement.")


def _check_unique_name(db: Session, event_id: int, name: str, exclude_id: int | None = None) -> None:
    query = db.query(ShoppingItem).filter(
        ShoppingItem.event_id == event_id, func.lower(ShoppingItem.name) == name.strip().lower()
    )
    if exclude_id is not None:
        query = query.filter(ShoppingItem.id != exclude_id)
    if query.first():
        raise conflict(f"« {name.strip()} » est déjà apporté par quelqu'un pour cet événement.")


def _get_item(db: Session, item_id: int, user: User) -> tuple[ShoppingItem, Event]:
    item = db.get(ShoppingItem, item_id)
    if item is None:
        raise not_found("Article")
    return item, get_event_or_404(db, item.event_id, user)


@router.get(
    "/events/{event_id}/shopping-items",
    response_model=List[ShoppingItemResponse],
    summary="Shopping list d'un événement",
)
def list_items(event_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    event = get_event_or_404(db, event_id, current_user)
    _require_enabled(event)
    return db.query(ShoppingItem).filter(ShoppingItem.event_id == event_id).order_by(ShoppingItem.id).all()


@router.post(
    "/events/{event_id}/shopping-items",
    response_model=ShoppingItemResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Indiquer ce que j'apporte",
)
def add_item(
    event_id: int,
    payload: ShoppingItemCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """409 si cette chose est déjà apportée (comparaison insensible à la casse)."""
    event = get_event_or_404(db, event_id, current_user)
    _require_enabled(event)
    require_event_participant(db, event, current_user)
    _check_unique_name(db, event_id, payload.name)
    item = ShoppingItem(
        event_id=event_id,
        user_id=current_user.id,
        name=payload.name.strip(),
        quantity=payload.quantity,
        arrival_time=payload.arrival_time,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.get("/shopping-items/{item_id}", response_model=ShoppingItemResponse, summary="Détail d'un article")
def get_item(item_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return _get_item(db, item_id, current_user)[0]


@router.put("/shopping-items/{item_id}", response_model=ShoppingItemResponse, summary="Modifier un article")
def update_item(
    item_id: int,
    payload: ShoppingItemUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    item, _ = _get_item(db, item_id, current_user)
    if item.user_id != current_user.id:
        raise forbidden("Seule la personne qui apporte cet article peut le modifier.")
    data = payload.model_dump(exclude_unset=True)
    if "name" in data:
        _check_unique_name(db, item.event_id, data["name"], exclude_id=item.id)
        data["name"] = data["name"].strip()
    for field, value in data.items():
        setattr(item, field, value)
    db.commit()
    db.refresh(item)
    return item


@router.delete("/shopping-items/{item_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Supprimer un article")
def delete_item(item_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    item, event = _get_item(db, item_id, current_user)
    if item.user_id != current_user.id and not can_manage_event(db, event, current_user.id):
        raise forbidden("Seul l'auteur ou un organisateur peut supprimer cet article.")
    db.delete(item)
    db.commit()
