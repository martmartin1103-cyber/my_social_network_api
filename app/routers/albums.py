"""Albums photo d'un événement, photos et commentaires (réservés aux participants)."""
from typing import List

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import (
    Pagination,
    can_manage_event,
    forbidden,
    get_current_user,
    get_event_or_404,
    not_found,
    pagination,
    require_event_participant,
)
from app.models import Event, Photo, PhotoAlbum, PhotoComment, User
from app.schemas import (
    AlbumCreate,
    AlbumResponse,
    AlbumUpdate,
    ContentIn,
    PhotoCommentResponse,
    PhotoCreate,
    PhotoResponse,
    PhotoUpdate,
)

router = APIRouter(prefix="/api/v1", tags=["Photo albums"])


def _get_album(db: Session, album_id: int, user: User) -> tuple[PhotoAlbum, Event]:
    album = db.get(PhotoAlbum, album_id)
    if album is None:
        raise not_found("Album")
    return album, get_event_or_404(db, album.event_id, user)


def _get_photo(db: Session, photo_id: int, user: User) -> tuple[Photo, Event]:
    photo = db.get(Photo, photo_id)
    if photo is None:
        raise not_found("Photo")
    _, event = _get_album(db, photo.album_id, user)
    return photo, event


def _get_photo_comment(db: Session, photo_id: int, comment_id: int, user: User):
    photo, event = _get_photo(db, photo_id, user)
    comment = db.get(PhotoComment, comment_id)
    if comment is None or comment.photo_id != photo.id:
        raise not_found("Commentaire")
    return comment, event


def _require_owner_or_manager(db: Session, owner_id: int | None, event: Event, user: User) -> None:
    if owner_id != user.id and not can_manage_event(db, event, user.id):
        raise forbidden("Seul l'auteur ou un organisateur peut effectuer cette action.")


# --------------------------------------------------------------------------
# Albums
# --------------------------------------------------------------------------
@router.post(
    "/events/{event_id}/albums",
    response_model=AlbumResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Créer un album",
)
def create_album(
    event_id: int,
    payload: AlbumCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    event = get_event_or_404(db, event_id, current_user)
    require_event_participant(db, event, current_user)
    album = PhotoAlbum(event_id=event_id, creator_id=current_user.id, **payload.model_dump())
    db.add(album)
    db.commit()
    db.refresh(album)
    return album


@router.get("/events/{event_id}/albums", response_model=List[AlbumResponse], summary="Albums d'un événement")
def list_albums(event_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    get_event_or_404(db, event_id, current_user)
    return db.query(PhotoAlbum).filter(PhotoAlbum.event_id == event_id).order_by(PhotoAlbum.id).all()


@router.get("/albums/{album_id}", response_model=AlbumResponse, summary="Détail d'un album")
def get_album(album_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return _get_album(db, album_id, current_user)[0]


@router.put("/albums/{album_id}", response_model=AlbumResponse, summary="Modifier un album")
def update_album(
    album_id: int,
    payload: AlbumUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    album, event = _get_album(db, album_id, current_user)
    _require_owner_or_manager(db, album.creator_id, event, current_user)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(album, field, value)
    db.commit()
    db.refresh(album)
    return album


@router.delete("/albums/{album_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Supprimer un album")
def delete_album(album_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    album, event = _get_album(db, album_id, current_user)
    _require_owner_or_manager(db, album.creator_id, event, current_user)
    db.delete(album)
    db.commit()


# --------------------------------------------------------------------------
# Photos
# --------------------------------------------------------------------------
@router.post(
    "/albums/{album_id}/photos",
    response_model=PhotoResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Poster une photo (participant)",
)
def add_photo(
    album_id: int,
    payload: PhotoCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _, event = _get_album(db, album_id, current_user)
    require_event_participant(db, event, current_user)
    photo = Photo(album_id=album_id, author_id=current_user.id, **payload.model_dump())
    db.add(photo)
    db.commit()
    db.refresh(photo)
    return photo


@router.get("/albums/{album_id}/photos", response_model=List[PhotoResponse], summary="Photos d'un album")
def list_photos(
    album_id: int,
    page: Pagination = Depends(pagination),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _get_album(db, album_id, current_user)
    return (
        db.query(Photo)
        .filter(Photo.album_id == album_id)
        .order_by(Photo.id)
        .offset(page.skip)
        .limit(page.limit)
        .all()
    )


@router.get("/photos/{photo_id}", response_model=PhotoResponse, summary="Détail d'une photo")
def get_photo(photo_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return _get_photo(db, photo_id, current_user)[0]


@router.put("/photos/{photo_id}", response_model=PhotoResponse, summary="Modifier la légende")
def update_photo(
    photo_id: int,
    payload: PhotoUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    photo, _ = _get_photo(db, photo_id, current_user)
    if photo.author_id != current_user.id:
        raise forbidden("Seul l'auteur peut modifier sa photo.")
    photo.caption = payload.caption
    db.commit()
    db.refresh(photo)
    return photo


@router.delete("/photos/{photo_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Supprimer une photo")
def delete_photo(photo_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    photo, event = _get_photo(db, photo_id, current_user)
    _require_owner_or_manager(db, photo.author_id, event, current_user)
    db.delete(photo)
    db.commit()


# --------------------------------------------------------------------------
# Commentaires de photos
# --------------------------------------------------------------------------
@router.get("/photos/{photo_id}/comments", response_model=List[PhotoCommentResponse], summary="Commentaires d'une photo")
def list_photo_comments(photo_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    _get_photo(db, photo_id, current_user)
    return db.query(PhotoComment).filter(PhotoComment.photo_id == photo_id).order_by(PhotoComment.id).all()


@router.post(
    "/photos/{photo_id}/comments",
    response_model=PhotoCommentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Commenter une photo (participant)",
)
def add_photo_comment(
    photo_id: int,
    payload: ContentIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _, event = _get_photo(db, photo_id, current_user)
    require_event_participant(db, event, current_user)
    comment = PhotoComment(photo_id=photo_id, author_id=current_user.id, content=payload.content)
    db.add(comment)
    db.commit()
    db.refresh(comment)
    return comment


@router.put(
    "/photos/{photo_id}/comments/{comment_id}",
    response_model=PhotoCommentResponse,
    summary="Modifier son commentaire",
)
def update_photo_comment(
    photo_id: int,
    comment_id: int,
    payload: ContentIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    comment, _ = _get_photo_comment(db, photo_id, comment_id, current_user)
    if comment.author_id != current_user.id:
        raise forbidden("Seul l'auteur peut modifier son commentaire.")
    comment.content = payload.content
    db.commit()
    db.refresh(comment)
    return comment


@router.delete(
    "/photos/{photo_id}/comments/{comment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Supprimer un commentaire",
)
def delete_photo_comment(
    photo_id: int,
    comment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    comment, event = _get_photo_comment(db, photo_id, comment_id, current_user)
    _require_owner_or_manager(db, comment.author_id, event, current_user)
    db.delete(comment)
    db.commit()
