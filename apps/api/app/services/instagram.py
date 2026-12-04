"""Instagram Unified Login client; legacy hosts remain usable for existing connections."""

from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import Any
from urllib.parse import urlencode

import httpx
from pydantic import BaseModel

AUTHORIZE_URL = "https://www.facebook.com/dialog/oauth"
LEGACY_GRAPH_HOST = "https://graph.instagram.com"
GRAPH_HOST = "https://graph.facebook.com"
API_VERSION = "v27.0"
UNIFIED_LOGIN = "unified_login"
GRAPH_URL = f"{GRAPH_HOST}/{API_VERSION}"
HTTP_TIMEOUT_S = 30.0

REEL_METRICS = ("views", "reach", "saved", "shares", "total_interactions", "ig_reels_avg_watch_time")
REEL_PRODUCT_TYPE = "REELS"
MEDIA_PAGE_SIZE = 50
COMMENTS_PAGE_SIZE = 50
RETRYABLE_STATUS_CODES = frozenset({429, 500, 502, 503, 504})


FINISHED_STATUS = "FINISHED"
FAILED_STATUSES = frozenset({"ERROR", "EXPIRED"})


class GraduationStrategy(StrEnum):
    MANUAL = "MANUAL"  # the creator shares the winner from the Instagram app
    SS_PERFORMANCE = "SS_PERFORMANCE"  # Instagram shares it if it performs well


class PublishingLimit(BaseModel):
    quota_usage: int
    quota_total: int | None = None


class InstagramError(Exception):
    """Carries Meta's message only. Request URLs hold the token, so they never appear here."""


class InstagramUnavailable(InstagramError):
    """Timeouts, rate limits and server errors. Worth retrying later."""


class LongLivedToken(BaseModel):
    access_token: str
    expires_in: int

    def expires_at(self, now: datetime) -> datetime:
        return now.astimezone(UTC) + timedelta(seconds=self.expires_in)


class UnifiedToken(BaseModel):
    access_token: str
    expires_in: int | None = None


class AssignedAccount(BaseModel):
    id: str
    username: str


class Media(BaseModel):
    id: str
    media_type: str
    media_product_type: str | None = None
    caption: str | None = None
    permalink: str | None = None
    timestamp: str | None = None


class Comment(BaseModel):
    id: str
    text: str = ""  # Meta leaves text out for some comments, such as GIF or sticker-only ones
    timestamp: str | None = None


def build_authorize_url(app_id: str, redirect_uri: str, state: str, config_id: str) -> str:
    query = {
        "client_id": app_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "config_id": config_id,
        "prompt": "login",
        "state": state,
    }
    return f"{AUTHORIZE_URL}?{urlencode(query)}"


def clean_authorization_code(code: str) -> str:
    """Instagram appends `#_` to the redirect, and it is not part of the code."""
    return code.removesuffix("#_")


def _body(response: httpx.Response) -> dict[str, Any]:
    if response.status_code in RETRYABLE_STATUS_CODES:
        raise InstagramUnavailable(f"Instagram answered {response.status_code}")
    try:
        body = response.json()
    except ValueError as error:
        raise InstagramError(f"Non-JSON response, status {response.status_code}") from error
    if response.is_error or "error" in body:
        details = body.get("error") if isinstance(body.get("error"), dict) else body
        message = details.get("message") or details.get("error_message") or "unknown error"
        raise InstagramError(f"Status {response.status_code}: {message}")
    # Any: Meta's JSON, validated into the models above by each caller.
    result: dict[str, Any] = body
    return result


async def _send(http: httpx.AsyncClient, method: str, url: str, **kwargs: Any) -> dict[str, Any]:
    try:
        response = await http.request(method, url, timeout=HTTP_TIMEOUT_S, **kwargs)
    except httpx.TransportError as error:
        raise InstagramUnavailable("Instagram could not be reached") from error
    return _body(response)


async def exchange_code(
    http: httpx.AsyncClient, app_id: str, app_secret: str, redirect_uri: str, code: str
) -> UnifiedToken:
    body = await _send(
        http,
        "GET",
        f"{GRAPH_URL}/oauth/access_token",
        params={
            "client_id": app_id,
            "client_secret": app_secret,
            "redirect_uri": redirect_uri,
            "code": clean_authorization_code(code),
        },
    )
    return UnifiedToken.model_validate(body)


async def refresh_long_lived(http: httpx.AsyncClient, token: str) -> LongLivedToken:
    params = {"grant_type": "ig_refresh_token", "access_token": token}
    return LongLivedToken.model_validate(
        await _send(http, "GET", f"{LEGACY_GRAPH_HOST}/refresh_access_token", params=params)
    )


