import enum

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)

from app.database import Base


def fk(target: str, nullable: bool = False):
    """Clé étrangère avec suppression en cascade."""
    return Column(Integer, ForeignKey(target, ondelete="CASCADE"), nullable=nullable, index=True)


# ==========================================================================
# UTILISATEURS
# ==========================================================================
class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, index=True, nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)
    first_name = Column(String(100), nullable=True)
    last_name = Column(String(100), nullable=True)
    avatar_url = Column(String, nullable=True)
    bio = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)


# ==========================================================================
# GROUPES
# ==========================================================================
class GroupType(str, enum.Enum):
    public = "public"
    private = "private"
    secret = "secret"


class GroupRole(str, enum.Enum):
    admin = "admin"
    member = "member"


class Group(Base):
    __tablename__ = "groups"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(150), index=True, nullable=False)
    description = Column(Text, nullable=True)
    icon_url = Column(String, nullable=True)
    cover_photo_url = Column(String, nullable=True)
    group_type = Column(Enum(GroupType), default=GroupType.public, nullable=False)
    allow_member_posts = Column(Boolean, default=True, nullable=False)
    allow_member_events = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)


class GroupMember(Base):
    __tablename__ = "group_members"

    group_id = Column(Integer, ForeignKey("groups.id", ondelete="CASCADE"), primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    role = Column(Enum(GroupRole), default=GroupRole.member, nullable=False)
    joined_at = Column(DateTime, server_default=func.now(), nullable=False)


# ==========================================================================
# ÉVÉNEMENTS
# ==========================================================================
class EventVisibility(str, enum.Enum):
    public = "public"
    private = "private"


class EventRole(str, enum.Enum):
    organizer = "organizer"
    participant = "participant"


class InvitationStatus(str, enum.Enum):
    pending = "pending"
    accepted = "accepted"
    declined = "declined"


class Event(Base):
    __tablename__ = "events"

    id = Column(Integer, primary_key=True, index=True)
    group_id = Column(Integer, ForeignKey("groups.id", ondelete="CASCADE"), nullable=True, index=True)
    name = Column(String(200), index=True, nullable=False)
    description = Column(Text, nullable=True)
    start_date = Column(DateTime, nullable=False)
    end_date = Column(DateTime, nullable=False)
    location = Column(String(255), nullable=False)
    cover_photo_url = Column(String, nullable=True)
    visibility = Column(Enum(EventVisibility), default=EventVisibility.public, nullable=False)
    has_ticketing = Column(Boolean, default=False, nullable=False)
    has_shopping_list = Column(Boolean, default=False, nullable=False)
    has_carpooling = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)


class EventParticipant(Base):
    __tablename__ = "event_participants"

    event_id = Column(Integer, ForeignKey("events.id", ondelete="CASCADE"), primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    role = Column(Enum(EventRole), default=EventRole.participant, nullable=False)
    status = Column(Enum(InvitationStatus), default=InvitationStatus.pending, nullable=False)
    invited_at = Column(DateTime, server_default=func.now(), nullable=False)


# ==========================================================================
# FILS DE DISCUSSION (liés à un groupe OU à un événement)
# ==========================================================================
class Thread(Base):
    __tablename__ = "threads"
    __table_args__ = (
        CheckConstraint(
            "(group_id IS NOT NULL AND event_id IS NULL) OR (group_id IS NULL AND event_id IS NOT NULL)",
            name="ck_thread_group_xor_event",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(200), nullable=False)
    group_id = fk("groups.id", nullable=True)
    event_id = fk("events.id", nullable=True)
    author_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)


class Message(Base):
    __tablename__ = "messages"

    id = Column(Integer, primary_key=True, index=True)
    thread_id = fk("threads.id")
    author_id = fk("users.id")
    content = Column(Text, nullable=False)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
    updated_at = Column(DateTime, nullable=True, onupdate=func.now())


class MessageComment(Base):
    __tablename__ = "message_comments"

    id = Column(Integer, primary_key=True, index=True)
    message_id = fk("messages.id")
    author_id = fk("users.id")
    content = Column(Text, nullable=False)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
    updated_at = Column(DateTime, nullable=True, onupdate=func.now())


# ==========================================================================
# ALBUMS PHOTO
# ==========================================================================
class PhotoAlbum(Base):
    __tablename__ = "photo_albums"

    id = Column(Integer, primary_key=True, index=True)
    event_id = fk("events.id")
    creator_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)


