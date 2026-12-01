from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import JSON, Boolean, DateTime, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

IG_USER_ID_MAX_LENGTH = 64
USERNAME_MAX_LENGTH = 64
ACCOUNT_TYPE_MAX_LENGTH = 32


class InstagramAccount(Base):
    """One connected Instagram account per user (docs/backend.md, `ig_accounts`).

    `user_id` has no foreign key to `users`, because a creator can connect Instagram
    before the onboarding profile row exists. Deleting a user removes this row explicitly.
    """

    __tablename__ = "ig_accounts"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(unique=True, index=True)
    ig_user_id: Mapped[str] = mapped_column(String(IG_USER_ID_MAX_LENGTH))
    username: Mapped[str] = mapped_column(String(USERNAME_MAX_LENGTH))
    account_type: Mapped[str] = mapped_column(String(ACCOUNT_TYPE_MAX_LENGTH))
    # Fernet ciphertext (rules.md 6.2). The plain token never reaches the database.
    encrypted_token: Mapped[str] = mapped_column(Text)
    token_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    login_method: Mapped[str] = mapped_column(
        String(32), default="instagram_login", server_default="instagram_login"
    )
    client_business_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    config_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    scopes: Mapped[str] = mapped_column(Text)
    # Learned from the first publish: True once a Trial Reel went through, False if Instagram refused one.
    trial_reels_eligible: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class InstagramConnection(Base):
    """Short-lived server-side OAuth state and encrypted account-selection credentials."""

    __tablename__ = "instagram_connections"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(index=True)
    state_hash: Mapped[str] = mapped_column(String(64), unique=True)
    exchanged: Mapped[bool] = mapped_column(Boolean, default=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    encrypted_token: Mapped[str | None] = mapped_column(Text, nullable=True)
    token_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    client_business_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    config_id: Mapped[str] = mapped_column(String(64))
    accounts: Mapped[list[dict[str, str]]] = mapped_column(JSON, default=list)
