import hashlib
import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID

import httpx
from fastapi import Depends, status
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import TokenCipher
from app.core.errors import ApiError
from app.core.settings import Settings, get_settings
from app.models.instagram_account import InstagramAccount, InstagramConnection
from app.services import instagram, reels

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class InstagramAppConfig:
    app_id: str
    app_secret: str
    redirect_uri: str
    config_id: str


def get_instagram_config(settings: Annotated[Settings, Depends(get_settings)]) -> InstagramAppConfig:
    if not (
        settings.instagram_app_id
        and settings.instagram_app_secret
        and settings.instagram_redirect_uri
        and settings.instagram_config_id
    ):
        raise ApiError(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "instagram_not_configured",
            "Instagram is not configured on this server.",
        )
    return InstagramAppConfig(
        app_id=settings.instagram_app_id,
        app_secret=settings.instagram_app_secret.get_secret_value(),
        redirect_uri=settings.instagram_redirect_uri,
        config_id=settings.instagram_config_id,
    )


InstagramConfigDependency = Annotated[InstagramAppConfig, Depends(get_instagram_config)]


def not_connected() -> ApiError:
    return ApiError(status.HTTP_404_NOT_FOUND, "instagram_not_connected", "Connect Instagram first.")


def _instagram_failed(error: instagram.InstagramError) -> ApiError:
    # Meta's message stays in the log. It can name the app and is no help to the creator.
    logger.warning("Instagram call failed: %s", error)
    if isinstance(error, instagram.InstagramUnavailable):
        return ApiError(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "instagram_unavailable",
            "Instagram did not answer. Try again in a minute.",
        )
    return ApiError(
        status.HTTP_502_BAD_GATEWAY,
        "instagram_rejected",
        "Instagram refused the connection. Check that the account is a professional account and try again.",
    )


async def get_account(session: AsyncSession, user_id: UUID) -> InstagramAccount | None:
    result = await session.execute(select(InstagramAccount).where(InstagramAccount.user_id == user_id))
    return result.scalar_one_or_none()


CONNECTION_TTL = timedelta(minutes=10)


def invalid_connection() -> ApiError:
    return ApiError(
        status.HTTP_400_BAD_REQUEST,
        "invalid_oauth_state",
        "This Instagram connection expired or was already used. Connect again.",
    )


async def begin_connection(session: AsyncSession, user_id: UUID, state: str, config_id: str) -> None:
    now = datetime.now(UTC)
    await session.execute(
        delete(InstagramConnection)
        .where(InstagramConnection.expires_at <= now)
        .execution_options(synchronize_session=False)
    )
    session.add(
        InstagramConnection(
            user_id=user_id,
            state_hash=hashlib.sha256(state.encode()).hexdigest(),
            expires_at=now + CONNECTION_TTL,
            config_id=config_id,
        )
    )
    await session.commit()


async def prepare_connection(
    session: AsyncSession,
    http: httpx.AsyncClient,
    cipher: TokenCipher,
    config: InstagramAppConfig,
    user_id: UUID,
    code: str,
    state: str,
) -> InstagramConnection:
    # Atomically consume state before exchanging a single-use authorization code.
    claim = (
        update(InstagramConnection)
        .where(
            InstagramConnection.user_id == user_id,
            InstagramConnection.state_hash == hashlib.sha256(state.encode()).hexdigest(),
            InstagramConnection.expires_at > datetime.now(UTC),
            InstagramConnection.exchanged.is_(False),
            InstagramConnection.config_id == config.config_id,
        )
        .values(exchanged=True)
        .returning(InstagramConnection.id)
        .execution_options(synchronize_session=False)
    )
    connection_id = (await session.execute(claim)).scalar_one_or_none()
    await session.commit()
    if connection_id is None:
        raise invalid_connection()
    try:
        token = await instagram.exchange_code(
            http, config.app_id, config.app_secret, config.redirect_uri, code
        )
        client = instagram.InstagramClient(http, token.access_token, instagram.UNIFIED_LOGIN)
        profiles = await client.assigned_accounts()
        business_id = await client.business_id()
    except instagram.InstagramError as error:
        raise _instagram_failed(error) from error
    if not profiles:
        raise ApiError(
            status.HTTP_409_CONFLICT,
            "instagram_no_accounts",
            "Meta did not share an Instagram account. Reconnect and select your professional account.",
        )
    connection = await session.get(InstagramConnection, connection_id)
    if connection is None:
        raise invalid_connection()
    connection.encrypted_token = cipher.encrypt(token.access_token)
    connection.token_expires_at = (
        datetime.now(UTC) + timedelta(seconds=token.expires_in) if token.expires_in else None
    )
    connection.client_business_id = business_id
    connection.accounts = [profile.model_dump() for profile in profiles]
    connection.expires_at = datetime.now(UTC) + CONNECTION_TTL
    await session.commit()
    await session.refresh(connection)
    return connection


async def select_account(
    session: AsyncSession,
    user_id: UUID,
    connection_id: UUID,
    account_id: str,
) -> InstagramAccount:
    query = select(InstagramConnection).where(
        InstagramConnection.id == connection_id,
        InstagramConnection.user_id == user_id,
        InstagramConnection.expires_at > datetime.now(UTC),
        InstagramConnection.encrypted_token.is_not(None),
    )
    connection = (await session.execute(query)).scalar_one_or_none()
    if connection is None:
        raise invalid_connection()
    profile = next((item for item in connection.accounts if item["id"] == account_id), None)
    if profile is None:
        raise ApiError(
            status.HTTP_400_BAD_REQUEST,
            "instagram_account_not_shared",
            "Choose an account shared through Meta.",
        )
    # Delete with RETURNING makes selection single-use even with double submissions.
    claimed = (
        await session.execute(
            delete(InstagramConnection)
            .where(
                InstagramConnection.id == connection_id,
                InstagramConnection.user_id == user_id,
                InstagramConnection.expires_at > datetime.now(UTC),
            )
            .returning(InstagramConnection.id)
            .execution_options(synchronize_session=False)
        )
    ).scalar_one_or_none()
    if claimed is None:
        raise invalid_connection()
    account = await get_account(session, user_id)
    if account is not None and account.ig_user_id != account_id:
        raise ApiError(
            status.HTTP_409_CONFLICT,
            "instagram_disconnect_first",
            "Disconnect your current Instagram account before choosing a different one.",
        )
    account = account or InstagramAccount(user_id=user_id)
    account.ig_user_id = profile["id"]
    account.username = profile["username"]
    account.account_type = "PROFESSIONAL"
    encrypted_token = connection.encrypted_token
    if encrypted_token is None:
        raise invalid_connection()
    account.encrypted_token = encrypted_token
    account.token_expires_at = connection.token_expires_at
    account.login_method = instagram.UNIFIED_LOGIN
    account.client_business_id = connection.client_business_id
    account.config_id = connection.config_id
    account.scopes = ""  # Access comes from Meta's configuration, never guessed from requested scopes.
    session.add(account)
    await session.commit()
    await session.refresh(account)
    return account


async def disconnect(session: AsyncSession, user_id: UUID) -> None:
    """Removes the token and everything imported from the account, in one transaction. Idempotent."""
    await session.execute(delete(InstagramConnection).where(InstagramConnection.user_id == user_id))
    await reels.delete_own_reels(session, user_id)
    await session.execute(delete(InstagramAccount).where(InstagramAccount.user_id == user_id))
    await session.commit()
