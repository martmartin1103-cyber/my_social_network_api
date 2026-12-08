from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import (
    Pagination,
    bad_request,
    conflict,
    forbidden,
    get_current_user,
    get_group_or_404,
    get_membership,
    not_found,
    pagination,
    require_group_admin,
    require_group_content_access,
)
from app.models import Group, GroupMember, GroupRole, GroupType, Thread, User
from app.schemas import (
    GroupCreate,
    GroupMemberAdd,
    GroupMemberResponse,
    GroupMemberUpdate,
    GroupResponse,
    GroupUpdate,
)

router = APIRouter(prefix="/api/v1/groups", tags=["Groups"])


@router.post("", response_model=GroupResponse, status_code=status.HTTP_201_CREATED, summary="Créer un groupe")
def create_group(group: GroupCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Le créateur devient administrateur. Un fil de discussion « Discussion générale » est créé."""
    db_group = Group(**group.model_dump())
    db.add(db_group)
    db.flush()
    db.add(GroupMember(group_id=db_group.id, user_id=current_user.id, role=GroupRole.admin))
    db.add(Thread(title="Discussion générale", group_id=db_group.id, author_id=current_user.id))
    db.commit()
    db.refresh(db_group)
    return db_group


@router.get("", response_model=List[GroupResponse], summary="Rechercher des groupes")
def search_groups(
    q: Optional[str] = Query(None, description="Recherche dans le nom ou la description"),
    page: Pagination = Depends(pagination),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Les groupes secrets n'apparaissent qu'à leurs membres."""
    my_groups = db.query(GroupMember.group_id).filter(GroupMember.user_id == current_user.id)
    query = db.query(Group).filter(or_(Group.group_type != GroupType.secret, Group.id.in_(my_groups)))
    if q:
        p = f"%{q}%"
        query = query.filter(or_(Group.name.ilike(p), Group.description.ilike(p)))
    return query.order_by(Group.id).offset(page.skip).limit(page.limit).all()


@router.get("/{group_id}", response_model=GroupResponse, summary="Détail d'un groupe")
def get_group(group_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return get_group_or_404(db, group_id, current_user)


@router.put("/{group_id}", response_model=GroupResponse, summary="Modifier un groupe (admin)")
def update_group(
    group_id: int,
    group_update: GroupUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    group = get_group_or_404(db, group_id, current_user)
    require_group_admin(db, group, current_user)
    for field, value in group_update.model_dump(exclude_unset=True).items():
        setattr(group, field, value)
    db.commit()
    db.refresh(group)
    return group


@router.delete("/{group_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Supprimer un groupe (admin)")
def delete_group(group_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Supprime aussi les membres, événements et discussions du groupe."""
    group = get_group_or_404(db, group_id, current_user)
    require_group_admin(db, group, current_user)
    db.delete(group)
    db.commit()


# --------------------------------------------------------------------------
# Membres
# --------------------------------------------------------------------------
@router.get("/{group_id}/members", response_model=List[GroupMemberResponse], summary="Lister les membres")
def list_group_members(group_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    group = get_group_or_404(db, group_id, current_user)
    require_group_content_access(db, group, current_user)
    return db.query(GroupMember).filter(GroupMember.group_id == group_id).order_by(GroupMember.joined_at).all()


@router.post(
    "/{group_id}/members",
    response_model=GroupMemberResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Ajouter un membre / rejoindre un groupe public",
)
def add_group_member(
    group_id: int,
    member: GroupMemberAdd,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    * Un administrateur peut ajouter n'importe qui (membre ou administrateur).
    * Un utilisateur peut rejoindre seul un groupe **public** (rôle membre).
    """
    group = get_group_or_404(db, group_id, current_user)
    if not db.get(User, member.user_id):
        raise not_found("Utilisateur")

    is_admin = (m := get_membership(db, group_id, current_user.id)) is not None and m.role == GroupRole.admin
    self_join = member.user_id == current_user.id and group.group_type == GroupType.public
    if not is_admin and not (self_join and member.role == GroupRole.member):
        raise forbidden("Seul un administrateur peut ajouter des membres à ce groupe.")

    if get_membership(db, group_id, member.user_id):
        raise conflict("Cet utilisateur est déjà membre du groupe.")

    db_member = GroupMember(group_id=group_id, user_id=member.user_id, role=member.role)
    db.add(db_member)
    db.commit()
    db.refresh(db_member)
    return db_member


def _admin_count(db: Session, group_id: int) -> int:
    return db.query(GroupMember).filter(GroupMember.group_id == group_id, GroupMember.role == GroupRole.admin).count()


@router.patch("/{group_id}/members/{user_id}", response_model=GroupMemberResponse, summary="Changer le rôle d'un membre")
def update_group_member(
    group_id: int,
    user_id: int,
    payload: GroupMemberUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    group = get_group_or_404(db, group_id, current_user)
    require_group_admin(db, group, current_user)
    membership = get_membership(db, group_id, user_id)
    if not membership:
        raise not_found("Membre")
    if membership.role == GroupRole.admin and payload.role != GroupRole.admin and _admin_count(db, group_id) <= 1:
        raise bad_request("Le groupe doit conserver au moins un administrateur.")
    membership.role = payload.role
    db.commit()
    db.refresh(membership)
    return membership


@router.delete(
    "/{group_id}/members/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Retirer un membre / quitter le groupe",
)
def remove_group_member(
    group_id: int,
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    group = get_group_or_404(db, group_id, current_user)
    if user_id != current_user.id:
        require_group_admin(db, group, current_user)
    membership = get_membership(db, group_id, user_id)
    if not membership:
        raise not_found("Membre")
    if membership.role == GroupRole.admin and _admin_count(db, group_id) <= 1:
        raise bad_request("Impossible de retirer le dernier administrateur du groupe.")
    db.delete(membership)
    db.commit()
