"""Isolated transport for the observed Brewtools Cloud web application.

Login and same-origin HTML reads are joined by the two observed POST routes:
Livewire updates and device live-mode keepalive. Commands are validated in api.py.
POSTs to those routes are never automatically retried.
"""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
import json
import math
import re
from typing import Any

import aiohttp
from yarl import URL

ORIGIN = URL("https://brewtools.cloud")
LOGIN_URL = ORIGIN / "login"
SUPPORTED_ROLES = frozenset(
    {"Customer", "Brewtools Crew", "Brewtools Crew Admin", "Super Admin"}
)
MAX_RESPONSE_BYTES = 8 * 1024 * 1024


class BrewtoolsError(Exception):
    """Base error; messages never include response bodies or credentials."""


class InvalidCredentials(BrewtoolsError):
    """The service rejected the email or password."""


class EmailUnverified(BrewtoolsError):
    """The account's email must be verified before login."""


class InactiveAccount(BrewtoolsError):
    """The account is inactive."""


class SessionExpired(BrewtoolsError):
    """The service no longer accepts this authenticated session."""


class LoginRequired(BrewtoolsError):
    """A login is required before requesting a page."""


class PermissionDenied(BrewtoolsError):
    """Access to the requested page is forbidden."""


class InvalidPageURL(BrewtoolsError):
    """A URL is not an allowed HTTPS Brewtools Cloud page."""


class RedirectRejected(BrewtoolsError):
    """A redirect was refused without following its destination."""


class ProtocolError(BrewtoolsError):
    """The service response does not match the observed login contract."""


class ConnectionFailed(BrewtoolsError):
    """A connection or server-side failure prevented the request."""


class RequestTimedOut(BrewtoolsError):
    """The request exceeded the configured time limit."""


class RateLimited(BrewtoolsError):
    """The service limited requests; no automatic retry is performed."""

    def __init__(self, retry_after: float | None = None) -> None:
        super().__init__("Brewtools Cloud rate limit reached. Try again later.")
        self.retry_after = retry_after


@dataclass(frozen=True, slots=True)
class _Response:
    status: int
    body: bytes = field(repr=False)
    headers: Mapping[str, str] = field(repr=False)


class _CSRFParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.token: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() != "meta" or self.token is not None:
            return
        values = {key.lower(): value for key, value in attrs}
        if (values.get("name") or "").lower() == "csrf-token":
            self.token = values.get("content")


def _retry_after(value: str | None) -> float | None:
    """Parse Retry-After without returning any raw server header."""
    if value is None:
        return None
    try:
        seconds = float(value)
    except ValueError:
        try:
            deadline = parsedate_to_datetime(value)
            if deadline.tzinfo is None:
                deadline = deadline.replace(tzinfo=timezone.utc)
            seconds = (deadline - datetime.now(timezone.utc)).total_seconds()
        except (TypeError, ValueError, OverflowError):
            return None
    return max(0.0, seconds) if math.isfinite(seconds) else None


def _page_url(value: str) -> URL:
    """Reject non-HTTPS URLs, credentials, fragments and different origins."""
    try:
        url = URL(value)
        valid = (
            url.scheme == "https"
            and url.host == ORIGIN.host
            and url.port == 443
            and url.user is None
            and url.password is None
            and not url.fragment
        )
    except (TypeError, ValueError, UnicodeError):
        valid = False
    if not valid:
        raise InvalidPageURL("Use an absolute HTTPS page URL on brewtools.cloud.")
    return url


