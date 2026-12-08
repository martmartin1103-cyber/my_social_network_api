"""Fils de discussion : liés à un groupe OU à un événement, jamais aux deux."""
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
    get_group_or_404,
    get_membership,
    is_active_participant,
    is_group_admin,
    not_found,
    pagination,
    require_group_content_access,
)
from app.models import Message, MessageComment, Thread, User
from app.schemas import (
    ContentIn,
    MessageCommentResponse,
    MessageResponse,
    ThreadCreate,
    ThreadResponse,
    ThreadTitle,
)

router = APIRouter(prefix="/api/v1", tags=["Threads"])


# --------------------------------------------------------------------------
# Règles d'accès
# --------------------------------------------------------------------------
def _check_read(db: Session, thread: Thread, user: User) -> None:
    """Lecture : contenu du groupe (public ou membre) ou événement visible."""
    if thread.group_id is not None:
        group = get_group_or_404(db, thread.group_id, user)
        require_group_content_access(db, group, user)
    else:
        get_event_or_404(db, thread.event_id, user)


def _can_post(db: Session, user: User, group_id: int | None, event_id: int | None) -> bool:
    """Écriture : membre du groupe (si le groupe l'autorise, sinon admin) ou participant de l'événement."""
    if group_id is not None:
        group = get_group_or_404(db, group_id, user)
        membership = get_membership(db, group_id, user.id)
        if membership is None:
            return False
        return group.allow_member_posts or is_group_admin(db, group_id, user.id)
    event = get_event_or_404(db, event_id, user)
    return is_active_participant(db, event, user.id)


def _is_moderator(db: Session, user: User, thread: Thread) -> bool:
    """Administrateur du groupe ou organisateur de l'événement."""
    if thread.group_id is not None:
        return is_group_admin(db, thread.group_id, user.id)
    event = get_event_or_404(db, thread.event_id, user)
    return can_manage_event(db, event, user.id)


def _require_post(db: Session, user: User, thread: Thread) -> None:
    if not _can_post(db, user, thread.group_id, thread.event_id):
        raise forbidden("Seuls les membres du groupe ou les participants de l'événement peuvent écrire ici.")


def _require_author_or_moderator(db: Session, user: User, author_id: int | None, thread: Thread) -> None:
    if author_id != user.id and not _is_moderator(db, user, thread):
        raise forbidden("Seul l'auteur ou un administrateur/organisateur peut effectuer cette action.")


def _get_thread(db: Session, thread_id: int, user: User) -> Thread:
    thread = db.get(Thread, thread_id)
    if thread is None:
        raise not_found("Fil de discussion")
    _check_read(db, thread, user)
    return thread


def _get_message(db: Session, message_id: int, user: User) -> tuple[Message, Thread]:
    message = db.get(Message, message_id)
    if message is None:
        raise not_found("Message")
    return message, _get_thread(db, message.thread_id, user)


def _get_comment(db: Session, message_id: int, comment_id: int, user: User):
    message, thread = _get_message(db, message_id, user)
    comment = db.get(MessageComment, comment_id)
    if comment is None or comment.message_id != message.id:
        raise not_found("Commentaire")
    return comment, thread


