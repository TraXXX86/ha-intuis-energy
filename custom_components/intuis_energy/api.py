"""Read-only, bounded HTTP client for the Intuis application API."""

import asyncio
import time
from collections.abc import Mapping
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime

import aiohttp

from .model import Home, InvalidData, Series, discover, parse

ORIGIN = "https://app.muller-intuitiv.net"


class ApiError(Exception):
    """A temporary cloud failure."""


class LoginError(ApiError):
    """The credentials have been rejected."""


def retry_delay(value: str) -> float:
    if value.isdecimal():
        return max(60, int(value))
    try:
        return max(
            60, (parsedate_to_datetime(value) - datetime.now(UTC)).total_seconds()
        )
    except (ValueError, TypeError, OverflowError):
        return 1800


class IntuisClient:
    def __init__(
        self, session: aiohttp.ClientSession, credentials: Mapping[str, str]
    ) -> None:
        self._session = session
        self._credentials = {
            k: credentials[k]
            for k in ("username", "password", "client_id", "client_secret")
        }
        self._token: str | None = None
        self._refresh_token: str | None = None
        self._expires = self._retry_after = 0.0

    async def _request(self, path: str, *, form=None, body=None) -> dict:
        if time.monotonic() < self._retry_after:
            raise ApiError("Rate limited")
        headers = {"Accept": "application/json"}
        if form is None:
            headers["Authorization"] = f"Bearer {self._token}"
        try:
            async with (
                asyncio.timeout(25),
                self._session.request(
                    "POST" if form or body else "GET",
                    ORIGIN + path,
                    data=form,
                    json=body,
                    headers=headers,
                    allow_redirects=False,
                    raise_for_status=False,
                ) as response,
            ):
                if response.status == 429:
                    self._retry_after = time.monotonic() + retry_delay(
                        response.headers.get("Retry-After", "")
                    )
                    raise ApiError("Rate limited")
                if response.status in (401, 403) or (form and response.status == 400):
                    raise LoginError
                if response.status != 200:
                    raise ApiError(f"HTTP {response.status}")
                result = await response.json(content_type=None)
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise ApiError("Cannot read Intuis response") from err
        if isinstance(result, dict) and form and result.get("error") == "invalid_grant":
            raise LoginError
        if not isinstance(result, dict) or result.get("error"):
            raise ApiError("Intuis returned an error")
        return result

    async def _login(self) -> None:
        """Prefer renewal. Never send the account password with a refresh token."""
        result = None
        if self._refresh_token:
            try:
                result = await self._request(
                    "/oauth2/token",
                    form={
                        "grant_type": "refresh_token",
                        "refresh_token": self._refresh_token,
                        "client_id": self._credentials["client_id"],
                        "client_secret": self._credentials["client_secret"],
                        "user_prefix": "muller",
                    },
                )
            except LoginError:
                self._refresh_token = None
        if result is None:
            result = await self._request(
                "/oauth2/token",
                form={
                    **self._credentials,
                    "grant_type": "password",
                    "scope": "read_muller",
                    "user_prefix": "muller",
                },
            )
        if (
            not isinstance(result.get("access_token"), str)
            or not result["access_token"]
        ):
            raise LoginError
        try:
            lifetime = int(result["expires_in"])
        except (KeyError, TypeError, ValueError) as err:
            raise InvalidData("Invalid token lifetime") from err
        self._token = result["access_token"]
        refresh = result.get("refresh_token")
        if isinstance(refresh, str) and refresh:
            self._refresh_token = refresh
        self._expires = time.monotonic() + max(0, lifetime - 300)

    async def _authorized(self, path: str, body=None) -> dict:
        if not self._token or time.monotonic() >= self._expires:
            await self._login()
        try:
            return await self._request(path, body=body)
        except LoginError:
            self._token = None
            await self._login()
            return await self._request(path, body=body)

    async def homes(self) -> dict[str, Home]:
        return discover(await self._authorized("/api/homesdata"))

    async def measure(self, home: Home, begin: int, end: int) -> dict[str, Series]:
        payload = {
            "app_identifier": "app_muller",
            "date_begin": begin,
            "date_end": end - 1,
            "scale": "1hour",
            "home": {
                "id": home.key,
                "rooms": [
                    {
                        "id": room.key,
                        "bridge": room.bridge,
                        "type": "sum_energy_elec$1,sum_energy_elec$2",
                    }
                    for room in home.rooms
                ],
            },
        }
        return parse(
            await self._authorized("/api/gethomemeasure", payload), home, begin, end
        )
