from __future__ import annotations

from datetime import date, datetime, time
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.models.entities import (
    AccessLevel,
    AppointmentStatus,
    ContentStatus,
    LiveStatus,
    OrderStatus,
    PaymentStatus,
    SpeakRequestStatus,
    SubscriptionStatus,
    UserPlan,
    UserRole,
)


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class MessageResponse(BaseModel):
    message: str


class UserCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=30)
    password: str = Field(min_length=8, max_length=128)
    birth_date: date | None = None
    birth_time: time | None = None
    birth_city: str | None = Field(default=None, max_length=160)
    main_interest: str | None = Field(default=None, max_length=100)
    accepted_terms: bool
    is_over_18: bool

    @field_validator("accepted_terms", "is_over_18")
    @classmethod
    def must_be_true(cls, value: bool) -> bool:
        if not value:
            raise ValueError("É necessário aceitar os termos e confirmar idade mínima")
        return value


class LoginRequest(BaseModel):
    identifier: str | None = Field(default=None, min_length=3, max_length=255)
    email: EmailStr | None = None
    password: str = Field(min_length=1, max_length=128)

    @model_validator(mode="after")
    def validate_identifier(self):
        if not self.identifier and not self.email:
            raise ValueError("Informe e-mail ou telefone")
        return self

    @property
    def login_identifier(self) -> str:
        return (self.identifier or str(self.email or "")).strip()


class SocialLoginRequest(BaseModel):
    provider: Literal["google", "apple"]
    id_token: str
    name: str | None = Field(default=None, max_length=160)


class RefreshRequest(BaseModel):
    refresh_token: str


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str = Field(min_length=8, max_length=128)


class UserOut(ORMModel):
    id: str
    name: str
    email: EmailStr
    phone: str | None
    role: UserRole
    plan: UserPlan
    avatar_url: str | None
    birth_date: date | None
    birth_time: time | None
    birth_city: str | None
    main_interest: str | None
    is_active: bool
    is_blocked: bool
    is_verified: bool
    is_over_18: bool
    notification_preferences: dict[str, Any]
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserOut


class UserUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=160)
    phone: str | None = Field(default=None, max_length=30)
    avatar_url: str | None = Field(default=None, max_length=500)
    birth_date: date | None = None
    birth_time: time | None = None
    birth_city: str | None = Field(default=None, max_length=160)
    main_interest: str | None = Field(default=None, max_length=100)
    notification_preferences: dict[str, Any] | None = None


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)


class DailyQuestionRequest(BaseModel):
    question: str = Field(min_length=5, max_length=1000)


class DailyJourneyOut(ORMModel):
    id: str
    journey_date: date
    energy_used: bool
    question_used: bool
    energy_result: dict[str, Any] | None
    question: str | None
    question_answer: str | None
    completed_at: datetime | None


class ServiceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=180)
    slug: str = Field(min_length=2, max_length=180, pattern=r"^[a-z0-9-]+$")
    description: str = Field(min_length=5)
    category: str = Field(min_length=2, max_length=80)
    price_cents: int = Field(ge=0)
    estimated_minutes: int = Field(ge=1, le=720)
    is_urgent: bool = False
    is_video: bool = False
    is_active: bool = True


class ServiceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=180)
    description: str | None = Field(default=None, min_length=5)
    category: str | None = Field(default=None, min_length=2, max_length=80)
    price_cents: int | None = Field(default=None, ge=0)
    estimated_minutes: int | None = Field(default=None, ge=1, le=720)
    is_urgent: bool | None = None
    is_video: bool | None = None
    is_active: bool | None = None


class ServiceOut(ORMModel):
    id: str
    name: str
    slug: str
    description: str
    category: str
    price_cents: int
    estimated_minutes: int
    is_urgent: bool
    is_video: bool
    is_active: bool


class OrderCreate(BaseModel):
    service_id: str
    question: str | None = Field(default=None, max_length=2000)


class OrderOut(ORMModel):
    id: str
    user_id: str
    service_id: str
    amount_cents: int
    status: OrderStatus
    question: str | None
    response_text: str | None
    response_video_url: str | None
    deadline_at: datetime | None
    admin_notes: str | None
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None


class OrderStatusUpdate(BaseModel):
    status: OrderStatus
    admin_notes: str | None = Field(default=None, max_length=3000)