class Photo(Base):
    __tablename__ = "photos"

    id = Column(Integer, primary_key=True, index=True)
    album_id = fk("photo_albums.id")
    author_id = fk("users.id")
    url = Column(String, nullable=False)
    caption = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)


class PhotoComment(Base):
    __tablename__ = "photo_comments"

    id = Column(Integer, primary_key=True, index=True)
    photo_id = fk("photos.id")
    author_id = fk("users.id")
    content = Column(Text, nullable=False)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
    updated_at = Column(DateTime, nullable=True, onupdate=func.now())


# ==========================================================================
# SONDAGES
# ==========================================================================
class Poll(Base):
    __tablename__ = "polls"

    id = Column(Integer, primary_key=True, index=True)
    event_id = fk("events.id")
    creator_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)


class PollQuestion(Base):
    __tablename__ = "poll_questions"

    id = Column(Integer, primary_key=True, index=True)
    poll_id = fk("polls.id")
    text = Column(String(500), nullable=False)
    position = Column(Integer, default=0, nullable=False)


class PollOption(Base):
    __tablename__ = "poll_options"

    id = Column(Integer, primary_key=True, index=True)
    question_id = fk("poll_questions.id")
    text = Column(String(255), nullable=False)
    position = Column(Integer, default=0, nullable=False)


class PollVote(Base):
    """Une seule réponse par participant et par question (contrainte d'unicité)."""

    __tablename__ = "poll_votes"
    __table_args__ = (UniqueConstraint("question_id", "user_id", name="uq_vote_question_user"),)

    id = Column(Integer, primary_key=True, index=True)
    question_id = fk("poll_questions.id")
    option_id = fk("poll_options.id")
    user_id = fk("users.id")
    created_at = Column(DateTime, server_default=func.now(), nullable=False)


# ==========================================================================
# BILLETTERIE
# ==========================================================================
class TicketType(Base):
    __tablename__ = "ticket_types"
    __table_args__ = (
        CheckConstraint("price >= 0", name="ck_ticket_price_positive"),
        CheckConstraint("quantity >= 0", name="ck_ticket_quantity_positive"),
    )

    id = Column(Integer, primary_key=True, index=True)
    event_id = fk("events.id")
    name = Column(String(100), nullable=False)
    price = Column(Float, nullable=False)
    quantity = Column(Integer, nullable=False)


class Ticket(Base):
    """Billet acheté par une personne (éventuellement extérieure au réseau)."""

    __tablename__ = "tickets"
    __table_args__ = (UniqueConstraint("event_id", "buyer_email", name="uq_ticket_event_buyer"),)

    id = Column(Integer, primary_key=True, index=True)
    event_id = fk("events.id")
    ticket_type_id = fk("ticket_types.id")
    first_name = Column(String(100), nullable=False)
    last_name = Column(String(100), nullable=False)
    buyer_email = Column(String(255), nullable=False)
    address_line = Column(String(255), nullable=False)
    postal_code = Column(String(20), nullable=False)
    city = Column(String(100), nullable=False)
    country = Column(String(100), nullable=False)
    purchased_at = Column(DateTime, server_default=func.now(), nullable=False)


# ==========================================================================
# SHOPPING LIST
# ==========================================================================
class ShoppingItem(Base):
    __tablename__ = "shopping_items"
    __table_args__ = (UniqueConstraint("event_id", "name", name="uq_shopping_event_name"),)

    id = Column(Integer, primary_key=True, index=True)
    event_id = fk("events.id")
    user_id = fk("users.id")
    name = Column(String(150), nullable=False)
    quantity = Column(Integer, nullable=False, default=1)
    arrival_time = Column(DateTime, nullable=False)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)


# ==========================================================================
# COVOITURAGE (bonus)
# ==========================================================================
class Carpool(Base):
    __tablename__ = "carpools"

    id = Column(Integer, primary_key=True, index=True)
    event_id = fk("events.id")
    driver_id = fk("users.id")
    departure_location = Column(String(255), nullable=False)
    departure_time = Column(DateTime, nullable=False)
    price = Column(Float, nullable=False, default=0)
    seats = Column(Integer, nullable=False)
    max_detour_minutes = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)


class CarpoolBooking(Base):
    __tablename__ = "carpool_bookings"

    carpool_id = Column(Integer, ForeignKey("carpools.id", ondelete="CASCADE"), primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    booked_at = Column(DateTime, server_default=func.now(), nullable=False)
