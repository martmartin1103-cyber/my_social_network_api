from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import Pagination, conflict, forbidden, get_current_user, not_found, pagination
from app.models import Event, EventParticipant, Group, GroupMember, User
from app.schemas import EventResponse, GroupResponse, UserCreate, UserResponse, UserUpdate
from app.security import hash_password

router = APIRouter(prefix="/api/v1/users", tags=["Users"])


def _check_unique(db: Session, email: Optional[str], username: Optional[str], exclude_id: Optional[int] = None):
    if email is not None:
        q = db.query(User).filter(User.email == email)
        if exclude_id:
            q = q.filter(User.id != exclude_id)
        if q.first():
            raise conflict("Un utilisateur avec cet email existe déjà.")
    if username is not None:
        q = db.query(User).filter(User.username == username)
        if exclude_id:
            q = q.filter(User.id != exclude_id)
        if q.first():
            raise conflict("Ce nom d'utilisateur est déjà pris.")


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED, summary="Créer un compte")
def create_user(user: UserCreate, db: Session = Depends(get_db)):
    """Inscription publique. L'email est unique (409 sinon)."""
    email = user.email.lower()
    _check_unique(db, email, user.username)
    data = user.model_dump(exclude={"password", "email"})
    db_user = User(**data, email=email, password_hash=hash_password(user.password))
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user


@router.get("", response_model=List[UserResponse], summary="Rechercher des utilisateurs")
def search_users(
    q: Optional[str] = Query(None, description="Recherche dans username, email, prénom, nom"),
    page: Pagination = Depends(pagination),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    query = db.query(User)
    if q:
        p = f"%{q}%"
        query = query.filter(
            or_(User.username.ilike(p), User.email.ilike(p), User.first_name.ilike(p), User.last_name.ilike(p))
        )
    return query.order_by(User.id).offset(page.skip).limit(page.limit).all()


@router.get("/{user_id}", response_model=UserResponse, summary="Détail d'un utilisateur")
def get_user(user_id: int, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    user = db.get(User, user_id)
    if not user:
        raise not_found("Utilisateur")
    return user


@router.put("/{user_id}", response_model=UserResponse, summary="Modifier son profil")
def update_user(
    user_id: int,
    user_update: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    db_user = db.get(User, user_id)
    if not db_user:
        raise not_found("Utilisateur")
    if db_user.id != current_user.id:
        raise forbidden("Vous ne pouvez modifier que votre propre profil.")

    data = user_update.model_dump(exclude_unset=True)
    if data.get("email"):
        data["email"] = data["email"].lower()
    _check_unique(db, data.get("email"), data.get("username"), exclude_id=user_id)
    if "password" in data:
        db_user.password_hash = hash_password(data.pop("password"))
    for field, value in data.items():
        setattr(db_user, field, value)
    db.commit()
    db.refresh(db_user)
    return db_user


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Supprimer son compte")
def delete_user(user_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    db_user = db.get(User, user_id)
    if not db_user:
        raise not_found("Utilisateur")
    if db_user.id != current_user.id:
        raise forbidden("Vous ne pouvez supprimer que votre propre compte.")
    db.delete(db_user)
    db.commit()


@router.get("/{user_id}/groups", response_model=List[GroupResponse], summary="Groupes d'un utilisateur")
def user_groups(user_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Seul l'utilisateur lui-même voit l'ensemble de ses groupes (dont les secrets)."""
    if user_id != current_user.id:
        raise forbidden("Vous ne pouvez consulter que vos propres groupes.")
    return (
        db.query(Group)
        .join(GroupMember, GroupMember.group_id == Group.id)
        .filter(GroupMember.user_id == user_id)
        .order_by(Group.id)
        .all()
    )


@router.get("/{user_id}/events", response_model=List[EventResponse], summary="Événements d'un utilisateur")
def user_events(user_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Événements auxquels l'utilisateur est invité, participe ou qu'il organise."""
    if user_id != current_user.id:
        raise forbidden("Vous ne pouvez consulter que vos propres événements.")
    return (
        db.query(Event)
        .join(EventParticipant, EventParticipant.event_id == Event.id)
        .filter(EventParticipant.user_id == user_id)
        .order_by(Event.start_date)
        .all()
    )