class OrderResponseUpdate(BaseModel):
    response_text: str | None = Field(default=None, max_length=10000)
    response_video_url: str | None = Field(default=None, max_length=500)
    mark_completed: bool = True


class CheckoutRequest(BaseModel):
    order_id: str | None = None
    content_id: str | None = None
    subscription: bool = False
    coupon_code: str | None = Field(default=None, max_length=60)
    method: Literal["pix", "card"] = "pix"


class PaymentOut(ORMModel):
    id: str
    order_id: str | None
    subscription_id: str | None
    content_id: str | None
    coupon_id: str | None
    provider: str
    provider_payment_id: str | None
    amount_cents: int
    method: str
    status: PaymentStatus
    checkout_url: str | None
    pix_qr_code: str | None
    created_at: datetime


class SubscriptionOut(ORMModel):
    id: str
    user_id: str
    plan: UserPlan
    status: SubscriptionStatus
    price_cents: int
    started_at: datetime | None
    expires_at: datetime | None
    cancelled_at: datetime | None


class AppointmentCreate(BaseModel):
    service_id: str
    appointment_date: date
    start_time: time
    notes: str | None = Field(default=None, max_length=2000)


class AppointmentOut(ORMModel):
    id: str
    user_id: str
    service_id: str
    appointment_date: date
    start_time: time
    end_time: time
    status: AppointmentStatus
    notes: str | None
    created_at: datetime


class AppointmentStatusUpdate(BaseModel):
    status: AppointmentStatus


class ContentCreate(BaseModel):
    title: str = Field(min_length=2, max_length=220)
    description: str = Field(min_length=5)
    content_type: str = Field(min_length=2, max_length=40)
    category: str = Field(min_length=2, max_length=80)
    access_level: AccessLevel = AccessLevel.FREE
    price_cents: int = Field(default=0, ge=0)
    file_url: str = Field(max_length=500)
    thumbnail_url: str | None = Field(default=None, max_length=500)
    status: ContentStatus = ContentStatus.DRAFT
    is_featured: bool = False


class ContentUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=220)
    description: str | None = Field(default=None, min_length=5)
    category: str | None = Field(default=None, min_length=2, max_length=80)
    access_level: AccessLevel | None = None
    price_cents: int | None = Field(default=None, ge=0)
    file_url: str | None = Field(default=None, max_length=500)
    thumbnail_url: str | None = Field(default=None, max_length=500)
    status: ContentStatus | None = None
    is_featured: bool | None = None


class ContentOut(ORMModel):
    id: str
    title: str
    description: str
    content_type: str
    category: str
    access_level: AccessLevel
    price_cents: int
    file_url: str
    thumbnail_url: str | None
    status: ContentStatus
    is_featured: bool
    published_at: datetime | None
    created_at: datetime
    has_access: bool = False


class TarotRequest(BaseModel):
    question: str = Field(min_length=5, max_length=2000)
    spread: Literal["one_card", "three_cards", "love", "work", "spiritual"] = "three_cards"
    deck: Literal["tarot", "cigano"] = "tarot"


class TarotReadingOut(ORMModel):
    id: str
    question: str
    theme: str
    spread: str
    deck: str
    cards: list[dict[str, Any]]
    interpretation: str
    is_favorite: bool
    created_at: datetime


class ConversationCreate(BaseModel):
    title: str = Field(default="Nova conversa", max_length=180)


class ConversationOut(ORMModel):
    id: str
    title: str
    created_at: datetime
    updated_at: datetime


class AIMessageRequest(BaseModel):
    message: str = Field(min_length=2, max_length=4000)


class AIMessageOut(ORMModel):
    id: str
    conversation_id: str
    role: str
    content: str
    created_at: datetime


class NotificationOut(ORMModel):
    id: str
    type: str
    title: str
    message: str
    data: dict[str, Any]
    is_read: bool
    created_at: datetime


class LiveCreate(BaseModel):
    title: str = Field(min_length=3, max_length=220)
    description: str = Field(default="", max_length=5000)
    vip_only: bool = False
    scheduled_at: datetime | None = None


class LiveOut(ORMModel):
    id: str
    room_name: str
    title: str
    description: str
    status: LiveStatus
    vip_only: bool
    scheduled_at: datetime | None
    started_at: datetime | None
    ended_at: datetime | None
    replay_url: str | None
    likes_count: int


class LiveJoinResponse(BaseModel):
    live: LiveOut
    token: str
    server_url: str
    can_publish_camera: bool
    can_publish_microphone: bool


