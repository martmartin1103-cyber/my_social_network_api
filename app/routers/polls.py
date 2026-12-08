"""Sondages d'un événement : créés par un organisateur, 1 seule réponse par question et par participant."""
from typing import List

from fastapi import APIRouter, Depends, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import (
    bad_request,
    conflict,
    get_current_user,
    get_event_or_404,
    not_found,
    require_event_manager,
    require_event_participant,
)
from app.models import Event, Poll, PollOption, PollQuestion, PollVote, User
from app.schemas import (
    OptionResult,
    PollCreate,
    PollOptionResponse,
    PollQuestionCreate,
    PollQuestionResponse,
    PollResponse,
    PollResults,
    PollUpdate,
    QuestionResult,
    VoteResponse,
    VoteSubmit,
)

router = APIRouter(prefix="/api/v1", tags=["Polls"])


def _get_poll(db: Session, poll_id: int, user: User) -> tuple[Poll, Event]:
    poll = db.get(Poll, poll_id)
    if poll is None:
        raise not_found("Sondage")
    return poll, get_event_or_404(db, poll.event_id, user)


def _questions(db: Session, poll_id: int) -> list[PollQuestion]:
    return (
        db.query(PollQuestion)
        .filter(PollQuestion.poll_id == poll_id)
        .order_by(PollQuestion.position, PollQuestion.id)
        .all()
    )


def _options(db: Session, question_id: int) -> list[PollOption]:
    return (
        db.query(PollOption)
        .filter(PollOption.question_id == question_id)
        .order_by(PollOption.position, PollOption.id)
        .all()
    )


def _to_response(db: Session, poll: Poll) -> PollResponse:
    return PollResponse(
        id=poll.id,
        event_id=poll.event_id,
        creator_id=poll.creator_id,
        title=poll.title,
        description=poll.description,
        created_at=poll.created_at,
        questions=[
            PollQuestionResponse(
                id=q.id,
                text=q.text,
                options=[PollOptionResponse.model_validate(o) for o in _options(db, q.id)],
            )
            for q in _questions(db, poll.id)
        ],
    )


def _add_question(db: Session, poll_id: int, question: PollQuestionCreate, position: int) -> None:
    q = PollQuestion(poll_id=poll_id, text=question.text, position=position)
    db.add(q)
    db.flush()
    db.add_all(PollOption(question_id=q.id, text=text, position=i) for i, text in enumerate(question.options))


