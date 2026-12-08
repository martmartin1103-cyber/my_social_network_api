"""Schémas Pydantic : validation et assainissement des entrées (étape 3), format des sorties.

Pydantic est l'équivalent Python de mongoose / validator : chaque champ a un type, une longueur
et un format. Une donnée qui ne respecte pas le schéma est refusée (422) avec le détail des erreurs.
"""
import re
from datetime import datetime
from typing import Annotated, List, Optional

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, model_validator

from app.models import EventRole, EventVisibility, GroupRole, GroupType, InvitationStatus

# ==========================================================================
# TYPES VALIDÉS RÉUTILISABLES
# ==========================================================================
_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def _no_control_chars(value: str) -> str:
    if _CONTROL_CHARS.search(value):
        raise ValueError("Caractères de contrôle interdits.")
    return value


def _plain_text(value: str) -> str:
    """Texte court affiché tel quel (nom, titre, lieu...) : pas de balise HTML."""
    _no_control_chars(value)
    if "<" in value or ">" in value:
        raise ValueError("Les caractères < et > sont interdits.")
    return value


def _strong_password(value: str) -> str:
    if not re.search(r"[A-Za-z]", value) or not re.search(r"\d", value):
        raise ValueError("Le mot de passe doit contenir au moins une lettre et un chiffre.")
    return value


def PlainStr(max_length: int, min_length: int = 1):
    return Annotated[str, Field(min_length=min_length, max_length=max_length), AfterValidator(_plain_text)]


def LongText(max_length: int = 5000, min_length: int = 0):
    return Annotated[str, Field(min_length=min_length, max_length=max_length), AfterValidator(_no_control_chars)]


