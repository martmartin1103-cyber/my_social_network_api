from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

from app.models import EventRole, EventVisibility, GroupRole, GroupType, InvitationStatus


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ==========================================================================
# AUTH
# ==========================================================================
class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: int


# ==========================================================================
# UTILISATEURS
# ==========================================================================
class UserBase(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    email: EmailStr
    first_name: Optional[str] = Field(None, max_length=100)
    last_name: Optional[str] = Field(None, max_length=100)
    avatar_url: Optional[str] = None
    bio: Optional[str] = None


class UserCreate(UserBase):
    password: str = Field(..., min_length=8, description="8 caractères minimum")


class UserUpdate(BaseModel):
    username: Optional[str] = Field(None, min_length=3, max_length=50)
    email: Optional[EmailStr] = None
    first_name: Optional[str] = Field(None, max_length=100)
    last_name: Optional[str] = Field(None, max_length=100)
    avatar_url: Optional[str] = None
    bio: Optional[str] = None
    password: Optional[str] = Field(None, min_length=8)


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
class GroupBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=150)
    description: Optional[str] = None
    icon_url: Optional[str] = None
    cover_photo_url: Optional[str] = None
    group_type: GroupType = GroupType.public
    allow_member_posts: bool = True
    allow_member_events: bool = True


class GroupCreate(GroupBase):
    pass


class GroupUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=150)
    description: Optional[str] = None
    icon_url: Optional[str] = None
    cover_photo_url: Optional[str] = None
    group_type: Optional[GroupType] = None
    allow_member_posts: Optional[bool] = None
    allow_member_events: Optional[bool] = None


class GroupResponse(GroupBase, ORMModel):
    id: int
    created_at: datetime


class GroupMemberAdd(BaseModel):
    user_id: int
    role: GroupRole = GroupRole.member


class GroupMemberUpdate(BaseModel):
    role: GroupRole


class GroupMemberResponse(ORMModel):
    group_id: int
    user_id: int
    role: GroupRole
    joined_at: datetime


# ==========================================================================
# ÉVÉNEMENTS
# ==========================================================================
class EventBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    description: Optional[str] = None
    start_date: datetime
    end_date: datetime
    location: str = Field(..., min_length=1, max_length=255)
    cover_photo_url: Optional[str] = None
    visibility: EventVisibility = EventVisibility.public
    has_ticketing: bool = False
    has_shopping_list: bool = False
    has_carpooling: bool = False


class EventCreate(EventBase):
    organizer_ids: List[int] = Field(default_factory=list, description="Co-organisateurs (en plus du créateur)")
    participant_ids: List[int] = Field(default_factory=list, description="Personnes invitées")

    @model_validator(mode="after")
    def check_rules(self):
        if self.end_date <= self.start_date:
            raise ValueError("La date de fin doit être postérieure à la date de début.")
        if self.has_ticketing and self.visibility != EventVisibility.public:
            raise ValueError("La billetterie n'est possible que pour un événement public.")
        return self


class EventUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    location: Optional[str] = Field(None, min_length=1, max_length=255)
    cover_photo_url: Optional[str] = None
    visibility: Optional[EventVisibility] = None
    has_ticketing: Optional[bool] = None
    has_shopping_list: Optional[bool] = None
    has_carpooling: Optional[bool] = None


class EventResponse(EventBase, ORMModel):
    id: int
    group_id: Optional[int] = None
    created_at: datetime


class EventParticipantAdd(BaseModel):
    user_id: int
    role: EventRole = EventRole.participant


class EventParticipantUpdate(BaseModel):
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
class ThreadCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    group_id: Optional[int] = None
    event_id: Optional[int] = None

    @model_validator(mode="after")
    def exactly_one_parent(self):
        if (self.group_id is None) == (self.event_id is None):
            raise ValueError("Un fil doit être lié à un groupe OU à un événement (exactement un des deux).")
        return self


class ThreadTitle(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)


class ThreadResponse(ORMModel):
    id: int
    title: str
    group_id: Optional[int] = None
    event_id: Optional[int] = None
    author_id: Optional[int] = None
    created_at: datetime