class SpeakRequestOut(ORMModel):
    id: str
    live_id: str
    user_id: str
    status: SpeakRequestStatus
    requested_at: datetime
    decided_at: datetime | None


class SpeakDecisionRequest(BaseModel):
    approved: bool


class PostCreate(BaseModel):
    text: str = Field(min_length=1, max_length=5000)
    media_url: str | None = Field(default=None, max_length=500)


class CommentCreate(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


class CommentOut(ORMModel):
    id: str
    post_id: str
    user_id: str
    text: str
    created_at: datetime


class PostOut(ORMModel):
    id: str
    user_id: str
    text: str
    media_url: str | None
    created_at: datetime
    likes_count: int = 0
    comments_count: int = 0
    liked_by_me: bool = False


class WalletOut(ORMModel):
    id: str
    user_id: str
    balance: int
    updated_at: datetime


class WalletCreditRequest(BaseModel):
    user_id: str
    amount: int = Field(gt=0)
    reason: str = Field(min_length=2, max_length=180)


class GiftRequest(BaseModel):
    gift_name: Literal["Rosa", "Cristal", "Coroa"]


class AdminDashboardOut(BaseModel):
    users_total: int
    vip_users: int
    active_subscriptions: int
    orders_total: int
    pending_orders: int
    urgent_orders: int
    revenue_cents: int
    published_contents: int
    active_lives: int


class AstrologyProfileUpsert(BaseModel):
    birth_date: date
    birth_time: time | None = None
    birth_city: str = Field(min_length=2, max_length=160)
    latitude: str | None = Field(default=None, max_length=40)
    longitude: str | None = Field(default=None, max_length=40)
    moon_sign: str | None = Field(default=None, max_length=40)
    ascendant: str | None = Field(default=None, max_length=40)
    chart_data: dict[str, Any] = Field(default_factory=dict)


class AstrologyProfileOut(ORMModel):
    id: str
    user_id: str
    birth_date: date
    birth_time: time | None
    birth_city: str
    sun_sign: str
    moon_sign: str | None
    ascendant: str | None
    chart_data: dict[str, Any]
    updated_at: datetime


class CompatibilityRequest(BaseModel):
    first_sign: str = Field(min_length=3, max_length=30)
    second_sign: str = Field(min_length=3, max_length=30)


class GameProgressOut(ORMModel):
    id: str
    user_id: str
    xp: int
    level: int
    streak: int
    last_played_date: date | None
    achievements: list[str]
    updated_at: datetime


class GamePlayRequest(BaseModel):
    game_key: Literal["daily-card", "quiz", "wheel", "intuition"]
    answer: str | None = Field(default=None, max_length=500)


class GamePlayOut(ORMModel):
    id: str
    game_key: str
    play_date: date
    result: dict[str, Any]
    xp_earned: int
    coins_earned: int
    created_at: datetime


class ContentProgressUpdate(BaseModel):
    progress_percent: int | None = Field(default=None, ge=0, le=100)
    is_completed: bool | None = None
    is_favorite: bool | None = None


class ContentProgressOut(ORMModel):
    id: str
    user_id: str
    content_id: str
    progress_percent: int
    is_completed: bool
    is_favorite: bool
    updated_at: datetime


class SupportTicketCreate(BaseModel):
    subject: str = Field(min_length=3, max_length=180)
    message: str = Field(min_length=5, max_length=5000)


class SupportTicketUpdate(BaseModel):
    status: str | None = None
    admin_response: str | None = Field(default=None, max_length=5000)


class SupportTicketOut(ORMModel):
    id: str
    user_id: str
    subject: str
    message: str
    status: str
    admin_response: str | None
    created_at: datetime
    updated_at: datetime


class CouponCreate(BaseModel):
    code: str = Field(min_length=3, max_length=60, pattern=r"^[A-Za-z0-9_-]+$")
    description: str = Field(default="", max_length=220)
    discount_percent: int = Field(default=0, ge=0, le=100)
    discount_cents: int = Field(default=0, ge=0)
    is_active: bool = True
    expires_at: datetime | None = None
    max_uses: int | None = Field(default=None, gt=0)


class CouponOut(ORMModel):
    id: str
    code: str
    description: str
    discount_percent: int
    discount_cents: int
    is_active: bool
    expires_at: datetime | None
    max_uses: int | None
    uses_count: int