# --------------------------------------------------------------------------
# Sondages
# --------------------------------------------------------------------------
@router.post(
    "/events/{event_id}/polls",
    response_model=PollResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Créer un sondage (organisateur)",
)
def create_poll(
    event_id: int,
    payload: PollCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Au moins 1 question, et au moins 2 réponses possibles par question."""
    event = get_event_or_404(db, event_id, current_user)
    require_event_manager(db, event, current_user)
    poll = Poll(event_id=event_id, creator_id=current_user.id, title=payload.title, description=payload.description)
    db.add(poll)
    db.flush()
    for i, question in enumerate(payload.questions):
        _add_question(db, poll.id, question, i)
    db.commit()
    db.refresh(poll)
    return _to_response(db, poll)


@router.get("/events/{event_id}/polls", response_model=List[PollResponse], summary="Sondages d'un événement")
def list_polls(event_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    get_event_or_404(db, event_id, current_user)
    polls = db.query(Poll).filter(Poll.event_id == event_id).order_by(Poll.id).all()
    return [_to_response(db, p) for p in polls]


@router.get("/polls/{poll_id}", response_model=PollResponse, summary="Détail d'un sondage")
def get_poll(poll_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    poll, _ = _get_poll(db, poll_id, current_user)
    return _to_response(db, poll)


@router.put("/polls/{poll_id}", response_model=PollResponse, summary="Modifier un sondage (organisateur)")
def update_poll(
    poll_id: int,
    payload: PollUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    poll, event = _get_poll(db, poll_id, current_user)
    require_event_manager(db, event, current_user)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(poll, field, value)
    db.commit()
    db.refresh(poll)
    return _to_response(db, poll)


@router.delete("/polls/{poll_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Supprimer un sondage")
def delete_poll(poll_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    poll, event = _get_poll(db, poll_id, current_user)
    require_event_manager(db, event, current_user)
    db.delete(poll)
    db.commit()


@router.post(
    "/polls/{poll_id}/questions",
    response_model=PollResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Ajouter une question",
)
def add_question(
    poll_id: int,
    payload: PollQuestionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    poll, event = _get_poll(db, poll_id, current_user)
    require_event_manager(db, event, current_user)
    _add_question(db, poll.id, payload, len(_questions(db, poll.id)))
    db.commit()
    return _to_response(db, poll)


@router.delete(
    "/polls/{poll_id}/questions/{question_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Supprimer une question",
)
def delete_question(
    poll_id: int,
    question_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    poll, event = _get_poll(db, poll_id, current_user)
    require_event_manager(db, event, current_user)
    question = db.get(PollQuestion, question_id)
    if question is None or question.poll_id != poll.id:
        raise not_found("Question")
    if len(_questions(db, poll.id)) <= 1:
        raise bad_request("Un sondage doit comporter au moins une question.")
    db.delete(question)
    db.commit()


# --------------------------------------------------------------------------
# Votes
# --------------------------------------------------------------------------
def _validate_answers(db: Session, poll: Poll, payload: VoteSubmit) -> None:
    question_ids = {q.id for q in _questions(db, poll.id)}
    for answer in payload.answers:
        if answer.question_id not in question_ids:
            raise bad_request(f"La question {answer.question_id} n'appartient pas à ce sondage.")
        option = db.get(PollOption, answer.option_id)
        if option is None or option.question_id != answer.question_id:
            raise bad_request(f"La réponse {answer.option_id} n'appartient pas à la question {answer.question_id}.")


def _my_votes(db: Session, poll: Poll, user: User) -> list[PollVote]:
    question_ids = [q.id for q in _questions(db, poll.id)]
    return (
        db.query(PollVote)
        .filter(PollVote.user_id == user.id, PollVote.question_id.in_(question_ids))
        .order_by(PollVote.question_id)
        .all()
    )


@router.post(
    "/polls/{poll_id}/votes",
    response_model=List[VoteResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Répondre au sondage (participant)",
)
def vote(
    poll_id: int,
    payload: VoteSubmit,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Une seule réponse par question : 409 si le participant a déjà répondu à l'une des questions."""
    poll, event = _get_poll(db, poll_id, current_user)
    require_event_participant(db, event, current_user)
    _validate_answers(db, poll, payload)
    already = {v.question_id for v in _my_votes(db, poll, current_user)}
    if already & {a.question_id for a in payload.answers}:
        raise conflict("Vous avez déjà répondu à cette question. Utilisez PUT pour modifier votre réponse.")
    db.add_all(
        PollVote(question_id=a.question_id, option_id=a.option_id, user_id=current_user.id) for a in payload.answers
    )
    db.commit()
    return _my_votes(db, poll, current_user)


@router.put("/polls/{poll_id}/votes", response_model=List[VoteResponse], summary="Modifier ses réponses")
def change_vote(
    poll_id: int,
    payload: VoteSubmit,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    poll, event = _get_poll(db, poll_id, current_user)
    require_event_participant(db, event, current_user)
    _validate_answers(db, poll, payload)
    existing = {v.question_id: v for v in _my_votes(db, poll, current_user)}
    for a in payload.answers:
        if a.question_id in existing:
            existing[a.question_id].option_id = a.option_id
        else:
            db.add(PollVote(question_id=a.question_id, option_id=a.option_id, user_id=current_user.id))
    db.commit()
    return _my_votes(db, poll, current_user)


@router.get("/polls/{poll_id}/votes/me", response_model=List[VoteResponse], summary="Mes réponses")
def my_votes(poll_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    poll, _ = _get_poll(db, poll_id, current_user)
    return _my_votes(db, poll, current_user)


@router.delete("/polls/{poll_id}/votes/me", status_code=status.HTTP_204_NO_CONTENT, summary="Retirer mes réponses")
def delete_my_votes(poll_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    poll, _ = _get_poll(db, poll_id, current_user)
    for v in _my_votes(db, poll, current_user):
        db.delete(v)
    db.commit()


@router.get("/polls/{poll_id}/results", response_model=PollResults, summary="Résultats du sondage")
def poll_results(poll_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    poll, _ = _get_poll(db, poll_id, current_user)
    questions = []
    for q in _questions(db, poll.id):
        counts = dict(
            db.query(PollVote.option_id, func.count(PollVote.id))
            .filter(PollVote.question_id == q.id)
            .group_by(PollVote.option_id)
            .all()
        )
        options = [OptionResult(option_id=o.id, text=o.text, votes=counts.get(o.id, 0)) for o in _options(db, q.id)]
        questions.append(
            QuestionResult(question_id=q.id, text=q.text, total_votes=sum(o.votes for o in options), options=options)
        )
    return PollResults(poll_id=poll.id, title=poll.title, questions=questions)