class ContentIn(BaseModel):
    content: str = Field(..., min_length=1, max_length=5000)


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
class AlbumCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    description: Optional[str] = None


class AlbumUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = None


class AlbumResponse(ORMModel):
    id: int
    event_id: int
    creator_id: Optional[int] = None
    title: str
    description: Optional[str] = None
    created_at: datetime


class PhotoCreate(BaseModel):
    url: str = Field(..., min_length=1)
    caption: Optional[str] = None


class PhotoUpdate(BaseModel):
    caption: Optional[str] = None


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
class PollQuestionCreate(BaseModel):
    text: str = Field(..., min_length=1, max_length=500)
    options: List[str] = Field(..., min_length=2, description="Au moins 2 réponses possibles")

    @model_validator(mode="after")
    def unique_options(self):
        cleaned = [o.strip() for o in self.options]
        if any(not o for o in cleaned):
            raise ValueError("Une réponse ne peut pas être vide.")
        if len({o.lower() for o in cleaned}) != len(cleaned):
            raise ValueError("Les réponses d'une question doivent être distinctes.")
        self.options = cleaned
        return self


class PollCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    description: Optional[str] = None
    questions: List[PollQuestionCreate] = Field(..., min_length=1, description="Au moins 1 question")


class PollUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = None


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


class VoteAnswer(BaseModel):
    question_id: int
    option_id: int


class VoteSubmit(BaseModel):
    answers: List[VoteAnswer] = Field(..., min_length=1)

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
class TicketTypeCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    price: float = Field(..., ge=0, description="Montant en euros")
    quantity: int = Field(..., ge=1, description="Nombre de billets disponibles")


class TicketTypeUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    price: Optional[float] = Field(None, ge=0)
    quantity: Optional[int] = Field(None, ge=0)


class TicketTypeResponse(ORMModel):
    id: int
    event_id: int
    name: str
    price: float
    quantity: int
    sold: int = 0
    remaining: int = 0


class BuyerInfo(BaseModel):
    first_name: str = Field(..., min_length=1, max_length=100)
    last_name: str = Field(..., min_length=1, max_length=100)
    email: EmailStr
    address_line: str = Field(..., min_length=1, max_length=255, description="Numéro et rue")
    postal_code: str = Field(..., min_length=1, max_length=20)
    city: str = Field(..., min_length=1, max_length=100)
    country: str = Field(..., min_length=1, max_length=100)


class TicketPurchase(BuyerInfo):
    ticket_type_id: int


class TicketUpdate(BaseModel):
    first_name: Optional[str] = Field(None, min_length=1, max_length=100)
    last_name: Optional[str] = Field(None, min_length=1, max_length=100)
    address_line: Optional[str] = Field(None, min_length=1, max_length=255)
    postal_code: Optional[str] = Field(None, min_length=1, max_length=20)
    city: Optional[str] = Field(None, min_length=1, max_length=100)
    country: Optional[str] = Field(None, min_length=1, max_length=100)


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
class ShoppingItemCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=150)
    quantity: int = Field(1, ge=1)
    arrival_time: datetime = Field(..., description="Heure d'arrivée à l'événement")


class ShoppingItemUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=150)
    quantity: Optional[int] = Field(None, ge=1)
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
class CarpoolCreate(BaseModel):
    departure_location: str = Field(..., min_length=1, max_length=255)
    departure_time: datetime
    price: float = Field(0, ge=0)
    seats: int = Field(..., ge=1, le=8)
    max_detour_minutes: int = Field(0, ge=0, description="Temps maximum d'écart accepté, en minutes")


class CarpoolUpdate(BaseModel):
    departure_location: Optional[str] = Field(None, min_length=1, max_length=255)
    departure_time: Optional[datetime] = None
    price: Optional[float] = Field(None, ge=0)
    seats: Optional[int] = Field(None, ge=1, le=8)
    max_detour_minutes: Optional[int] = Field(None, ge=0)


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