class InstagramClient:
    def __init__(self, http: httpx.AsyncClient, token: str, login_method: str = "instagram_login") -> None:
        self._http = http
        self._token = token
        self._graph_url = GRAPH_URL if login_method == UNIFIED_LOGIN else f"{LEGACY_GRAPH_HOST}/v26.0"

    async def _get(self, path: str, **params: str | int) -> dict[str, Any]:
        return await _send(
            self._http,
            "GET",
            f"{self._graph_url}/{path}",
            params=params,
            headers={"Authorization": f"Bearer {self._token}"},
        )

    async def assigned_accounts(self) -> list[AssignedAccount]:
        accounts: list[AssignedAccount] = []
        params: dict[str, str | int] = {"fields": "id,username", "limit": MEDIA_PAGE_SIZE}
        seen: set[str] = set()
        while True:
            body = await self._get("me/assigned_instagram_accounts", **params)
            accounts.extend(AssignedAccount.model_validate(item) for item in body.get("data", []))
            after = body.get("paging", {}).get("cursors", {}).get("after")
            if not after or after in seen:
                return list({item.id: item for item in accounts}.values())
            seen.add(after)
            params["after"] = after

    async def business_id(self) -> str:
        body = await self._get("me", fields="client_business_id")
        value = body.get("client_business_id")
        if not isinstance(value, str) or not value:
            raise InstagramError("Missing client business id")
        return value

    async def recent_reels(self, limit: int, ig_id: str | None = None) -> list[Media]:
        fields = "id,caption,media_type,media_product_type,permalink,timestamp"
        reels: list[Media] = []
        params: dict[str, str | int] = {"fields": fields, "limit": MEDIA_PAGE_SIZE}
        while len(reels) < limit:
            body = await self._get(f"{ig_id or 'me'}/media", **params)
            media = [Media.model_validate(item) for item in body.get("data", [])]
            # Published reels report media_type VIDEO. Only media_product_type identifies them.
            reels += [item for item in media if item.media_product_type == REEL_PRODUCT_TYPE]
            after = body.get("paging", {}).get("cursors", {}).get("after")
            if not after or not body.get("paging", {}).get("next"):
                break
            params["after"] = after
        return reels[:limit]

    async def reel_insights(self, media_id: str) -> dict[str, float]:
        """Empty data means unavailable, not zero, and values can lag by up to 48 hours."""
        body = await self._get(f"{media_id}/insights", metric=",".join(REEL_METRICS))
        return {
            item["name"]: float(item["values"][0]["value"])
            for item in body.get("data", [])
            if item.get("values")
        }

    async def comments(self, media_id: str) -> list[Comment]:
        comments: list[Comment] = []
        params: dict[str, str | int] = {"fields": "id,text,timestamp", "limit": COMMENTS_PAGE_SIZE}
        seen: set[str] = set()
        while True:
            body = await self._get(f"{media_id}/comments", **params)
            comments.extend(Comment.model_validate(item) for item in body.get("data", []))
            after = body.get("paging", {}).get("cursors", {}).get("after")
            if not after or not body.get("paging", {}).get("next") or after in seen:
                return comments
            seen.add(after)
            params["after"] = after

    async def media_url(self, media_id: str) -> str:
        """A fresh download link for one of the account's own videos. These links expire."""
        body = await self._get(media_id, fields="media_url")
        url = body.get("media_url")
        if not isinstance(url, str):
            raise InstagramError("No media_url for this media")
        return url

    async def _post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        return await _send(
            self._http,
            "POST",
            f"{self._graph_url}/{path}",
            headers={"Authorization": f"Bearer {self._token}"},
            json=payload,
        )

    async def publishing_limit(self, ig_id: str) -> PublishingLimit:
        body = await self._get(f"{ig_id}/content_publishing_limit", fields="quota_usage,config")
        entry = body["data"][0]
        return PublishingLimit(
            quota_usage=entry["quota_usage"], quota_total=entry.get("config", {}).get("quota_total")
        )

    async def create_reel_container(
        self,
        ig_id: str,
        video_url: str,
        caption: str,
        trial: GraduationStrategy | None,
        thumb_offset_ms: int | None = None,
    ) -> str:
        payload: dict[str, Any] = {"media_type": "REELS", "video_url": video_url, "caption": caption}
        if trial is not None:
            payload["trial_params"] = {"graduation_strategy": trial.value}
        if thumb_offset_ms is not None:
            payload["thumb_offset"] = thumb_offset_ms
        return str((await self._post(f"{ig_id}/media", payload))["id"])

    async def container_status(self, container_id: str) -> str:
        return str((await self._get(container_id, fields="status_code")).get("status_code"))

    async def publish(self, ig_id: str, container_id: str) -> str:
        return str((await self._post(f"{ig_id}/media_publish", {"creation_id": container_id}))["id"])

    async def permalink(self, media_id: str) -> str | None:
        link = (await self._get(media_id, fields="permalink")).get("permalink")
        return str(link) if link else None