Username = Annotated[
    str,
    Field(min_length=3, max_length=30, pattern=r"^[A-Za-z0-9_.-]+$",
          description="3 à 30 caractères : lettres, chiffres, _ . -"),
]
# 128 caractères max : un mot de passe géant coûterait cher à hacher (déni de service)
Password = Annotated[
    str,
    Field(min_length=8, max_length=128, description="8 à 128 caractères, au moins une lettre et un chiffre"),
    AfterValidator(_strong_password),
]
UrlStr = Annotated[
    str,
    Field(max_length=2048, pattern=r"^https?://[^\s<>\"']+$", description="URL http(s)"),
]
Id = Annotated[int, Field(ge=1)]


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class InputModel(BaseModel):
    """Base des corps de requête : espaces superflus retirés, champs inconnus refusés
    (empêche par exemple d'envoyer un `id` ou un `password_hash` non prévu)."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


# ==========================================================================
# AUTH
# ==========================================================================
class LoginRequest(InputModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: int


# ==========================================================================
# UTILISATEURS
# ==========================================================================
class UserBase(InputModel):
    username: Username
    email: EmailStr
    first_name: Optional[PlainStr(100)] = None
    last_name: Optional[PlainStr(100)] = None
    avatar_url: Optional[UrlStr] = None
    bio: Optional[LongText(1000)] = None


class UserCreate(UserBase):
    password: Password


class UserUpdate(InputModel):
    username: Optional[Username] = None
    email: Optional[EmailStr] = None
    first_name: Optional[PlainStr(100)] = None
    last_name: Optional[PlainStr(100)] = None
    avatar_url: Optional[UrlStr] = None
    bio: Optional[LongText(1000)] = None
    password: Optional[Password] = None


class UserResponse(ORMModel):
    id: int
    username: str
    email: str
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    avatar_url: Optional[str] = None
    bio: Optional[str] = None
    created_at: datetime


# ==========================================================================
# GROUPES
# ==========================================================================
class GroupBase(InputModel):
    name: PlainStr(150)
    description: Optional[LongText()] = None
    icon_url: Optional[UrlStr] = None
    cover_photo_url: Optional[UrlStr] = None
    group_type: GroupType = GroupType.public
    allow_member_posts: bool = True
    allow_member_events: bool = True


class GroupCreate(GroupBase):
    pass


class GroupUpdate(InputModel):
    name: Optional[PlainStr(150)] = None
    description: Optional[LongText()] = None
    icon_url: Optional[UrlStr] = None
    cover_photo_url: Optional[UrlStr] = None
    group_type: Optional[GroupType] = None
    allow_member_posts: Optional[bool] = None
    allow_member_events: Optional[bool] = None


class GroupResponse(GroupBase, ORMModel):
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    id: int
    created_at: datetime


class GroupMemberAdd(InputModel):
    user_id: Id
    role: GroupRole = GroupRole.member


class GroupMemberUpdate(InputModel):
    role: GroupRole


class GroupMemberResponse(ORMModel):
    group_id: int
    user_id: int
    role: GroupRole
    joined_at: datetime


# ==========================================================================
# ÉVÉNEMENTS
# ==========================================================================
class EventBase(InputModel):
    name: PlainStr(200)
    description: Optional[LongText()] = None
    start_date: datetime
    end_date: datetime
    location: PlainStr(255)
    cover_photo_url: Optional[UrlStr] = None
    visibility: EventVisibility = EventVisibility.public
    has_ticketing: bool = False
    has_shopping_list: bool = False
    has_carpooling: bool = False


class EventCreate(EventBase):
    organizer_ids: List[Id] = Field(default_factory=list, max_length=100,
                                    description="Co-organisateurs (en plus du créateur)")
    participant_ids: List[Id] = Field(default_factory=list, max_length=1000, description="Personnes invitées")

    @model_validator(mode="after")
    def check_rules(self):
        if self.end_date <= self.start_date:
            raise ValueError("La date de fin doit être postérieure à la date de début.")
        if self.has_ticketing and self.visibility != EventVisibility.public:
            raise ValueError("La billetterie n'est possible que pour un événement public.")
        return self


class EventUpdate(InputModel):
    name: Optional[PlainStr(200)] = None
    description: Optional[LongText()] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    location: Optional[PlainStr(255)] = None
    cover_photo_url: Optional[UrlStr] = None
    visibility: Optional[EventVisibility] = None
    has_ticketing: Optional[bool] = None
    has_shopping_list: Optional[bool] = None
    has_carpooling: Optional[bool] = None


class EventResponse(EventBase, ORMModel):
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    id: int
    group_id: Optional[int] = None
    created_at: datetime


class EventParticipantAdd(InputModel):
    user_id: Id
    role: EventRole = EventRole.participant


class EventParticipantUpdate(InputModel):
    role: Optional[EventRole] = None
    status: Optional[InvitationStatus] = None


class EventParticipantResponse(ORMModel):
    event_id: int
    user_id: int
    role: EventRole
    status: InvitationStatus
    invited_at: datetime


class ShareLinksResponse(BaseModel):
    event_id: int
    url: str
    facebook: str
    x: str
    linkedin: str
    whatsapp: str
    email: str


# ==========================================================================
# FILS DE DISCUSSION
# ==========================================================================
class ThreadCreate(InputModel):
    title: PlainStr(200)
    group_id: Optional[Id] = None
    event_id: Optional[Id] = None

    @model_validator(mode="after")
    def exactly_one_parent(self):
        if (self.group_id is None) == (self.event_id is None):
            raise ValueError("Un fil doit être lié à un groupe OU à un événement (exactement un des deux).")
        return self


class ThreadTitle(InputModel):
    title: PlainStr(200)


class ThreadResponse(ORMModel):
    id: int
    title: str
    group_id: Optional[int] = None
    event_id: Optional[int] = None
    author_id: Optional[int] = None
    created_at: datetime


class ContentIn(InputModel):
    content: LongText(5000, min_length=1)


class MessageResponse(ORMModel):
    id: int
    thread_id: int
    author_id: int
    content: str
    created_at: datetime
    updated_at: Optional[datetime] = None


class MessageCommentResponse(ORMModel):
    id: int
    message_id: int
    author_id: int
    content: str
    created_at: datetime
    updated_at: Optional[datetime] = None


# ==========================================================================
# ALBUMS PHOTO
# ==========================================================================
class AlbumCreate(InputModel):
    title: PlainStr(200)
    description: Optional[LongText()] = None


class AlbumUpdate(InputModel):
    title: Optional[PlainStr(200)] = None
    description: Optional[LongText()] = None


class AlbumResponse(ORMModel):
    id: int
    event_id: int
    creator_id: Optional[int] = None
    title: str
    description: Optional[str] = None
    created_at: datetime


class PhotoCreate(InputModel):
    url: UrlStr
    caption: Optional[LongText(1000)] = None


class PhotoUpdate(InputModel):
    caption: Optional[LongText(1000)] = None


class PhotoResponse(ORMModel):
    id: int
    album_id: int
    author_id: int
    url: str
    caption: Optional[str] = None
    created_at: datetime


class PhotoCommentResponse(ORMModel):
    id: int
    photo_id: int
    author_id: int
    content: str
    created_at: datetime
    updated_at: Optional[datetime] = None


# ==========================================================================
# SONDAGES
# ==========================================================================
class PollQuestionCreate(InputModel):
    text: PlainStr(500)
    options: List[PlainStr(200)] = Field(..., min_length=2, max_length=20, description="2 à 20 réponses possibles")

    @model_validator(mode="after")
    def unique_options(self):
        cleaned = [o.strip() for o in self.options]
        if any(not o for o in cleaned):
            raise ValueError("Une réponse ne peut pas être vide.")
        if len({o.lower() for o in cleaned}) != len(cleaned):
            raise ValueError("Les réponses d'une question doivent être distinctes.")
        self.options = cleaned
        return self


class PollCreate(InputModel):
    title: PlainStr(200)
    description: Optional[LongText()] = None
    questions: List[PollQuestionCreate] = Field(..., min_length=1, max_length=50, description="1 à 50 questions")


class PollUpdate(InputModel):
    title: Optional[PlainStr(200)] = None
    description: Optional[LongText()] = None


class PollOptionResponse(ORMModel):
    id: int
    text: str


class PollQuestionResponse(ORMModel):
    id: int
    text: str
    options: List[PollOptionResponse]


class PollResponse(ORMModel):
    id: int
    event_id: int
    creator_id: Optional[int] = None
    title: str
    description: Optional[str] = None
    created_at: datetime
    questions: List[PollQuestionResponse]


class VoteAnswer(InputModel):
    question_id: Id
    option_id: Id


class VoteSubmit(InputModel):
    answers: List[VoteAnswer] = Field(..., min_length=1, max_length=50)

    @model_validator(mode="after")
    def one_answer_per_question(self):
        ids = [a.question_id for a in self.answers]
        if len(ids) != len(set(ids)):
            raise ValueError("Une seule réponse est autorisée par question.")
        return self


class VoteResponse(ORMModel):
    question_id: int
    option_id: int
    user_id: int
    created_at: datetime


class OptionResult(BaseModel):
    option_id: int
    text: str
    votes: int


class QuestionResult(BaseModel):
    question_id: int
    text: str
    total_votes: int
    options: List[OptionResult]


class PollResults(BaseModel):
    poll_id: int
    title: str
    questions: List[QuestionResult]


# ==========================================================================
# BILLETTERIE
# ==========================================================================
class TicketTypeCreate(InputModel):
    name: PlainStr(100)
    price: float = Field(..., ge=0, le=100_000, description="Montant en euros")
    quantity: int = Field(..., ge=1, le=1_000_000, description="Nombre de billets disponibles")


class TicketTypeUpdate(InputModel):
    name: Optional[PlainStr(100)] = None
    price: Optional[float] = Field(None, ge=0, le=100_000)
    quantity: Optional[int] = Field(None, ge=0, le=1_000_000)


class TicketTypeResponse(ORMModel):
    id: int
    event_id: int
    name: str
    price: float
    quantity: int
    sold: int = 0
    remaining: int = 0


class BuyerInfo(InputModel):
    first_name: PlainStr(100)
    last_name: PlainStr(100)
    email: EmailStr
    address_line: PlainStr(255) = Field(..., description="Numéro et rue")
    postal_code: Annotated[str, Field(min_length=2, max_length=12, pattern=r"^[A-Za-z0-9 -]+$")]
    city: PlainStr(100)
    country: PlainStr(100)


class TicketPurchase(BuyerInfo):
    ticket_type_id: Id


class TicketUpdate(InputModel):
    first_name: Optional[PlainStr(100)] = None
    last_name: Optional[PlainStr(100)] = None
    address_line: Optional[PlainStr(255)] = None
    postal_code: Optional[Annotated[str, Field(min_length=2, max_length=12, pattern=r"^[A-Za-z0-9 -]+$")]] = None
    city: Optional[PlainStr(100)] = None
    country: Optional[PlainStr(100)] = None


class TicketResponse(ORMModel):
    id: int
    event_id: int
    ticket_type_id: int
    first_name: str
    last_name: str
    buyer_email: str
    address_line: str
    postal_code: str
    city: str
    country: str
    purchased_at: datetime


# ==========================================================================
# SHOPPING LIST
# ==========================================================================
class ShoppingItemCreate(InputModel):
    name: PlainStr(150)
    quantity: int = Field(1, ge=1, le=10_000)
    arrival_time: datetime = Field(..., description="Heure d'arrivée à l'événement")


class ShoppingItemUpdate(InputModel):
    name: Optional[PlainStr(150)] = None
    quantity: Optional[int] = Field(None, ge=1, le=10_000)
    arrival_time: Optional[datetime] = None


class ShoppingItemResponse(ORMModel):
    id: int
    event_id: int
    user_id: int
    name: str
    quantity: int
    arrival_time: datetime
    created_at: datetime


# ==========================================================================
# COVOITURAGE
# ==========================================================================
class CarpoolCreate(InputModel):
    departure_location: PlainStr(255)
    departure_time: datetime
    price: float = Field(0, ge=0, le=10_000)
    seats: int = Field(..., ge=1, le=8)
    max_detour_minutes: int = Field(0, ge=0, le=24 * 60, description="Temps maximum d'écart accepté, en minutes")


class CarpoolUpdate(InputModel):
    departure_location: Optional[PlainStr(255)] = None
    departure_time: Optional[datetime] = None
    price: Optional[float] = Field(None, ge=0, le=10_000)
    seats: Optional[int] = Field(None, ge=1, le=8)
    max_detour_minutes: Optional[int] = Field(None, ge=0, le=24 * 60)


class CarpoolResponse(ORMModel):
    id: int
    event_id: int
    driver_id: int
    departure_location: str
    departure_time: datetime
    price: float
    seats: int
    max_detour_minutes: int
    remaining_seats: int = 0
    passenger_ids: List[int] = Field(default_factory=list)
    created_at: datetime


class CarpoolBookingResponse(ORMModel):
    carpool_id: int
    user_id: int
    booked_at: datetime