class BrewtoolsSession:
    """Own an isolated cookie session for login and read-only HTML requests.

    Passwords are used only during ``login`` and are not retained. The optional
    connector is intended for controlled transports and tests; this client owns
    it and closes it. Never pass Home Assistant's shared connector here.
    """

    def __init__(
        self,
        *,
        request_timeout: float = 20.0,
        connector: aiohttp.BaseConnector | None = None,
    ) -> None:
        if not math.isfinite(request_timeout) or request_timeout <= 0:
            raise ValueError("request_timeout must be a positive finite number.")
        self._timeout = aiohttp.ClientTimeout(total=request_timeout)
        self._connector = connector
        self._session: aiohttp.ClientSession | None = None
        self._lock = asyncio.Lock()
        self._closed = False
        self._authenticated = False
        self._csrf_token: str | None = None
        self._roles: tuple[str, ...] = ()

    @property
    def authenticated(self) -> bool:
        return self._authenticated and not self._closed

    @property
    def roles(self) -> tuple[str, ...]:
        return self._roles

    @property
    def closed(self) -> bool:
        return self._closed

    async def __aenter__(self) -> BrewtoolsSession:
        self._ensure_session()
        return self

    async def __aexit__(self, *exc_info: Any) -> None:
        await self.close()

    def _ensure_session(self) -> aiohttp.ClientSession:
        if self._closed:
            raise RuntimeError("The Brewtools session is closed.")
        if self._session is None:
            self._session = aiohttp.ClientSession(
                connector=self._connector,
                cookie_jar=aiohttp.CookieJar(),
                timeout=self._timeout,
                trust_env=False,
            )
        return self._session

    def _clear_authentication(self) -> None:
        self._authenticated = False
        self._roles = ()
        self._csrf_token = None
        if self._session is not None:
            self._session.cookie_jar.clear()

    async def close(self) -> None:
        """Close this client's resources; repeated calls are safe."""
        async with self._lock:
            if self._closed:
                return
            self._closed = True
            self._clear_authentication()
            if self._session is not None:
                await self._session.close()
            elif self._connector is not None:
                await self._connector.close()

    async def _request(
        self,
        method: str,
        url: URL,
        *,
        headers: Mapping[str, str],
        json_payload: Mapping[str, Any] | None = None,
    ) -> _Response:
        """Make one request, never follow redirects, never echo server errors."""
        session = self._ensure_session()
        try:
            async with session.request(
                method,
                url,
                headers=headers,
                json=json_payload,
                allow_redirects=False,
            ) as response:
                if response.status == 429:
                    raise RateLimited(_retry_after(response.headers.get("Retry-After")))
                if response.status >= 500:
                    raise ConnectionFailed("Brewtools Cloud is temporarily unavailable.")
                if response.content_length and response.content_length > MAX_RESPONSE_BYTES:
                    raise ProtocolError("Brewtools Cloud returned an oversized response.")
                chunks: list[bytes] = []
                size = 0
                async for chunk in response.content.iter_chunked(64 * 1024):
                    size += len(chunk)
                    if size > MAX_RESPONSE_BYTES:
                        raise ProtocolError("Brewtools Cloud returned an oversized response.")
                    chunks.append(chunk)
                return _Response(
                    status=response.status,
                    body=b"".join(chunks),
                    headers={key.lower(): value for key, value in response.headers.items()},
                )
        except (asyncio.TimeoutError, TimeoutError):
            raise RequestTimedOut("The Brewtools Cloud request timed out.") from None
        except (aiohttp.ClientError, OSError):
            raise ConnectionFailed("Unable to connect to Brewtools Cloud.") from None

    @staticmethod
    def _reject_redirect(response: _Response) -> None:
        if 300 <= response.status < 400:
            raise RedirectRejected("Brewtools Cloud redirected the request; it was not followed.")

    async def _load_csrf(self) -> None:
        response = await self._request(
            "GET", LOGIN_URL, headers={"Accept": "text/html"}
        )
        self._reject_redirect(response)
        if response.status != 200:
            raise ProtocolError("Unable to obtain the Brewtools Cloud login page.")
        parser = _CSRFParser()
        try:
            parser.feed(response.body.decode("utf-8"))
        except (UnicodeError, ValueError):
            raise ProtocolError("Brewtools Cloud returned an invalid login page.") from None
        token = parser.token
        if not token or len(token) > 4096 or "\r" in token or "\n" in token:
            raise ProtocolError("The Brewtools Cloud login page has no valid CSRF token.")
        self._csrf_token = token

    @staticmethod
    def _login_roles(response: _Response) -> tuple[str, ...]:
        try:
            payload = json.loads(response.body)
        except (UnicodeError, ValueError):
            if response.status == 401:
                raise InvalidCredentials(
                    "Brewtools Cloud rejected the email or password."
                ) from None
            raise ProtocolError("Brewtools Cloud returned an unexpected login response.") from None

        if isinstance(payload, dict):
            message = payload.get("message")
            if payload.get("email_unverified") is True:
                raise EmailUnverified("Verify the account email before signing in.")
            if message == "User is inactive.":
                raise InactiveAccount("The Brewtools Cloud account is inactive.")
            if message == "Wrong email or password." or response.status == 401:
                raise InvalidCredentials("Brewtools Cloud rejected the email or password.")
        if response.status == 401:
            raise InvalidCredentials("Brewtools Cloud rejected the email or password.")
        if response.status == 403:
            raise PermissionDenied("Brewtools Cloud did not permit this login.")
        if response.status != 200 or not isinstance(payload, list) or not payload:
            raise ProtocolError("Brewtools Cloud returned an unexpected login response.")
        if not all(
            isinstance(role, dict) and isinstance(role.get("name"), str)
            for role in payload
        ):
            raise ProtocolError("Brewtools Cloud returned an unexpected login response.")
        roles = tuple(role["name"] for role in payload)
        if not SUPPORTED_ROLES.intersection(roles):
            raise ProtocolError("The login response contains no supported Brewtools role.")
        return roles

    async def login(self, email: str, password: str) -> tuple[str, ...]:
        """Perform the observed web login, refreshing a rejected CSRF once.

        The single retry is limited to login POSTs rejected with HTTP 419.
        No retry occurs after a timeout, a connection error, or a rate limit.
        """
        if (
            not isinstance(email, str)
            or not email.strip()
            or not isinstance(password, str)
            or not password
        ):
            raise InvalidCredentials("A nonempty email and password are required.")
        async with self._lock:
            self._ensure_session()
            self._clear_authentication()
            try:
                for attempt in range(2):
                    await self._load_csrf()
                    assert self._csrf_token is not None
                    response = await self._request(
                        "POST",
                        LOGIN_URL,
                        headers={
                            "Accept": "application/json",
                            "Content-Type": "application/json",
                            "X-Requested-With": "XMLHttpRequest",
                            "X-CSRF-TOKEN": self._csrf_token,
                            "Origin": str(ORIGIN),
                            "Referer": str(LOGIN_URL),
                        },
                        json_payload={
                            "email": email.strip(),
                            "password": password,
                            "remember": "on",
                        },
                    )
                    self._reject_redirect(response)
                    if response.status == 419:
                        if attempt == 0:
                            continue
                        raise ProtocolError("Brewtools Cloud rejected the login CSRF token.")
                    self._roles = self._login_roles(response)
                    self._authenticated = True
                    return self._roles
            except BaseException:
                self._clear_authentication()
                raise
        raise ProtocolError("Brewtools Cloud login did not complete.")

    async def get_authenticated_page(self, url: str) -> str:
        """Read a caller-supplied HTTPS HTML page on the same origin.

        This method does not discover routes, follow redirects, log in again,
        or submit actions. A URL must come from an observed page/link.
        """
        page = _page_url(url)
        async with self._lock:
            self._ensure_session()
            if not self.authenticated:
                raise LoginRequired("Sign in before requesting an authenticated page.")
            response = await self._request("GET", page, headers={"Accept": "text/html"})
            if response.status == 401:
                self._clear_authentication()
                raise SessionExpired("The Brewtools Cloud session has expired.")
            if 300 <= response.status < 400:
                location = response.headers.get("location", "")
                try:
                    destination = page.join(URL(location))
                    expired = destination.origin() == ORIGIN and destination.path == "/login"
                except (TypeError, ValueError, UnicodeError):
                    expired = False
                if expired:
                    self._clear_authentication()
                    raise SessionExpired("The Brewtools Cloud session has expired.")
                self._reject_redirect(response)
            if response.status == 403:
                raise PermissionDenied("Brewtools Cloud denied access to this page.")
            if response.status != 200:
                raise ProtocolError("Brewtools Cloud returned an unexpected page response.")
            content_type = (
                response.headers.get("content-type", "")
                .split(";", 1)[0]
                .strip()
                .lower()
            )
            if content_type not in {"text/html", "application/xhtml+xml"}:
                raise ProtocolError("The requested Brewtools Cloud page is not HTML.")
            try:
                return response.body.decode("utf-8")
            except UnicodeError:
                raise ProtocolError("Brewtools Cloud returned an invalid HTML page.") from None

    async def post_verified(
        self,
        url: str,
        *,
        csrf_token: str,
        payload: Mapping[str, Any] | None = None,
        livewire: bool = False,
    ) -> Any:
        """POST once to an observed endpoint, without redirect or auth retries.

        A keepalive has no request body. Livewire sends the supplied JSON
        envelope; the API layer is responsible for command validation.
        """
        page = _page_url(url)
        is_livewire = page.path == "/livewire/update" and livewire and payload is not None
        is_keepalive = (
            re.fullmatch(r"/devices/[0-9]+/live-mode/ping", page.path) is not None
            and not livewire
            and payload is None
        )
        if page.query_string or not (is_livewire or is_keepalive):
            raise InvalidPageURL("This Brewtools Cloud POST endpoint is not supported.")
        if not csrf_token or len(csrf_token) > 4096 or "\r" in csrf_token or "\n" in csrf_token:
            raise ProtocolError("A valid Brewtools Cloud CSRF token is required.")
        async with self._lock:
            self._ensure_session()
            if not self.authenticated:
                raise LoginRequired("Sign in before submitting a request.")
            headers = {
                "Accept": "application/json",
                "X-Requested-With": "XMLHttpRequest",
                "X-CSRF-TOKEN": csrf_token,
                "Origin": str(ORIGIN),
                "Referer": str(ORIGIN) + "/systems",
            }
            if is_livewire:
                headers["Content-Type"] = "application/json"
                headers["X-Livewire"] = ""
            response = await self._request(
                "POST", page, headers=headers, json_payload=payload
            )
            if response.status in {401, 419}:
                self._clear_authentication()
                raise SessionExpired("The Brewtools Cloud session has expired.")
            self._reject_redirect(response)
            if response.status == 403:
                raise PermissionDenied("Brewtools Cloud denied this request.")
            if not 200 <= response.status < 300:
                raise ProtocolError("Brewtools Cloud rejected the request.")
            if is_keepalive:
                return None
            try:
                return json.loads(response.body)
            except (UnicodeError, ValueError):
                raise ProtocolError("Brewtools Cloud returned an invalid command response.") from None