# --------------------------------------------------------------------------
# Fils
# --------------------------------------------------------------------------
@router.post("/threads", response_model=ThreadResponse, status_code=status.HTTP_201_CREATED, summary="Créer un fil")
def create_thread(payload: ThreadCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Renseigner **soit** `group_id`, **soit** `event_id` (422 si aucun ou les deux)."""
    if not _can_post(db, current_user, payload.group_id, payload.event_id):
        raise forbidden("Seuls les membres du groupe ou les participants de l'événement peuvent créer un fil.")
    thread = Thread(**payload.model_dump(), author_id=current_user.id)
    db.add(thread)
    db.commit()
    db.refresh(thread)
    return thread


@router.get("/groups/{group_id}/threads", response_model=List[ThreadResponse], summary="Fils d'un groupe")
def list_group_threads(group_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    group = get_group_or_404(db, group_id, current_user)
    require_group_content_access(db, group, current_user)
    return db.query(Thread).filter(Thread.group_id == group_id).order_by(Thread.created_at, Thread.id).all()


@router.get("/events/{event_id}/threads", response_model=List[ThreadResponse], summary="Fils d'un événement")
def list_event_threads(event_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    get_event_or_404(db, event_id, current_user)
    return db.query(Thread).filter(Thread.event_id == event_id).order_by(Thread.created_at, Thread.id).all()


@router.get("/threads/{thread_id}", response_model=ThreadResponse, summary="Détail d'un fil")
def get_thread(thread_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return _get_thread(db, thread_id, current_user)


@router.put("/threads/{thread_id}", response_model=ThreadResponse, summary="Renommer un fil")
def update_thread(
    thread_id: int,
    payload: ThreadTitle,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    thread = _get_thread(db, thread_id, current_user)
    _require_author_or_moderator(db, current_user, thread.author_id, thread)
    thread.title = payload.title
    db.commit()
    db.refresh(thread)
    return thread


@router.delete("/threads/{thread_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Supprimer un fil")
def delete_thread(thread_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    thread = _get_thread(db, thread_id, current_user)
    _require_author_or_moderator(db, current_user, thread.author_id, thread)
    db.delete(thread)
    db.commit()


# --------------------------------------------------------------------------
# Messages
# --------------------------------------------------------------------------
@router.get("/threads/{thread_id}/messages", response_model=List[MessageResponse], summary="Messages d'un fil")
def list_messages(
    thread_id: int,
    page: Pagination = Depends(pagination),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _get_thread(db, thread_id, current_user)
    return (
        db.query(Message)
        .filter(Message.thread_id == thread_id)
        .order_by(Message.created_at, Message.id)
        .offset(page.skip)
        .limit(page.limit)
        .all()
    )


@router.post(
    "/threads/{thread_id}/messages",
    response_model=MessageResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Poster un message",
)
def create_message(
    thread_id: int,
    payload: ContentIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    thread = _get_thread(db, thread_id, current_user)
    _require_post(db, current_user, thread)
    message = Message(thread_id=thread_id, author_id=current_user.id, content=payload.content)
    db.add(message)
    db.commit()
    db.refresh(message)
    return message


@router.get("/messages/{message_id}", response_model=MessageResponse, summary="Détail d'un message")
def get_message(message_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return _get_message(db, message_id, current_user)[0]


@router.put("/messages/{message_id}", response_model=MessageResponse, summary="Modifier son message")
def update_message(
    message_id: int,
    payload: ContentIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    message, _ = _get_message(db, message_id, current_user)
    if message.author_id != current_user.id:
        raise forbidden("Seul l'auteur peut modifier son message.")
    message.content = payload.content
    db.commit()
    db.refresh(message)
    return message


@router.delete("/messages/{message_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Supprimer un message")
def delete_message(message_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    message, thread = _get_message(db, message_id, current_user)
    _require_author_or_moderator(db, current_user, message.author_id, thread)
    db.delete(message)
    db.commit()


# --------------------------------------------------------------------------
# Commentaires de messages
# --------------------------------------------------------------------------
@router.get(
    "/messages/{message_id}/comments",
    response_model=List[MessageCommentResponse],
    summary="Commentaires d'un message",
)
def list_message_comments(
    message_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
):
    _get_message(db, message_id, current_user)
    return (
        db.query(MessageComment)
        .filter(MessageComment.message_id == message_id)
        .order_by(MessageComment.created_at, MessageComment.id)
        .all()
    )


@router.post(
    "/messages/{message_id}/comments",
    response_model=MessageCommentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Commenter un message",
)
def create_message_comment(
    message_id: int,
    payload: ContentIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Chaque membre / participant peut commenter un message."""
    _, thread = _get_message(db, message_id, current_user)
    allowed = (
        get_membership(db, thread.group_id, current_user.id) is not None
        if thread.group_id is not None
        else is_active_participant(db, get_event_or_404(db, thread.event_id, current_user), current_user.id)
    )
    if not allowed:
        raise forbidden("Seuls les membres ou participants peuvent commenter.")
    comment = MessageComment(message_id=message_id, author_id=current_user.id, content=payload.content)
    db.add(comment)
    db.commit()
    db.refresh(comment)
    return comment


@router.put(
    "/messages/{message_id}/comments/{comment_id}",
    response_model=MessageCommentResponse,
    summary="Modifier son commentaire",
)
def update_message_comment(
    message_id: int,
    comment_id: int,
    payload: ContentIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    comment, _ = _get_comment(db, message_id, comment_id, current_user)
    if comment.author_id != current_user.id:
        raise forbidden("Seul l'auteur peut modifier son commentaire.")
    comment.content = payload.content
    db.commit()
    db.refresh(comment)
    return comment


@router.delete(
    "/messages/{message_id}/comments/{comment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Supprimer un commentaire",
)
def delete_message_comment(
    message_id: int,
    comment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    comment, thread = _get_comment(db, message_id, comment_id, current_user)
    _require_author_or_moderator(db, current_user, comment.author_id, thread)
    db.delete(comment)
    db.commit()
